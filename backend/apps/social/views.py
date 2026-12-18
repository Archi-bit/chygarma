from django.db import transaction
from django.db.models import Count, Q
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import generics, serializers
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from apps.publications.models import Work
from apps.publications.serializers import WorkSummarySerializer
from apps.social.models import Bookmark, Like


class LikeStateSerializer(serializers.Serializer):
    liked = serializers.BooleanField()
    likes_count = serializers.IntegerField(min_value=0)


class BookmarkStateSerializer(serializers.Serializer):
    bookmarked = serializers.BooleanField()


def published_work_queryset():
    return Work.objects.filter(status=Work.Status.PUBLISHED, author__is_active=True)


@extend_schema_view(
    get=extend_schema(responses=LikeStateSerializer),
    put=extend_schema(request=None, responses=LikeStateSerializer),
    delete=extend_schema(responses=LikeStateSerializer),
)
class LikeView(generics.GenericAPIView):
    serializer_class = LikeStateSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    lookup_url_kwarg = "work_id"

    def get_queryset(self):
        works = published_work_queryset()
        if self.request.method in ("PUT", "DELETE"):
            return works.select_for_update(of=("self",))
        return works

    def state(self, work):
        likes = Like.objects.filter(work=work)
        user = self.request.user
        counts = {"likes_count": Count("pk")}
        if user.is_authenticated:
            counts["own_count"] = Count("pk", filter=Q(user=user))
        totals = likes.aggregate(**counts)
        return Response({
            "liked": bool(totals.get("own_count")),
            "likes_count": totals["likes_count"],
        })

    def get(self, request, *args, **kwargs):
        return self.state(self.get_object())

    @transaction.atomic
    def put(self, request, *args, **kwargs):
        work = self.get_object()
        Like.objects.get_or_create(work=work, user=request.user)
        return self.state(work)

    @transaction.atomic
    def delete(self, request, *args, **kwargs):
        work = self.get_object()
        Like.objects.filter(work=work, user=request.user).delete()
        return self.state(work)


class BookmarkListView(generics.ListAPIView):
    serializer_class = WorkSummarySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Work.objects.none()
        bookmarks = Bookmark.objects.filter(user=self.request.user)
        return (
            published_work_queryset()
            .filter(bookmarks__in=bookmarks)
            .select_related("author", "language", "genre", "current_version")
            .annotate(likes_count=Count("likes"))
            .order_by("-bookmarks__created_at", "pk")
        )


@extend_schema_view(
    get=extend_schema(responses=BookmarkStateSerializer),
    put=extend_schema(request=None, responses=BookmarkStateSerializer),
    delete=extend_schema(responses=BookmarkStateSerializer),
)
class BookmarkView(generics.GenericAPIView):
    serializer_class = BookmarkStateSerializer
    permission_classes = [IsAuthenticated]
    lookup_url_kwarg = "work_id"

    def get_queryset(self):
        works = published_work_queryset()
        if self.request.method in ("PUT", "DELETE"):
            return works.select_for_update(of=("self",))
        return works

    def get(self, request, *args, **kwargs):
        work = self.get_object()
        bookmarked = Bookmark.objects.filter(work=work, user=request.user).exists()
        return Response({"bookmarked": bookmarked})

    @transaction.atomic
    def put(self, request, *args, **kwargs):
        work = self.get_object()
        Bookmark.objects.get_or_create(work=work, user=request.user)
        return Response({"bookmarked": True})

    @transaction.atomic
    def delete(self, request, *args, **kwargs):
        Bookmark.objects.filter(work_id=self.kwargs["work_id"], user=request.user).delete()
        return Response({"bookmarked": False})
