from django import forms
from django.contrib import admin
from django.contrib.auth import get_user_model

from apps.publications.models import Work

from .reviewers import EDITORS, review_filter
from .models import (
    Translation,
    TranslationPermission,
    TranslationRequest,
    TranslationReviewPolicy,
    TranslationVersion,
    TranslationVote,
)


class ReadOnlyTranslationAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Translation)
class TranslationAdmin(ReadOnlyTranslationAdmin):
    list_display = [
        "source_version__title", "request__target_language", "translator", "status", "updated_at",
    ]
    list_filter = ["status", "request__target_language"]
    search_fields = ["source_version__title", "translator__username"]
    list_select_related = ["request__target_language", "source_version", "translator"]

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        if request.user.is_superuser:
            return queryset
        return queryset.filter(review_filter(request.user))

    def get_exclude(self, request, obj=None):
        if not request.user.is_superuser:
            return ("title", "text", "review_note")
        return super().get_exclude(request, obj)


@admin.register(TranslationRequest)
class TranslationRequestAdmin(ReadOnlyTranslationAdmin):
    list_display = ["work", "target_language", "created_at"]
    list_filter = ["target_language"]
    list_select_related = ["work", "target_language"]


@admin.register(TranslationPermission)
class TranslationPermissionAdmin(ReadOnlyTranslationAdmin):
    list_display = ["translation", "granted_by", "granted_at", "revoked_at"]
    list_select_related = ["translation", "granted_by"]


@admin.register(TranslationVersion)
class TranslationVersionAdmin(ReadOnlyTranslationAdmin):
    list_display = ["title", "translation", "number", "approved_by", "published_at"]
    search_fields = ["title", "approved_by__username"]
    list_select_related = ["translation", "approved_by"]


@admin.register(TranslationVote)
class TranslationVoteAdmin(ReadOnlyTranslationAdmin):
    list_display = ["request", "user", "created_at"]
    list_select_related = ["request", "user"]


class TranslationReviewPolicyForm(forms.ModelForm):
    public_domain = forms.BooleanField(required=False, label="Подтверждаю общественное достояние")

    class Meta:
        model = TranslationReviewPolicy
        fields = ("work", "editor", "basis")

    def clean(self):
        fields = super().clean()
        work = fields.get("work") or getattr(self.instance, "work", None)
        if not work:
            return fields
        Work.objects.select_for_update().get(pk=work.pk)
        editor = fields.get("editor")
        if bool(editor) == bool(fields.get("public_domain")):
            raise forms.ValidationError("Выберите редактора или подтвердите общественное достояние.")
        if editor and Translation.objects.filter(
            request__work=work, translator=editor
        ).exclude(status__in=[Translation.Status.CANCELLED, Translation.Status.REJECTED]).exists():
            self.add_error("editor", "Этот редактор уже участвует в переводе произведения.")
        return fields


@admin.register(TranslationReviewPolicy)
class TranslationReviewPolicyAdmin(admin.ModelAdmin):
    form = TranslationReviewPolicyForm
    list_display = ("work", "editor", "basis")
    search_fields = ("work__current_version__title", "editor__username", "basis")
    autocomplete_fields = ("work",)
    actions = None

    def get_readonly_fields(self, request, obj=None):
        return ("work",) if obj else ()

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "editor":
            kwargs["queryset"] = get_user_model().objects.filter(is_active=True, groups__name=EDITORS)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    has_add_permission = has_change_permission = has_delete_permission = has_view_permission

    def delete_model(self, request, obj):
        Work.objects.select_for_update().get(pk=obj.work_id)
        super().delete_model(request, obj)
