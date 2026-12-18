from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError

from apps.publications.models import Work
from common.hashing import content_hash

from .models import (
    Translation,
    TranslationPermission,
    TranslationRequest,
    TranslationVersion,
    TranslationVote,
)
from .notifications import notify
from .reviewers import can_apply, review_kind, reviewers_for

Status = Translation.Status

REVIEW_TRANSITIONS = {
    "authorize": {Status.REQUESTED},
    "reject": {Status.REQUESTED},
    "request_changes": {Status.SUBMITTED},
    "approve": {Status.SUBMITTED},
    "revoke": set(Translation.OFFICIAL),
}
TRANSLATOR_TRANSITIONS = {
    "submit": {Status.IN_PROGRESS},
    "revise": {Status.PUBLISHED},
    "cancel": {Status.REQUESTED, *Translation.OFFICIAL},
}
TRANSITIONS = {
    "authorize": Status.AUTHORIZED,
    "reject": Status.REJECTED,
    "request_changes": Status.CHANGES_REQUESTED,
    "approve": Status.PUBLISHED,
    "revoke": Status.CANCELLED,
    "submit": Status.SUBMITTED,
    "revise": Status.IN_PROGRESS,
    "cancel": Status.CANCELLED,
}
WITHDRAWAL_ACTIONS = {"cancel", "reject", "revoke"}
REVIEW_DECISIONS = {"approve", "request_changes"}


class TranslationConflict(APIException):
    status_code = 409
    default_code = "translation_conflict"


def is_public(work):
    return work.status == Work.Status.PUBLISHED and work.author.is_active


def _locked_work(work_id, *, require_public=True):
    work = get_object_or_404(Work.objects.select_for_update(of=("self",)), pk=work_id)
    if require_public and not is_public(work):
        raise Http404
    return work


@transaction.atomic
def request_translation(*, work_id, target_language, user):
    work = _locked_work(work_id)
    if work.language_id == target_language.pk:
        raise ValidationError({"target_language": "Choose a language other than the original."})
    translation_request, created = TranslationRequest.objects.get_or_create(
        work=work, target_language=target_language
    )
    TranslationVote.objects.get_or_create(request=translation_request, user=user)
    if created:
        notify(translation_request, "request", user)
    return translation_request, created


@transaction.atomic
def set_vote(*, translation_request, user, supported):
    _locked_work(translation_request.work_id)
    if supported:
        TranslationVote.objects.get_or_create(request=translation_request, user=user)
    else:
        TranslationVote.objects.filter(request=translation_request, user=user).delete()


@transaction.atomic
def apply_for_translation(*, translation_request, translator):
    work = _locked_work(translation_request.work_id)
    if not can_apply(work, translator):
        raise PermissionDenied()
    applications = Translation.objects.filter(
        request=translation_request, source_version=work.current_version
    )
    existing = applications.filter(translator=translator).exclude(
        status__in=[Status.REJECTED, Status.CANCELLED]
    ).first()
    if existing is not None:
        return existing, False
    translation = Translation.objects.create(
        request=translation_request, source_version=work.current_version, translator=translator
    )
    notify(translation_request, "apply", translator, translation=translation)
    return translation, True


def can_review(translation, user, work):
    if review_kind(work) == "author":
        return work.author_id == user.pk
    if translation.translator_id == user.pk or not is_public(work):
        return False
    if hasattr(translation, "reviewer_access"):
        return translation.reviewer_access
    return reviewers_for(work).filter(pk=user.pk).exists()


def available_actions(translation, user, work):
    if not user.is_authenticated:
        return []
    actions = []
    if can_review(translation, user, work):
        actions.extend(
            action for action, statuses in REVIEW_TRANSITIONS.items()
            if translation.status in statuses
        )
    if translation.translator_id == user.pk:
        actions.extend(
            action for action, statuses in TRANSLATOR_TRANSITIONS.items()
            if translation.status in statuses
            and (action != "cancel" or not translation.published_version_id)
        )
        if translation.status in Translation.DRAFT_EDITABLE:
            actions.append("edit")
    if is_public(work) and translation.translator.is_active:
        return actions
    return [action for action in actions if action in WITHDRAWAL_ACTIONS]


def _locked_translation(translation):
    work = _locked_work(translation.request.work_id, require_public=False)
    locked = Translation.objects.select_for_update().get(pk=translation.pk)
    return locked, work


def _active_permission(translation):
    permission = getattr(translation, "permission", None)
    if permission is None or permission.revoked_at is not None:
        raise TranslationConflict("Permission must be granted first.")
    return permission


@transaction.atomic
def edit_translation(*, translation, user, title=None, text=None):
    locked, work = _locked_translation(translation)
    if locked.translator_id != user.pk:
        raise PermissionDenied()
    if "edit" not in available_actions(locked, user, work):
        raise TranslationConflict("This translation cannot be edited in its current state.")
    _active_permission(locked)
    if title is not None:
        locked.title = title
    if text is not None:
        locked.text = text
    locked.status = Status.IN_PROGRESS
    locked.save(update_fields=["title", "text", "status", "updated_at"])
    return locked


@transaction.atomic
def transition_translation(*, translation, user, action, note="", expected_updated_at=None):
    locked, work = _locked_translation(translation)
    if action in REVIEW_TRANSITIONS:
        if not can_review(locked, user, work):
            raise PermissionDenied()
    elif locked.translator_id != user.pk:
        raise PermissionDenied()
    if action not in available_actions(locked, user, work):
        raise TranslationConflict("This action is unavailable in the current state.")
    if action in REVIEW_DECISIONS:
        if expected_updated_at is None:
            raise ValidationError({
                "expected_updated_at": "Provide the timestamp of the reviewed submission."
            })
        if expected_updated_at != locked.updated_at:
            raise TranslationConflict("The submission changed. Reload it before reviewing.")

    if action == "authorize":
        TranslationPermission.objects.create(translation=locked, granted_by=user)
    elif action in {"revoke", "cancel"}:
        if locked.status in Translation.OFFICIAL:
            permission = _active_permission(locked)
            permission.revoked_at = timezone.now()
            permission.save(update_fields=["revoked_at"])
    elif action != "reject":
        _active_permission(locked)

    if action in {"submit", "approve"} and not (locked.title.strip() and locked.text.strip()):
        raise ValidationError({"text": "Add a title and text before submitting."})
    if action == "approve":
        snapshot = {"title": locked.title, "text": locked.text}
        number = locked.published_version.number + 1 if locked.published_version_id else 1
        locked.published_version = TranslationVersion.objects.create(
            translation=locked,
            number=number,
            approved_by=user,
            content_hash=content_hash(snapshot),
            **snapshot,
        )
    if action in REVIEW_TRANSITIONS:
        locked.review_note = note

    locked.status = TRANSITIONS[action]
    locked.save(update_fields=["status", "review_note", "published_version", "updated_at"])
    notify(locked.request, action, user, translation=locked)
    return locked
