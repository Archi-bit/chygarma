import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q

from .notification_model import TranslationNotification  # noqa: F401


class TranslationReviewPolicy(models.Model):
    work = models.OneToOneField(
        "publications.Work", on_delete=models.CASCADE, related_name="translation_policy"
    )
    editor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True,
        help_text="Укажите редактора с полномочиями. Оставьте пустым только для общественного достояния.",
    )
    basis = models.CharField(max_length=500, help_text="Основание полномочий или источник произведения.")

    class Meta:
        constraints = [
            models.CheckConstraint(condition=~Q(basis=""), name="translation_review_requires_basis")
        ]

    def __str__(self):
        return f"{self.work_id} · {self.basis[:80]}"


class TranslationRequest(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    work = models.ForeignKey(
        "publications.Work", on_delete=models.CASCADE, related_name="translation_requests"
    )
    target_language = models.ForeignKey("publications.Language", on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["work", "target_language"], name="unique_work_translation_request"
            )
        ]


class TranslationVote(models.Model):
    request = models.ForeignKey(TranslationRequest, on_delete=models.CASCADE, related_name="votes")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["request", "user"], name="unique_translation_vote")
        ]


class Translation(models.Model):
    class Status(models.TextChoices):
        REQUESTED = "requested"
        AUTHORIZED = "authorized"
        IN_PROGRESS = "in_progress"
        SUBMITTED = "submitted"
        CHANGES_REQUESTED = "changes_requested"
        PUBLISHED = "published"
        REJECTED = "rejected"
        CANCELLED = "cancelled"

    OFFICIAL = (
        Status.AUTHORIZED,
        Status.IN_PROGRESS,
        Status.SUBMITTED,
        Status.CHANGES_REQUESTED,
        Status.PUBLISHED,
    )
    DRAFT_EDITABLE = (Status.AUTHORIZED, Status.IN_PROGRESS, Status.CHANGES_REQUESTED)

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    request = models.ForeignKey(TranslationRequest, on_delete=models.PROTECT)
    source_version = models.ForeignKey(
        "publications.WorkVersion", on_delete=models.PROTECT, related_name="translations"
    )
    translator = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="translations"
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.REQUESTED)
    title = models.CharField(max_length=200, blank=True)
    text = models.TextField(max_length=100000, blank=True)
    review_note = models.CharField(max_length=2000, blank=True)
    published_version = models.ForeignKey(
        "TranslationVersion", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["request", "source_version", "translator"],
                condition=~Q(status__in=["rejected", "cancelled"]),
                name="unique_open_translation_application",
            ),
            models.CheckConstraint(
                condition=Q(status__in=[
                    "requested", "authorized", "in_progress", "submitted",
                    "changes_requested", "published", "rejected", "cancelled",
                ]),
                name="valid_translation_status",
            ),
            models.CheckConstraint(
                condition=~Q(status="published") | Q(published_version__isnull=False),
                name="published_translation_has_version",
            ),
        ]


class TranslationPermission(models.Model):
    translation = models.OneToOneField(
        Translation, on_delete=models.PROTECT, related_name="permission"
    )
    granted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    granted_at = models.DateTimeField(auto_now_add=True)
    revoked_at = models.DateTimeField(null=True, blank=True)


class TranslationVersion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    translation = models.ForeignKey(Translation, on_delete=models.PROTECT, related_name="versions")
    number = models.PositiveIntegerField()
    title = models.CharField(max_length=200)
    text = models.TextField(max_length=100000)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    published_at = models.DateTimeField(auto_now_add=True)
    content_hash = models.CharField(max_length=64, editable=False)

    class Meta:
        ordering = ["-number"]
        constraints = [
            models.UniqueConstraint(fields=["translation", "number"], name="unique_translation_version"),
            models.CheckConstraint(condition=Q(number__gte=1), name="positive_translation_version"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise TypeError("Published translation versions are immutable.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise TypeError("Published translation versions are immutable.")
