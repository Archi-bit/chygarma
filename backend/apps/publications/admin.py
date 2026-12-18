from django.contrib import admin

from apps.moderation.admin_actions import WorkModerationAdminMixin, hide_works

from .models import Genre, Language, Work, WorkVersion


@admin.register(Work)
class WorkAdmin(WorkModerationAdminMixin, admin.ModelAdmin):
    list_display = ("id", "author", "status", "language", "first_published_at")
    list_filter = ("status", "language", "kind")
    search_fields = ("current_version__title", "author__username")
    readonly_fields = (
        "id", "author", "status", "language", "genre", "kind", "current_version",
        "first_published_at", "created_at", "updated_at", "last_draft_revision",
    )
    actions = [hide_works]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(WorkVersion)
class WorkVersionAdmin(admin.ModelAdmin):
    list_display = ("work", "number", "title", "published_at")
    search_fields = ("title", "content_hash")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register(Language)
admin.site.register(Genre)
