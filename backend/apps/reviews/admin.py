from django.contrib import admin

from apps.moderation.admin_actions import hide_reviews
from apps.reviews.models import Review


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("id", "work", "author", "parent", "created_at", "is_hidden", "removed_at")
    list_filter = ("is_hidden",)
    list_select_related = ("work", "author", "parent")
    actions = [hide_reviews]

    def has_hide_review_permission(self, request):
        return request.user.has_perm("moderation.hide_review")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
