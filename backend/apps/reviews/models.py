from django.conf import settings
from django.db import models
from django.db.models import Q

REVIEW_BODY_LIMIT = 5000


class ReviewQuerySet(models.QuerySet):
    def visible(self):
        visible_parent = Q(parent__isnull=True) | Q(
            parent__is_hidden=False,
            parent__removed_at__isnull=True,
            parent__author__is_active=True,
        )
        return self.filter(
            visible_parent,
            work__status="published",
            work__author__is_active=True,
            author__is_active=True,
            is_hidden=False,
            removed_at__isnull=True,
        )


class Review(models.Model):
    work = models.ForeignKey(
        "publications.Work", on_delete=models.CASCADE, related_name="reviews"
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="reviews"
    )
    parent = models.ForeignKey(
        "self", blank=True, null=True, on_delete=models.PROTECT, related_name="replies"
    )
    body = models.TextField(max_length=REVIEW_BODY_LIMIT)
    is_hidden = models.BooleanField(default=False)
    removed_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ReviewQuerySet.as_manager()

    class Meta:
        ordering = ("-created_at", "-pk")
        indexes = [models.Index(fields=("work", "parent", "-created_at", "-id"))]

    def __str__(self):
        return f"Review {self.pk}"
