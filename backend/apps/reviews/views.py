from django.db import transaction
from django.db.models import Prefetch
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import IsAuthenticatedOrReadOnly
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from apps.publications.models import Work
from apps.reviews.models import Review
from apps.reviews.serializers import (
    ReviewCreateSerializer,
    ReviewEditSerializer,
    ReviewSerializer,
)


@extend_schema_view(
    list=extend_schema(
        parameters=[OpenApiParameter("work", OpenApiTypes.UUID, required=True)],
    ),
    create=extend_schema(request=ReviewCreateSerializer, responses={201: ReviewSerializer}),
    partial_update=extend_schema(request=ReviewEditSerializer, responses=ReviewSerializer),
)
class ReviewViewSet(
    mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet
):
    serializer_class = ReviewSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    throttle_scope = "review_write"

    def get_throttles(self):
        throttles = super().get_throttles()
        if self.action in ("create", "partial_update"):
            throttles.append(ScopedRateThrottle())
        return throttles

    def get_queryset(self):
        return Review.objects.visible().select_related("author").prefetch_related(
            Prefetch(
                "replies",
                queryset=Review.objects.visible()
                .select_related("author")
                .order_by("created_at", "pk"),
                to_attr="public_replies",
            )
        )

    def list(self, request, *args, **kwargs):
        filters = ReviewListQuery(data=request.query_params)
        filters.is_valid(raise_exception=True)
        reviews = self.get_queryset().filter(
            work_id=filters.validated_data["work"], parent__isnull=True
        )
        page = self.paginate_queryset(reviews)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        incoming = ReviewCreateSerializer(data=request.data)
        incoming.is_valid(raise_exception=True)
        work = get_object_or_404(
            Work.objects.select_for_update(of=("self",)),
            pk=incoming.validated_data["work"],
            status=Work.Status.PUBLISHED,
            author__is_active=True,
        )
        parent_id = incoming.validated_data.get("parent")
        if parent_id is not None and not Review.objects.visible().filter(
            work=work, pk=parent_id, parent__isnull=True
        ).exists():
            raise serializers.ValidationError(
                {"parent": "Choose an available top-level review of this work."}
            )
        review = Review.objects.create(
            work=work, author=request.user, parent_id=parent_id,
            body=incoming.validated_data["body"],
        )
        review.public_replies = []
        return Response(self.get_serializer(review).data, status=status.HTTP_201_CREATED)

    def lock_owned_review(self):
        review = self.get_object()
        if review.author_id != self.request.user.pk:
            raise PermissionDenied("You can only change your own reviews.")
        Work.objects.select_for_update().get(pk=review.work_id)
        return get_object_or_404(self.get_queryset(), pk=review.pk)

    @transaction.atomic
    def partial_update(self, request, *args, **kwargs):
        review = self.lock_owned_review()
        incoming = ReviewEditSerializer(data=request.data)
        incoming.is_valid(raise_exception=True)
        review.body = incoming.validated_data["body"]
        review.save(update_fields=["body", "updated_at"])
        return Response(self.get_serializer(review).data)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        review = self.lock_owned_review()
        review.body = ""
        review.removed_at = timezone.now()
        review.save(update_fields=["body", "removed_at", "updated_at"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class ReviewListQuery(serializers.Serializer):
    work = serializers.UUIDField()
