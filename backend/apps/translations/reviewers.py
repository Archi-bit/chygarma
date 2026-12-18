from django.contrib.auth import get_user_model
from django.db.models import Q

from apps.publications.models import Work

EDITORS = "Editors"
MODERATORS = "Moderators"
VERIFIED = "Verified Translators"


def verified_translator(user):
    return any(group.name == VERIFIED for group in user.groups.all())


def review_kind(work):
    policy = getattr(work, "translation_policy", None)
    if policy and policy.editor_id:
        return "delegated"
    if policy or work.kind == Work.Kind.FOLKLORE:
        return "editorial"
    return "author"


def can_apply(work, user):
    policy = getattr(work, "translation_policy", None)
    return user.is_authenticated and not (policy and policy.editor_id == user.pk)


def reviewers_for(work):
    users = get_user_model().objects.filter(is_active=True)
    kind = review_kind(work)
    if kind == "author":
        return users.filter(pk=work.author_id)
    if kind == "delegated":
        return users.filter(pk=work.translation_policy.editor_id, groups__name=EDITORS)
    return users.filter(
        Q(groups__name__in=[EDITORS, MODERATORS]) | Q(is_superuser=True)
    ).distinct()


def review_filter(user, prefix="request__work__"):
    """Scope the review inbox and notifications to the current reviewer."""
    policy = prefix + "translation_policy__"
    groups = set(user.groups.values_list("name", flat=True))
    folklore = Q(**{prefix + "kind": Work.Kind.FOLKLORE})
    default = Q(**{policy + "isnull": True})
    scope = default & ~folklore & Q(**{prefix + "author_id": user.pk})
    public = Q(**{prefix + "status": Work.Status.PUBLISHED, prefix + "author__is_active": True})
    if EDITORS in groups:
        scope |= public & Q(**{policy + "editor_id": user.pk})
    if user.is_superuser or groups.intersection({EDITORS, MODERATORS}):
        scope |= public & (folklore | ~default) & Q(**{policy + "editor_id__isnull": True})
    return scope
