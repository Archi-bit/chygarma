from django.urls import path

from apps.social.views import BookmarkListView, BookmarkView, LikeView

urlpatterns = [
    path("likes/<uuid:work_id>/", LikeView.as_view(), name="work-like"),
    path("bookmarks/", BookmarkListView.as_view(), name="bookmark-list"),
    path("bookmarks/<uuid:work_id>/", BookmarkView.as_view(), name="work-bookmark"),
]
