from django.contrib import admin

from apps.moderation.admin_actions import reject_reports, resolve_reports
from apps.moderation.models import ModerationAction, Report


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ("id", "kind", "status", "reporter", "created_at", "reviewed_at")
    list_filter = ("kind", "status")
    actions = [resolve_reports, reject_reports]

    def has_review_report_permission(self, request):
        return request.user.has_perm("moderation.review_report")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ModerationAction)
class ModerationActionAdmin(admin.ModelAdmin):
    list_display = ("action", "target_id", "moderator", "created_at")
    list_filter = ("action",)
    search_fields = ("target_id",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
