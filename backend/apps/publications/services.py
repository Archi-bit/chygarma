from django.db import transaction
from rest_framework.exceptions import APIException, NotFound

from common.hashing import content_hash

from .models import Work, WorkDraft, WorkVersion


class WorkConflict(APIException):
    status_code = 409
    default_detail = "The requested operation conflicts with the current work state."


def locked_work(work_id, author):
    try:
        work = Work.objects.select_for_update().get(pk=work_id, author=author)
    except Work.DoesNotExist as exc:
        raise NotFound() from exc
    if work.status == Work.Status.HIDDEN:
        raise WorkConflict("This work has been hidden by moderation.")
    return work


@transaction.atomic
def create_work(author, **fields):
    draft_fields = {key: fields.pop(key) for key in ("title", "description", "text") if key in fields}
    work = Work.objects.create(author=author, **fields)
    WorkDraft.objects.create(work=work, **draft_fields)
    return work


@transaction.atomic
def update_draft(work_id, author, revision, **fields):
    work = locked_work(work_id, author)
    draft = WorkDraft.objects.filter(work=work).first()
    if draft is None or draft.revision != revision:
        raise WorkConflict("Reload the draft before saving.")
    metadata = {key: fields.pop(key) for key in ("language", "genre", "kind") if key in fields}
    if metadata and work.first_published_at is not None:
        raise WorkConflict("Metadata is fixed after the first publication.")
    for key, value in metadata.items():
        setattr(work, key, value)
    for key, value in fields.items():
        setattr(draft, key, value)
    draft.revision += 1
    draft.save()
    work.last_draft_revision = draft.revision
    work.save(update_fields=["last_draft_revision", "updated_at", *metadata])
    return draft


@transaction.atomic
def new_draft(work_id, author):
    work = locked_work(work_id, author)
    existing = WorkDraft.objects.filter(work=work).first()
    if existing:
        return existing
    version = work.current_version
    if version is None:
        raise WorkConflict("There is no published version to edit.")
    work.last_draft_revision += 1
    work.save(update_fields=["last_draft_revision", "updated_at"])
    return WorkDraft.objects.create(
        work=work, title=version.title, description=version.description,
        text=version.text, revision=work.last_draft_revision,
    )


@transaction.atomic
def publish_work(work_id, author, revision):
    work = locked_work(work_id, author)
    draft = WorkDraft.objects.filter(work=work).first()
    if draft is None or draft.revision != revision:
        raise WorkConflict("Reload the draft before publishing.")
    if not draft.text.strip():
        raise WorkConflict("Add the work text before publishing.")
    number = work.current_version.number + 1 if work.current_version_id else 1
    payload = {"title": draft.title, "description": draft.description, "text": draft.text}
    version = WorkVersion.objects.create(
        work=work, number=number, content_hash=content_hash(payload), **payload
    )
    work.current_version = version
    work.first_published_at = work.first_published_at or version.published_at
    work.status = Work.Status.PUBLISHED
    work.save(update_fields=["current_version", "first_published_at", "status", "updated_at"])
    draft.delete()
    return work


@transaction.atomic
def archive_work(work_id, author):
    work = locked_work(work_id, author)
    if work.status == Work.Status.ARCHIVED:
        return work
    if work.status != Work.Status.PUBLISHED:
        raise WorkConflict("Only a published work can be archived.")
    work.status = Work.Status.ARCHIVED
    work.save(update_fields=["status", "updated_at"])
    return work
