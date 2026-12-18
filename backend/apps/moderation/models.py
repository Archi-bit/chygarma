from django.conf import settings
from django.db import models
from django.db.models import Q

REPORT_REASON_LIMIT = 2000


class Report(models.Model):
    class Kind(models.TextChoices):
        WORK = "work", "Work"
        REVIEW = "review", "Review"
        PROFILE = "profile", "Profile"
        COPYRIGHT = "copyright", "Copyright"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        RESOLVED = "resolved", "Resolved"
        REJECTED = "rejected", "Rejected"

    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="reports_filed"
    )
    work = models.ForeignKey(
        "publications.Work", blank=True, null=True, on_delete=models.PROTECT
    )
    review = models.ForeignKey(
        "reviews.Review", blank=True, null=True, on_delete=models.PROTECT
    )
    profile = models.ForeignKey(
        settings.AUTH_USER_MODEL, blank=True, null=True,
        on_delete=models.PROTECT, related_name="reports_received",
    )
    kind = models.CharField(max_length=12, choices=Kind.choices)
    reason = models.TextField(max_length=REPORT_REASON_LIMIT)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(blank=True, null=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, blank=True, null=True,
        on_delete=models.PROTECT, related_name="reports_reviewed",
    )

    class Meta:
        ordering = ("-created_at", "-pk")
        permissions = [
            ("hide_work", "Can hide a published work"),
            ("hide_review", "Can hide a review"),
            ("block_user", "Can block or unblock a member"),
            ("review_report", "Can resolve or reject a report"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(kind__in=("work", "copyright"), work__isnull=False,
                      review__isnull=True, profile__isnull=True)
                    | Q(kind="review", work__isnull=True, review__isnull=False,
                        profile__isnull=True)
                    | Q(kind="profile", work__isnull=True, review__isnull=True,
                        profile__isnull=False)
                ),
                name="report_target_matches_kind",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="pending", reviewed_by__isnull=True, reviewed_at__isnull=True)
                    | Q(status__in=("resolved", "rejected"), reviewed_by__isnull=False,
                        reviewed_at__isnull=False)
                ),
                name="report_status_matches_resolution",
            ),
            models.UniqueConstraint(
                fields=("reporter", "kind", "work", "review", "profile"),
                condition=Q(status="pending"),
                nulls_distinct=False,
                name="unique_pending_report",
            ),
        ]

    def __str__(self):
        return f"Report {self.pk}"


class ModerationAction(models.Model):
    class Action(models.TextChoices):
        HIDE_WORK = "hide_work", "Hide work"
        HIDE_REVIEW = "hide_review", "Hide review"
        BLOCK_USER = "block_user", "Block account"
        UNBLOCK_USER = "unblock_user", "Unblock account"
        RESOLVE_REPORT = "resolve_report", "Resolve report"
        REJECT_REPORT = "reject_report", "Reject report"

    moderator = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="moderation_actions"
    )
    action = models.CharField(max_length=16, choices=Action.choices)
    target_id = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-pk")

    def __str__(self):
        return f"{self.get_action_display()} {self.target_id}"
