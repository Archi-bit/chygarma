from django.db.models import Count
from rest_framework import serializers

from apps.accounts.serializers import PublicUserSerializer

from .models import Genre, Language, Work, WorkDraft, WorkVersion


def public_works():
    return Work.objects.filter(
        status=Work.Status.PUBLISHED, author__is_active=True
    ).select_related("author", "language", "genre", "current_version").annotate(likes_count=Count("likes"))


class LanguageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Language
        fields = ("code", "name")


class GenreSerializer(serializers.ModelSerializer):
    class Meta:
        model = Genre
        fields = ("slug", "name")


class WorkTypeSerializer(serializers.Serializer):
    value = serializers.ChoiceField(choices=Work.Kind.choices)
    label = serializers.CharField()


class VersionSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = WorkVersion
        fields = ("id", "number", "title", "description", "published_at", "content_hash")


class VersionSerializer(VersionSummarySerializer):
    class Meta(VersionSummarySerializer.Meta):
        fields = (*VersionSummarySerializer.Meta.fields, "text")


class WorkDraftSerializer(serializers.ModelSerializer):
    language = serializers.SlugRelatedField(source="work.language", slug_field="code", read_only=True)
    genre = serializers.SlugRelatedField(source="work.genre", slug_field="slug", read_only=True)
    kind = serializers.ChoiceField(source="work.kind", choices=Work.Kind.choices, read_only=True)
    metadata_editable = serializers.SerializerMethodField()

    def get_metadata_editable(self, draft) -> bool:
        return draft.work.first_published_at is None

    class Meta:
        model = WorkDraft
        fields = ("title", "description", "text", "revision", "updated_at", "language", "genre",
                  "kind", "metadata_editable")
        read_only_fields = ("revision", "updated_at")


class DraftRevisionSerializer(serializers.Serializer):
    revision = serializers.IntegerField(min_value=1)


class DraftUpdateSerializer(serializers.ModelSerializer):
    language = serializers.PrimaryKeyRelatedField(queryset=Language.objects.all(), required=False)
    genre = serializers.PrimaryKeyRelatedField(queryset=Genre.objects.all(), required=False)
    kind = serializers.ChoiceField(choices=Work.Kind.choices, required=False)

    class Meta:
        model = WorkDraft
        fields = ("title", "description", "text", "revision", "language", "genre", "kind")

    text = serializers.CharField(max_length=100_000, allow_blank=True, required=False, trim_whitespace=False)
    description = serializers.CharField(max_length=1500, allow_blank=True, required=False, trim_whitespace=False)
    revision = serializers.IntegerField(min_value=1)

    def validate(self, attrs):
        if "revision" not in attrs:
            raise serializers.ValidationError({"revision": "This field is required."})
        return attrs


class WorkSummarySerializer(serializers.ModelSerializer):
    author = PublicUserSerializer()
    current_version = VersionSummarySerializer(allow_null=True)
    likes_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Work
        fields = (
            "id", "author", "language", "genre", "kind", "status", "created_at",
            "first_published_at", "updated_at", "current_version", "likes_count",
        )


class WorkSerializer(WorkSummarySerializer):
    current_version = VersionSerializer(allow_null=True)


class OwnerWorkSerializer(WorkSummarySerializer):
    draft_title = serializers.CharField(source="draft.title", allow_null=True, default=None)
    class Meta(WorkSummarySerializer.Meta):
        fields = (*WorkSummarySerializer.Meta.fields, "draft_title")


class WorkCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=180)
    description = serializers.CharField(max_length=1500, allow_blank=True, required=False, trim_whitespace=False)
    text = serializers.CharField(max_length=100_000, allow_blank=True, trim_whitespace=False)
    language = serializers.PrimaryKeyRelatedField(queryset=Language.objects.all())
    genre = serializers.PrimaryKeyRelatedField(queryset=Genre.objects.all())
    kind = serializers.ChoiceField(choices=Work.Kind.choices)
