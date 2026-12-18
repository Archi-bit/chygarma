from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from apps.moderation.models import ModerationAction, Report
from apps.publications.models import Work
from apps.reviews.models import Review


class WorkModerationAdminMixin:
    def has_hide_work_permission(self, request):
        return request.user.has_perm("moderation.hide_work")


class UserModerationAdminMixin:
    def has_block_account_permission(self, request):
        return request.user.has_perm("moderation.block_user")


def audit(request, action, target):
    ModerationAction.objects.create(
        moderator=request.user, action=action, target_id=str(target.pk)
    )


@admin.action(permissions=["hide_work"], description="Hide selected publications")
@transaction.atomic
def hide_works(modeladmin, request, queryset):
    if not modeladmin.has_hide_work_permission(request):
        raise PermissionDenied
    works = (
        Work.objects.filter(
            pk__in=queryset.values("pk"),
            status__in=(Work.Status.PUBLISHED, Work.Status.ARCHIVED),
            first_published_at__isnull=False,
        )
        .order_by("pk")
        .select_for_update()
    )
    updated = 0
    for work in works:
        work.status = Work.Status.HIDDEN
        work.save(update_fields=["status", "updated_at"])
        audit(request, ModerationAction.Action.HIDE_WORK, work)
        updated += 1
    modeladmin.message_user(request, f"Works hidden: {updated}.", messages.SUCCESS)


@admin.action(permissions=["hide_review"], description="Hide selected reviews")
@transaction.atomic
def hide_reviews(modeladmin, request, queryset):
    if not modeladmin.has_hide_review_permission(request):
        raise PermissionDenied
    work_ids = queryset.order_by().values("work_id")
    list(Work.objects.filter(pk__in=work_ids).order_by("pk").select_for_update())
    reviews = (
        Review.objects.filter(pk__in=queryset.values("pk"), is_hidden=False)
        .filter(removed_at__isnull=True)
        .order_by("pk")
        .select_for_update()
    )
    updated = 0
    for review in reviews:
        review.is_hidden = True
        review.save(update_fields=["is_hidden", "updated_at"])
        audit(request, ModerationAction.Action.HIDE_REVIEW, review)
        updated += 1
    modeladmin.message_user(request, f"Reviews hidden: {updated}.", messages.SUCCESS)


@transaction.atomic
def change_account_access(modeladmin, request, queryset, *, activate):
    if not modeladmin.has_block_account_permission(request):
        raise PermissionDenied
    accounts = (
        queryset.model.objects.filter(
            pk__in=queryset.values("pk"), is_superuser=False, is_active=not activate
        )
        .exclude(pk=request.user.pk)
        .order_by("pk")
        .select_for_update()
    )
    if not request.user.is_superuser:
        accounts = accounts.filter(is_staff=False)
    action = (
        ModerationAction.Action.UNBLOCK_USER if activate else ModerationAction.Action.BLOCK_USER
    )
    updated = 0
    for account in accounts:
        account.is_active = activate
        account.save(update_fields=["is_active"])
        audit(request, action, account)
        updated += 1
    modeladmin.message_user(request, f"Accounts updated: {updated}.", messages.SUCCESS)


@admin.action(permissions=["block_account"], description="Block selected accounts")
def block_users(modeladmin, request, queryset):
    change_account_access(modeladmin, request, queryset, activate=False)


@admin.action(permissions=["block_account"], description="Unblock selected accounts")
def unblock_users(modeladmin, request, queryset):
    change_account_access(modeladmin, request, queryset, activate=True)


@transaction.atomic
def decide_reports(modeladmin, request, queryset, *, accepted):
    if not modeladmin.has_review_report_permission(request):
        raise PermissionDenied
    reports = (
        Report.objects.filter(pk__in=queryset.values("pk"), status=Report.Status.PENDING)
        .order_by("pk")
        .select_for_update()
    )
    action = (
        ModerationAction.Action.RESOLVE_REPORT if accepted else ModerationAction.Action.REJECT_REPORT
    )
    updated = 0
    for report in reports:
        report.status = Report.Status.RESOLVED if accepted else Report.Status.REJECTED
        report.reviewed_at = timezone.now()
        report.reviewed_by = request.user
        report.save(update_fields=["status", "reviewed_at", "reviewed_by"])
        audit(request, action, report)
        updated += 1
    modeladmin.message_user(request, f"Reports reviewed: {updated}.", messages.SUCCESS)


@admin.action(permissions=["review_report"], description="Resolve selected reports")
def resolve_reports(modeladmin, request, queryset):
    decide_reports(modeladmin, request, queryset, accepted=True)


@admin.action(permissions=["review_report"], description="Reject selected reports")
def reject_reports(modeladmin, request, queryset):
    decide_reports(modeladmin, request, queryset, accepted=False)
