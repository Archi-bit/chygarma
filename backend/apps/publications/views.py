from django.db.models import Count
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import filters, generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .models import Genre, Language, Work, WorkDraft
from .serializers import (
    DraftRevisionSerializer, DraftUpdateSerializer, GenreSerializer, LanguageSerializer,
    OwnerWorkSerializer, WorkCreateSerializer, WorkDraftSerializer, WorkSerializer,
    WorkSummarySerializer, WorkTypeSerializer, public_works,
)
from .services import archive_work, create_work, new_draft, publish_work, update_draft


class LanguageList(generics.ListAPIView):
    permission_classes = [AllowAny]
    queryset = Language.objects.all()
    serializer_class = LanguageSerializer


class GenreList(generics.ListAPIView):
    permission_classes = [AllowAny]
    queryset = Genre.objects.all()
    serializer_class = GenreSerializer


class WorkTypeList(APIView):
    permission_classes = [AllowAny]

    @extend_schema(responses=WorkTypeSerializer(many=True))
    def get(self, request):
        return Response([{"value": value, "label": label} for value, label in Work.Kind.choices])


class StableWorkOrdering(filters.OrderingFilter):
    def get_ordering(self, request, queryset, view):
        ordering = super().get_ordering(request, queryset, view)
        return tuple(field for field in ordering if field != "id") + ("id",)


@extend_schema_view(list=extend_schema(responses=WorkSummarySerializer(many=True)))
class WorkViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Work.objects.none()
    serializer_class = WorkSerializer
    lookup_value_regex = r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}"
    search_fields = ["current_version__title", "author__display_name", "author__username"]
    filterset_fields = {"language": ["exact"], "genre": ["exact"], "kind": ["exact"],
                        "author__username": ["exact"]}
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, StableWorkOrdering]
    ordering = ["-first_published_at", "id"]
    ordering_fields = ["first_published_at", "likes_count"]

    def get_permissions(self):
        permissions = [AllowAny] if self.action in {"list", "retrieve"} else [IsAuthenticated]
        return [permission() for permission in permissions]

    def get_throttles(self):
        if self.request.method not in {"GET", "HEAD", "OPTIONS"}:
            self.throttle_scope = "publication_write"
            return [ScopedRateThrottle()]
        return super().get_throttles()

    def get_queryset(self):
        queryset = public_works()
        return queryset.defer("current_version__text") if self.action == "list" else queryset

    def get_serializer_class(self):
        return WorkSummarySerializer if self.action == "list" else self.serializer_class

    def owner_queryset(self):
        return Work.objects.filter(author=self.request.user).select_related(
            "author", "draft", "current_version"
        ).annotate(likes_count=Count("likes")).order_by("-updated_at", "id")

    @extend_schema(methods=["POST"], request=WorkCreateSerializer, responses={201: OwnerWorkSerializer})
    @extend_schema(methods=["GET"], responses=OwnerWorkSerializer(many=True), filters=False)
    @action(detail=False, methods=["get", "post"], filter_backends=[])
    def mine(self, request):
        if request.method == "POST":
            serializer = WorkCreateSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            work = create_work(request.user, **serializer.validated_data)
            return Response(OwnerWorkSerializer(work).data, status=status.HTTP_201_CREATED)
        page = self.paginate_queryset(self.owner_queryset())
        return self.get_paginated_response(OwnerWorkSerializer(page, many=True).data)

    @extend_schema(methods=["GET"], responses=WorkDraftSerializer)
    @extend_schema(methods=["PATCH"], request=DraftUpdateSerializer, responses=WorkDraftSerializer)
    @action(detail=True, methods=["get", "patch"], filter_backends=[])
    def draft(self, request, pk=None):
        if request.method == "PATCH":
            serializer = DraftUpdateSerializer(data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            draft = update_draft(pk, request.user, **serializer.validated_data)
        else:
            draft = get_object_or_404(WorkDraft.objects.select_related("work"), work_id=pk, work__author=request.user)
        return Response(WorkDraftSerializer(draft).data)

    @extend_schema(request=None, responses=WorkDraftSerializer)
    @action(detail=True, methods=["post"], url_path="new-draft", filter_backends=[])
    def new_draft(self, request, pk=None):
        return Response(WorkDraftSerializer(new_draft(pk, request.user)).data)

    @extend_schema(request=DraftRevisionSerializer, responses=WorkSerializer)
    @action(detail=True, methods=["post"], filter_backends=[])
    def publish(self, request, pk=None):
        serializer = DraftRevisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        work = publish_work(pk, request.user, **serializer.validated_data)
        return Response(WorkSerializer(self.owner_queryset().get(pk=work.pk)).data)

    @extend_schema(request=None, responses=WorkSerializer)
    @action(detail=True, methods=["post"], filter_backends=[])
    def archive(self, request, pk=None):
        work = archive_work(pk, request.user)
        return Response(WorkSerializer(self.owner_queryset().get(pk=work.pk)).data)
