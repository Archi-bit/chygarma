from django.db.models import BooleanField, Count, Exists, OuterRef, Subquery, UUIDField, Value
from drf_spectacular.utils import OpenApiResponse, extend_schema, extend_schema_view
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from apps.publications.models import Work

from . import services
from .models import Translation, TranslationRequest, TranslationVote
from .reviewers import review_filter
from .serializers import (
    DraftSerializer,
    PublishedTranslationSerializer,
    PublishedTranslationSummarySerializer,
    RequestFilters,
    RequestSerializer,
    RequestWriteSerializer,
    TransitionSerializer,
    TranslationFilters,
    TranslationSerializer,
    TranslationSummarySerializer,
)

UUID_PATTERN = "[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}"
STATE_CONFLICT = OpenApiResponse(description="The requested state transition is unavailable.")


class TranslationWriteThrottle(ScopedRateThrottle):
    def allow_request(self, request, view):
        if request.method in {"GET", "HEAD", "OPTIONS"}:
            return True
        return super().allow_request(request, view)


class TranslationBaseViewSet(
    mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet
):
    lookup_value_regex = UUID_PATTERN
    throttle_scope = "translation_write"

    def get_throttles(self):
        configured = super().get_throttles()
        return [
            throttle for throttle in configured if not isinstance(throttle, ScopedRateThrottle)
        ] + [TranslationWriteThrottle()]


@extend_schema_view(list=extend_schema(parameters=[RequestFilters]))
class TranslationRequestViewSet(TranslationBaseViewSet):
    queryset = TranslationRequest.objects.none()
    permission_classes = [IsAuthenticatedOrReadOnly]
    serializer_class = RequestSerializer

    def get_queryset(self):
        user = self.request.user
        voted = (
            Exists(TranslationVote.objects.filter(request=OuterRef("pk"), user=user))
            if user.is_authenticated
            else Value(False, output_field=BooleanField())
        )
        applications = Translation.objects.filter(
            request_id=OuterRef("pk"), source_version_id=OuterRef("work__current_version_id")
        )
        my_application = (
            Subquery(
                applications.filter(translator=user)
                .exclude(status__in=[Translation.Status.REJECTED, Translation.Status.CANCELLED])
                .values("pk")[:1]
            )
            if user.is_authenticated
            else Value(None, output_field=UUIDField())
        )
        requests = (
            TranslationRequest.objects.filter(
                work__status=Work.Status.PUBLISHED, work__author__is_active=True
            )
            .select_related("work__current_version", "work__translation_policy", "target_language")
            .annotate(
                vote_count=Count("votes"),
                voted=voted,
                has_translator=Exists(applications.filter(status__in=Translation.OFFICIAL)),
                my_application_id=my_application,
            )
            .order_by("has_translator", "-vote_count", "-created_at", "id")
        )
        if self.action == "list":
            filters = RequestFilters(data=self.request.query_params)
            filters.is_valid(raise_exception=True)
            if work := filters.validated_data.get("work"):
                requests = requests.filter(work_id=work)
        return requests

    @extend_schema(
        request=RequestWriteSerializer,
        responses={200: RequestSerializer, 201: RequestSerializer},
    )
    def create(self, request):
        serializer = RequestWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        attributes = serializer.validated_data
        translation_request, created = services.request_translation(
            work_id=attributes["work"],
            target_language=attributes["target_language"],
            user=request.user,
        )
        return self._request_response(translation_request, created=created)

    @extend_schema(request=None, responses={200: RequestSerializer})
    @action(detail=True, methods=["put", "delete"], permission_classes=[IsAuthenticated])
    def vote(self, request, pk=None):
        translation_request = self.get_object()
        services.set_vote(
            translation_request=translation_request,
            user=request.user,
            supported=request.method == "PUT",
        )
        return self._request_response(translation_request)

    @extend_schema(
        request=None,
        responses={200: TranslationSerializer, 201: TranslationSerializer},
    )
    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated])
    def apply(self, request, pk=None):
        translation, created = services.apply_for_translation(
            translation_request=self.get_object(), translator=request.user
        )
        serializer = TranslationSerializer(translation, context=self.get_serializer_context())
        return Response(
            serializer.data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK
        )

    def _request_response(self, translation_request, *, created=False):
        current = get_object_or_404(self.get_queryset(), pk=translation_request.pk)
        return Response(
            self.get_serializer(current).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


@extend_schema_view(list=extend_schema(
    parameters=[TranslationFilters], responses=TranslationSummarySerializer(many=True),
))
class TranslationViewSet(TranslationBaseViewSet):
    queryset = Translation.objects.none()
    serializer_class = TranslationSerializer
    permission_classes = [IsAuthenticated]

    def get_serializer_class(self):
        if self.action == "list":
            return TranslationSummarySerializer
        return super().get_serializer_class()

    def get_queryset(self):
        translations = Translation.objects.select_related(
            "request__work__author", "source_version", "translator"
        ).prefetch_related("translator__groups")
        if self.action in {"list", "public"}:
            translations = translations.defer("source_version__text", "text")
        if self.action in {"public", "published"}:
            translations = translations.select_related("published_version")
            if self.action == "public":
                translations = translations.defer("published_version__text")
            return translations.filter(
                request__work__status=Work.Status.PUBLISHED,
                request__work__author__is_active=True,
                translator__is_active=True,
                published_version__isnull=False,
                status__in=Translation.OFFICIAL,
                permission__isnull=False,
                permission__revoked_at__isnull=True,
            ).order_by("-published_version__published_at", "id")

        if not self.request.user.is_authenticated:
            return translations.none()
        filters = TranslationFilters(data=self.request.query_params if self.action == "list" else {})
        filters.is_valid(raise_exception=True)
        return (
            translations.select_related("request__work__translation_policy")
            .annotate(reviewer_access=review_filter(self.request.user))
            .filter(filters.for_user(self.request.user))
        )

    @extend_schema(request=DraftSerializer, responses={200: TranslationSerializer, 409: STATE_CONFLICT})
    def partial_update(self, request, pk=None):
        serializer = DraftSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        translation = services.edit_translation(
            translation=self.get_object(), user=request.user, **serializer.validated_data
        )
        return Response(self.get_serializer(translation).data)

    @extend_schema(request=TransitionSerializer, responses={
        200: TranslationSerializer, 409: STATE_CONFLICT,
    })
    @action(detail=True, methods=["post"])
    def transition(self, request, pk=None):
        serializer = TransitionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        translation = services.transition_translation(
            translation=self.get_object(), user=request.user, **serializer.validated_data
        )
        return Response(self.get_serializer(translation).data)

    @extend_schema(
        parameters=[RequestFilters], responses=PublishedTranslationSummarySerializer(many=True)
    )
    @action(
        detail=False, methods=["get"], permission_classes=[AllowAny],
        serializer_class=PublishedTranslationSummarySerializer,
    )
    def public(self, request):
        filters = RequestFilters(data=request.query_params)
        filters.is_valid(raise_exception=True)
        translations = self.get_queryset()
        if work := filters.validated_data.get("work"):
            translations = translations.filter(request__work_id=work)
        page = self.paginate_queryset(translations)
        if page is not None:
            return self.get_paginated_response(self.get_serializer(page, many=True).data)
        return Response(self.get_serializer(translations, many=True).data)

    @action(
        detail=True, methods=["get"], permission_classes=[AllowAny],
        serializer_class=PublishedTranslationSerializer,
    )
    def published(self, request, pk=None):
        return self.retrieve(request, pk=pk)
