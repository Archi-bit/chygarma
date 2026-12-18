from django.db.models import Q
from rest_framework import serializers

from apps.publications.models import Language

from .models import Translation, TranslationRequest
from .reviewers import can_apply, review_kind, verified_translator
from .services import TRANSITIONS, available_actions, is_public


class RequestFilters(serializers.Serializer):
    work = serializers.UUIDField(required=False)


class TranslationFilters(serializers.Serializer):
    role = serializers.ChoiceField(choices=["author", "translator"], required=False)

    def for_user(self, user):
        role = self.validated_data.get("role")
        author = Q(reviewer_access=True)
        translator = Q(translator=user)
        if role == "author":
            return author
        if role == "translator":
            return translator
        return author | translator


class RequestWriteSerializer(serializers.Serializer):
    work = serializers.UUIDField()
    target_language = serializers.PrimaryKeyRelatedField(queryset=Language.objects.all())


class RequestSerializer(serializers.ModelSerializer):
    work_title = serializers.CharField(source="work.current_version.title")
    source_language = serializers.CharField(source="work.language_id")
    vote_count = serializers.IntegerField()
    voted = serializers.BooleanField()
    review_kind = serializers.SerializerMethodField()
    can_apply = serializers.SerializerMethodField()
    has_translator = serializers.BooleanField(read_only=True)
    my_application_id = serializers.UUIDField(read_only=True, allow_null=True)

    class Meta:
        model = TranslationRequest
        fields = [
            "id", "work", "work_title", "source_language", "target_language",
            "vote_count", "voted", "review_kind", "can_apply", "has_translator", "my_application_id", "created_at",
        ]

    def get_can_apply(self, request) -> bool:
        return can_apply(request.work, self.context["request"].user)

    def get_review_kind(self, request) -> str:
        return review_kind(request.work)


class ParticipantSerializer(serializers.Serializer):
    username = serializers.CharField()
    display_name = serializers.CharField()


class TranslationSourceSerializer(serializers.ModelSerializer):
    work = serializers.UUIDField(source="request.work_id")
    source_number = serializers.IntegerField(source="source_version.number")
    source_title = serializers.CharField(source="source_version.title")
    source_text = serializers.CharField(source="source_version.text")
    source_language = serializers.CharField(source="request.work.language_id")
    target_language = serializers.CharField(source="request.target_language_id")
    verified_translator = serializers.SerializerMethodField()
    translator = ParticipantSerializer()
    author = ParticipantSerializer(source="request.work.author")

    class Meta:
        model = Translation
        fields = [
            "id", "work", "source_version", "source_number", "source_title", "source_text",
            "source_language", "target_language", "translator", "author", "verified_translator",
        ]

    def get_verified_translator(self, translation) -> bool:
        return verified_translator(translation.translator)


class TranslationSerializer(TranslationSourceSerializer):
    source_text = serializers.SerializerMethodField()
    review_kind = serializers.SerializerMethodField()
    work_title = serializers.CharField(source="source_version.title")
    has_published_version = serializers.SerializerMethodField()
    allowed_actions = serializers.SerializerMethodField()

    class Meta(TranslationSourceSerializer.Meta):
        fields = TranslationSourceSerializer.Meta.fields + [
            "request", "work_title", "review_kind", "status", "title", "text", "review_note",
            "has_published_version", "allowed_actions", "updated_at",
        ]

    def get_review_kind(self, translation) -> str:
        return review_kind(translation.request.work)

    def to_representation(self, instance):
        fields = super().to_representation(instance)
        if (
            fields["review_kind"] != "author"
            and self.context["request"].user.pk != instance.translator_id
            and instance.status not in (Translation.Status.SUBMITTED, Translation.Status.PUBLISHED)
        ):
            fields["title"] = ""
            if "text" in fields:
                fields["text"] = ""
        return fields

    def get_source_text(self, translation) -> str:
        work = translation.request.work
        if work.author_id == self.context["request"].user.pk or is_public(work):
            return translation.source_version.text
        return ""

    def get_allowed_actions(self, translation) -> list[str]:
        return available_actions(
            translation, self.context["request"].user, translation.request.work
        )

    def get_has_published_version(self, translation) -> bool:
        return translation.published_version_id is not None


class PublishedTranslationSerializer(TranslationSourceSerializer):
    title = serializers.CharField(source="published_version.title")
    text = serializers.CharField(source="published_version.text")
    number = serializers.IntegerField(source="published_version.number")
    published_at = serializers.DateTimeField(source="published_version.published_at")
    content_hash = serializers.CharField(source="published_version.content_hash")
    is_current_source = serializers.SerializerMethodField()

    class Meta(TranslationSourceSerializer.Meta):
        fields = TranslationSourceSerializer.Meta.fields + [
            "title", "text", "number", "published_at", "content_hash", "is_current_source",
        ]

    def get_is_current_source(self, translation) -> bool:
        return translation.source_version_id == translation.request.work.current_version_id


class TranslationSummarySerializer(TranslationSerializer):
    class Meta(TranslationSerializer.Meta):
        fields = [
            field for field in TranslationSerializer.Meta.fields
            if field not in {"source_text", "text"}
        ]


class PublishedTranslationSummarySerializer(PublishedTranslationSerializer):
    class Meta(PublishedTranslationSerializer.Meta):
        fields = [
            field for field in PublishedTranslationSerializer.Meta.fields
            if field not in {"source_text", "text"}
        ]


class DraftSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200, required=False)
    text = serializers.CharField(max_length=100000, required=False, trim_whitespace=False)

    def validate(self, attributes):
        if not attributes:
            raise serializers.ValidationError("Provide a title or text to update.")
        return attributes

    def validate_text(self, text):
        if not text.strip():
            raise serializers.ValidationError("Enter some text.")
        return text


class TransitionSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=list(TRANSITIONS))
    note = serializers.CharField(required=False, max_length=2000, allow_blank=True)
    expected_updated_at = serializers.DateTimeField(
        required=False,
        help_text="Required for approve and request_changes. Use updated_at from the reviewed submission.",
    )
