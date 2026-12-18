import uuid

from django.conf import settings
from django.db import models


class Language(models.Model):
    code = models.SlugField(primary_key=True, max_length=12)
    name = models.CharField(max_length=80)

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return self.name


class Genre(models.Model):
    slug = models.SlugField(primary_key=True, max_length=60)
    name = models.CharField(max_length=80)

    class Meta:
        ordering = ["slug"]

    def __str__(self):
        return self.name


class Work(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        ARCHIVED = "archived", "Archived"
        HIDDEN = "hidden", "Hidden"

    class Kind(models.TextChoices):
        POETRY = "poetry", "Poetry"
        PROSE = "prose", "Prose"
        FOLKLORE = "folklore", "Folklore"
        ESSAY = "essay", "Essay"
        OTHER = "other", "Other"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="works")
    language = models.ForeignKey(Language, on_delete=models.PROTECT, related_name="works")
    genre = models.ForeignKey(Genre, on_delete=models.PROTECT, related_name="works")
    kind = models.CharField(max_length=12, choices=Kind.choices)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    current_version = models.ForeignKey("WorkVersion", null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    last_draft_revision = models.PositiveIntegerField(default=1)
    first_published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["status", "-first_published_at"])]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(status="published") | (
                    models.Q(current_version__isnull=False) & models.Q(first_published_at__isnull=False)
                ),
                name="publications_published_requires_version",
            ),
        ]

    def __str__(self):
        return str(self.pk)


class WorkDraft(models.Model):
    work = models.OneToOneField(Work, on_delete=models.CASCADE, related_name="draft")
    title = models.CharField(max_length=180)
    description = models.TextField(max_length=1500, blank=True)
    text = models.TextField(max_length=100_000)
    revision = models.PositiveIntegerField(default=1)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.title


class WorkVersion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    work = models.ForeignKey(Work, on_delete=models.PROTECT, related_name="versions")
    number = models.PositiveIntegerField()
    title = models.CharField(max_length=180)
    description = models.TextField(max_length=1500, blank=True)
    text = models.TextField(max_length=100_000)
    published_at = models.DateTimeField(auto_now_add=True)
    content_hash = models.CharField(max_length=64, editable=False)

    class Meta:
        ordering = ["-number"]
        constraints = [
            models.UniqueConstraint(fields=["work", "number"], name="publications_unique_work_version"),
            models.CheckConstraint(condition=models.Q(number__gte=1), name="publications_positive_version"),
        ]

    def __str__(self):
        return f"{self.title} · {self.number}"
