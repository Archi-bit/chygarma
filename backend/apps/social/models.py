from django.conf import settings
from django.db import models


class Like(models.Model):
    work = models.ForeignKey(
        "publications.Work", on_delete=models.CASCADE, related_name="likes"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="likes"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("work", "user"), name="unique_work_like")
        ]


class Bookmark(models.Model):
    work = models.ForeignKey(
        "publications.Work", on_delete=models.CASCADE, related_name="bookmarks"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="bookmarks"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("work", "user"), name="unique_work_bookmark")
        ]
