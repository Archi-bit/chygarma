from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.db import DatabaseError, IntegrityError, connections, transaction
from django.test import RequestFactory, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.publications.models import Genre, Language, Work, WorkVersion

from .models import Translation, TranslationRequest, TranslationReviewPolicy, TranslationVersion, TranslationVote
from .services import (
    TranslationConflict,
    apply_for_translation,
    edit_translation,
    request_translation,
    transition_translation,
)


def add_source_version(work, *, number=1, text="Өрүк гүлдөдү."):
    version = WorkVersion.objects.create(
        work=work, number=number, title="Көңүл", text=text, content_hash="0" * 64
    )
    work.current_version = version
    work.status = Work.Status.PUBLISHED
    work.first_published_at = work.first_published_at or timezone.now()
    work.save()
    return version


def create_fixtures():
    user_model = get_user_model()
    author, translator, reader, other = [
        user_model.objects.create_user(
            username=name, email=f"{name}@example.test", display_name=name
        )
        for name in ("author", "translator", "reader", "other")
    ]
    original, _ = Language.objects.get_or_create(code="ky", defaults={"name": "Кыргызча"})
    target, _ = Language.objects.get_or_create(code="ru", defaults={"name": "Русский"})
    genre, _ = Genre.objects.get_or_create(slug="lyric", defaults={"name": "Лирика"})
    work = Work.objects.create(
        author=author, language=original, genre=genre, kind=Work.Kind.POETRY
    )
    add_source_version(work)
    return author, translator, reader, other, work, target


@override_settings(CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}})
class TranslationAPITests(APITestCase):
    def setUp(self):
        # The same fixture users share DRF throttle counters across these tests.
        cache.clear()

    @classmethod
    def setUpTestData(cls):
        cls.author, cls.translator, cls.reader, cls.other, cls.work, cls.target = create_fixtures()

    def start_translation(self):
        self.client.force_authenticate(self.reader)
        requested = self.client.post(
            reverse("translation-request-list"),
            {"work": self.work.pk, "target_language": self.target.pk},
        )
        self.assertEqual(requested.status_code, 201, requested.data)
        self.client.force_authenticate(self.translator)
        applied = self.client.post(reverse("translation-request-apply", args=[requested.data["id"]]))
        self.assertEqual(applied.status_code, 201, applied.data)
        return applied.data["id"]

    def transition(self, user, translation_id, action, **fields):
        self.client.force_authenticate(user)
        return self.client.post(
            reverse("translation-transition", args=[translation_id]), {"action": action, **fields}
        )

    def edit(self, translation_id, body):
        self.client.force_authenticate(self.translator)
        return self.client.patch(
            reverse("translation-detail", args=[translation_id]), {"title": "Тепло", "text": body}
        )

    def publish_translation(self):
        translation_id = self.start_translation()
        self.assertEqual(self.transition(self.author, translation_id, "authorize").status_code, 200)
        self.assertEqual(self.edit(translation_id, "Абрикос расцвёл.").status_code, 200)
        submission = self.transition(self.translator, translation_id, "submit")
        self.assertEqual(submission.status_code, 200)
        approval = self.transition(
            self.author, translation_id, "approve", expected_updated_at=submission.data["updated_at"]
        )
        self.assertEqual(approval.status_code, 200)
        return translation_id

    def test_request_vote_and_public_filter(self):
        request_list = reverse("translation-request-list")
        payload = {"work": self.work.pk, "target_language": self.target.pk}
        self.assertEqual(self.client.post(request_list, payload).status_code, 403)
        self.client.force_authenticate(self.reader)
        self.assertEqual(self.client.post(
            request_list, {**payload, "target_language": self.work.language_id}
        ).status_code, 400)
        created = self.client.post(request_list, payload)
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.data["vote_count"], 1)
        self.assertTrue(created.data["voted"])
        self.assertEqual(self.client.post(request_list, payload).status_code, 200)

        vote = reverse("translation-request-vote", args=[created.data["id"]])
        self.client.force_authenticate(self.other)
        for _ in range(2):
            self.assertEqual(self.client.put(vote).data["vote_count"], 2)
        for _ in range(2):
            self.assertEqual(self.client.delete(vote).data["vote_count"], 1)
        self.assertFalse(self.client.get(request_list, {"work": self.work.pk}).data["results"][0]["voted"])
        self.assertEqual(TranslationVote.objects.count(), 1)

        self.work.status = Work.Status.ARCHIVED
        self.work.save(update_fields=["status"])
        self.assertEqual(self.client.get(request_list).data["count"], 0)
        self.assertEqual(self.client.put(vote).status_code, 404)

    def test_request_availability_and_private_application_follow_source_version(self):
        translation_id = self.start_translation()
        request_id = TranslationRequest.objects.get().pk
        detail = reverse("translation-request-detail", args=[request_id])
        apply = reverse("translation-request-apply", args=[request_id])
        pending = self.client.get(detail).data
        self.assertFalse(pending["has_translator"])
        self.assertEqual(pending["my_application_id"], translation_id)

        self.assertEqual(self.transition(self.author, translation_id, "authorize").status_code, 200)
        for user in (None, self.reader):
            self.client.force_authenticate(user)
            assigned = self.client.get(detail).data
            self.assertTrue(assigned["has_translator"])
            self.assertIsNone(assigned["my_application_id"])
        self.assertEqual(self.client.post(apply).status_code, 201)
        self.assertEqual(self.client.post(apply).status_code, 200)
        self.client.force_authenticate(self.translator)
        self.assertEqual(self.client.get(detail).data["my_application_id"], translation_id)

        add_source_version(self.work, number=2)
        updated = self.client.get(detail).data
        self.assertFalse(updated["has_translator"])
        self.assertIsNone(updated["my_application_id"])
        self.assertEqual(self.client.post(apply).status_code, 201)

    def test_independent_publications_and_revocation(self):
        first = self.publish_translation()
        demand = TranslationRequest.objects.get()
        self.other.groups.add(Group.objects.get_or_create(name="Verified Translators")[0])
        second, _ = apply_for_translation(translation_request=demand, translator=self.other)
        self.assertEqual(self.transition(self.other, second.pk, "authorize").status_code, 403)
        self.assertEqual(self.transition(self.author, second.pk, "authorize").status_code, 200)
        edit_translation(translation=second, user=self.other, title="Другой", text="Вариант")
        sent = self.transition(self.other, second.pk, "submit")
        self.assertEqual(self.transition(
            self.author, second.pk, "approve", expected_updated_at=sent.data["updated_at"]
        ).status_code, 200)
        self.client.force_authenticate(None)
        entries = self.client.get(reverse("translation-public")).data["results"]
        self.assertEqual({item["id"]: item["verified_translator"] for item in entries},
                         {first: False, str(second.pk): True})
        self.assertEqual(self.transition(self.author, first, "revoke").status_code, 200)
        self.assertEqual(self.client.get(reverse("translation-public")).data["count"], 1)

    def test_delegated_review_requires_both_assignment_and_current_role(self):
        translation_id = self.start_translation()
        editors = Group.objects.get_or_create(name="Editors")[0]
        self.other.groups.add(editors)
        self.reader.groups.add(editors)
        self.assertEqual(self.transition(self.other, translation_id, "authorize").status_code, 404)
        TranslationReviewPolicy.objects.create(work=self.work, editor=self.other, basis="Consent")
        for user in (self.reader, self.author):
            self.assertEqual(self.transition(user, translation_id, "authorize").status_code, 404)
        self.assertEqual(self.transition(self.other, translation_id, "authorize").status_code, 200)
        self.other.groups.remove(editors)
        self.assertEqual(self.transition(self.other, translation_id, "revoke").status_code, 404)

    def test_delegation_blocks_conflicts_and_private_drafts_in_admin(self):
        from .admin import TranslationReviewPolicyForm

        translation_id = self.start_translation()
        editors = Group.objects.get_or_create(name="Editors")[0]
        self.other.groups.add(editors)
        self.translator.groups.add(editors)
        form = TranslationReviewPolicyForm(data={
            "work": self.work.pk, "editor": self.translator.pk, "basis": "Consent"
        })
        self.assertIn("editor", form.errors)
        TranslationReviewPolicy.objects.create(work=self.work, editor=self.other, basis="Consent")
        self.client.force_authenticate(self.other)
        request_id = TranslationRequest.objects.get().pk
        detail = reverse("translation-request-detail", args=[request_id])
        self.assertFalse(self.client.get(detail).data["can_apply"])
        apply = reverse("translation-request-apply", args=[request_id])
        self.assertEqual(self.client.post(apply).status_code, 403)
        self.assertEqual(self.transition(self.other, translation_id, "authorize").status_code, 200)
        self.assertEqual(self.edit(translation_id, "Личный черновик").status_code, 200)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(reverse("translation-detail", args=[translation_id])).data["text"], "")
        self.reader.groups.add(Group.objects.get_or_create(name="Moderators")[0])
        request = RequestFactory().get("/")
        request.user = self.reader
        model_admin = admin.site._registry[Translation]
        self.assertFalse(model_admin.get_queryset(request).filter(pk=translation_id).exists())

    def test_public_domain_and_folklore_editorial_review(self):
        self.other.groups.add(Group.objects.get_or_create(name="Moderators")[0])
        self.reader.groups.add(Group.objects.get_or_create(name="Editors")[0])
        self.translator.groups.add(Group.objects.get_or_create(name="Editors")[0])
        TranslationReviewPolicy.objects.create(work=self.work, basis="Archive")
        translation_id = self.start_translation()
        self.assertEqual(self.transition(self.translator, translation_id, "authorize").status_code, 403)
        self.assertEqual(self.transition(self.other, translation_id, "authorize").status_code, 200)
        self.assertEqual(self.edit(translation_id, "Текст").status_code, 200)
        sent = self.transition(self.translator, translation_id, "submit")
        self.assertEqual(self.transition(
            self.reader, translation_id, "approve", expected_updated_at=sent.data["updated_at"]
        ).status_code, 200)
        version = TranslationVersion.objects.get()
        self.assertEqual(version.approved_by_id, self.reader.pk)
        self.assertEqual(version.translation.permission.granted_by_id, self.other.pk)

        folklore = Work.objects.create(
            author=self.author, language=self.work.language, genre=self.work.genre,
            kind=Work.Kind.FOLKLORE,
        )
        add_source_version(folklore)
        request, _ = request_translation(
            work_id=folklore.pk, target_language=self.target, user=self.reader
        )
        item, _ = apply_for_translation(translation_request=request, translator=self.translator)
        self.assertEqual(self.transition(self.author, item.pk, "authorize").status_code, 404)
        self.assertEqual(self.transition(self.other, item.pk, "authorize").status_code, 200)

    def test_roles_invalid_transitions_and_feedback(self):
        translation_id = self.start_translation()
        detail = reverse("translation-detail", args=[translation_id])
        published = reverse("translation-published", args=[translation_id])
        self.assertEqual(self.edit(translation_id, "Текст").status_code, 409)
        self.assertEqual(self.transition(self.translator, translation_id, "authorize").status_code, 403)
        self.assertEqual(self.transition(self.other, translation_id, "approve").status_code, 404)
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertEqual(self.client.get(published).status_code, 404)
        self.assertEqual(self.transition(self.author, translation_id, "authorize").status_code, 200)
        self.assertEqual(self.transition(self.author, translation_id, "approve").status_code, 409)
        self.assertEqual(self.edit(translation_id, "  ").status_code, 400)
        self.assertEqual(self.client.patch(detail, {}).status_code, 400)
        self.assertEqual(self.client.patch(detail, {"title": "Тепло"}).status_code, 200)
        self.assertEqual(self.transition(self.translator, translation_id, "submit").status_code, 400)
        self.assertEqual(self.client.patch(detail, {"text": "Черновик"}).status_code, 200)
        submission = self.transition(self.translator, translation_id, "submit")
        self.assertEqual(submission.status_code, 200)
        self.assertEqual(self.edit(translation_id, "Запрещено до ответа").status_code, 409)
        feedback = self.transition(
            self.author, translation_id, "request_changes",
            note="Уточните образ", expected_updated_at=submission.data["updated_at"],
        )
        self.assertEqual(feedback.status_code, 200)
        self.assertEqual(feedback.data["review_note"], "Уточните образ")
        self.assertEqual(self.edit(translation_id, "Финальный текст").status_code, 200)
        resubmission = self.transition(self.translator, translation_id, "submit")
        self.assertEqual(resubmission.status_code, 200)
        approval = self.transition(
            self.author, translation_id, "approve", expected_updated_at=resubmission.data["updated_at"]
        )
        self.assertEqual(approval.status_code, 200)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(published).data["text"], "Финальный текст")
        self.assertEqual(self.client.get(detail).status_code, 403)

    def test_review_decisions_require_the_current_reviewed_submission(self):
        translation_id = self.start_translation()
        detail = reverse("translation-detail", args=[translation_id])
        published = reverse("translation-published", args=[translation_id])
        self.assertEqual(self.transition(self.author, translation_id, "authorize").status_code, 200)
        self.assertEqual(self.edit(translation_id, "Проверенный черновик.").status_code, 200)
        submission = self.transition(self.translator, translation_id, "submit")
        self.assertEqual(submission.status_code, 200)

        self.client.force_authenticate(self.author)
        reviewed = self.client.get(detail).data
        feedback = self.transition(
            self.author, translation_id, "request_changes",
            note="Уточните образ", expected_updated_at=reviewed["updated_at"],
        )
        self.assertEqual(feedback.status_code, 200)
        self.assertEqual(self.edit(translation_id, "Другой текст.").status_code, 200)
        resubmission = self.transition(self.translator, translation_id, "submit")
        self.assertEqual(resubmission.status_code, 200)

        for decision in ("approve", "request_changes"):
            with self.subTest(decision=decision):
                missing = self.transition(self.author, translation_id, decision)
                self.assertEqual(missing.status_code, 400)
                self.assertIn("expected_updated_at", missing.data)
                stale = self.transition(
                    self.author, translation_id, decision,
                    expected_updated_at=reviewed["updated_at"],
                )
                self.assertEqual(stale.status_code, 409)
        latest = self.client.get(detail).data
        self.assertEqual(latest["status"], Translation.Status.SUBMITTED)
        self.assertEqual(self.client.get(published).status_code, 404)
        self.assertFalse(TranslationVersion.objects.filter(translation_id=translation_id).exists())
        approval = self.transition(
            self.author, translation_id, "approve", expected_updated_at=latest["updated_at"]
        )
        self.assertEqual(approval.status_code, 200)
        self.assertEqual(self.client.get(published).data["text"], "Другой текст.")

    def test_reading_pins_source_and_publishes_snapshots(self):
        original = self.work.current_version
        translation_id = self.publish_translation()
        published = reverse("translation-published", args=[translation_id])
        self.client.force_authenticate(None)
        first = self.client.get(published).data
        self.assertEqual(first["source_version"], original.pk)
        self.assertTrue(first["is_current_source"])
        self.assertEqual(first["source_text"], "Өрүк гүлдөдү.")
        self.assertEqual(first["translator"]["username"], self.translator.username)
        self.assertNotIn("email", first["translator"])
        self.assertTrue(len(first["content_hash"]) == 64)

        add_source_version(self.work, number=2, text="Жаңы саптар.")
        self.assertEqual(self.transition(self.translator, translation_id, "revise").status_code, 200)
        self.assertEqual(self.edit(translation_id, "Здесь новый вариант.").status_code, 200)
        self.assertEqual(self.client.get(published).data["text"], "Абрикос расцвёл.")
        submission = self.transition(self.translator, translation_id, "submit")
        self.assertEqual(submission.status_code, 200)
        approval = self.transition(
            self.author, translation_id, "approve", expected_updated_at=submission.data["updated_at"]
        )
        self.assertEqual(approval.status_code, 200)
        self.client.force_authenticate(None)
        second = self.client.get(published).data
        self.assertEqual(second["number"], 2)
        self.assertFalse(second["is_current_source"])
        self.assertEqual(second["source_text"], "Өрүк гүлдөдү.")
        self.assertEqual(second["text"], "Здесь новый вариант.")
        self.assertNotEqual(first["content_hash"], second["content_hash"])
        public_list = self.client.get(reverse("translation-public"), {"work": self.work.pk})
        self.assertEqual(public_list.data["count"], 1)
        self.assertNotIn("source_text", public_list.data["results"][0])
        self.assertNotIn("text", public_list.data["results"][0])

    def test_hidden_archived_blocked_or_revoked_works_withdraw_translation(self):
        translation_id = self.publish_translation()
        published = reverse("translation-published", args=[translation_id])
        self.client.force_authenticate(None)
        self.author.is_active = False
        self.author.save(update_fields=["is_active"])
        self.assertEqual(self.client.get(published).status_code, 404)
        self.assertEqual(self.client.get(reverse("translation-request-list")).data["count"], 0)
        self.author.is_active = True
        self.author.save(update_fields=["is_active"])
        self.translator.is_active = False
        self.translator.save(update_fields=["is_active"])
        self.assertEqual(self.client.get(published).status_code, 404)
        self.translator.is_active = True
        self.translator.save(update_fields=["is_active"])

        for work_status in (Work.Status.HIDDEN, Work.Status.ARCHIVED):
            self.work.status = work_status
            self.work.save(update_fields=["status"])
            self.assertEqual(self.client.get(published).status_code, 404)
        self.client.force_authenticate(self.translator)
        private = self.client.get(reverse("translation-detail", args=[translation_id]))
        self.assertEqual(private.data["source_text"], "")
        self.assertEqual(self.transition(self.author, translation_id, "revoke").status_code, 200)
        self.work.status = Work.Status.PUBLISHED
        self.work.save(update_fields=["status"])
        self.assertEqual(self.client.get(published).status_code, 404)
        self.assertEqual(TranslationVersion.objects.count(), 1)

    def test_constraints_and_immutability_are_enforced_in_postgresql(self):
        translation_id = self.publish_translation()
        app = Translation.objects.get(pk=translation_id)
        with self.assertRaises(IntegrityError), transaction.atomic():
            TranslationRequest.objects.create(work=self.work, target_language=self.target)
        with self.assertRaises(IntegrityError), transaction.atomic():
            TranslationRequest.objects.create(work=self.work, target_language=self.work.language)
        other_work = Work.objects.create(
            author=self.author, language=self.work.language, genre=self.work.genre,
            kind=self.work.kind,
        )
        other_source = add_source_version(other_work)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Translation.objects.create(
                request=app.request, source_version=other_source, translator=self.other
            )
        with self.assertRaises(IntegrityError), transaction.atomic():
            Translation.objects.create(
                request=app.request, source_version=app.source_version,
                translator=self.other, published_version=app.published_version,
            )
        with self.assertRaises(IntegrityError), transaction.atomic():
            TranslationVote.objects.create(request=app.request, user=self.reader)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Translation.objects.create(
                request=app.request,
                source_version=app.source_version,
                translator=self.translator,
                status=Translation.Status.AUTHORIZED,
            )
        with self.assertRaises(DatabaseError), transaction.atomic():
            TranslationVersion.objects.filter(pk=app.published_version_id).update(text="Другая версия")
        self.assertEqual(app.published_version.text, "Абрикос расцвёл.")


class TranslationConcurrencyTests(TransactionTestCase):
    def setUp(self):
        self.author, self.translator, self.reader, self.other, self.work, self.target = create_fixtures()

    def run_concurrently(self, operation, values):
        barrier = Barrier(len(values))

        def synchronized(value):
            try:
                barrier.wait(timeout=5)
                return operation(value)
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=len(values)) as executor:
            return list(executor.map(synchronized, values))

    def test_simultaneous_requests_are_merged_and_votes_are_unique(self):
        def request_for(reader):
            _, created = request_translation(
                work_id=self.work.pk, target_language=self.target, user=reader
            )
            return created

        created = self.run_concurrently(request_for, [self.reader, self.reader, self.other])
        self.assertEqual(created.count(True), 1)
        self.assertEqual(TranslationRequest.objects.count(), 1)
        self.assertEqual(TranslationVote.objects.count(), 2)

    def test_concurrent_authorizations_allow_independent_translators(self):
        request, _ = request_translation(
            work_id=self.work.pk, target_language=self.target, user=self.reader
        )
        applications = [
            apply_for_translation(translation_request=request, translator=user)[0]
            for user in (self.translator, self.other)
        ]

        def authorize(application):
            return transition_translation(
                translation=application, user=self.author, action="authorize"
            ).status

        self.assertEqual(
            self.run_concurrently(authorize, applications), [Translation.Status.AUTHORIZED] * 2
        )

    def test_competing_approvals_create_one_snapshot(self):
        request, _ = request_translation(
            work_id=self.work.pk, target_language=self.target, user=self.reader
        )
        application, _ = apply_for_translation(translation_request=request, translator=self.translator)
        transition_translation(translation=application, user=self.author, action="authorize")
        edit_translation(
            translation=application, user=self.translator, title="Тепло", text="Цветущий абрикос."
        )
        submission = transition_translation(
            translation=application, user=self.translator, action="submit"
        )

        def approve(pending):
            try:
                transition_translation(
                    translation=pending, user=self.author,
                    action="approve", expected_updated_at=submission.updated_at,
                )
            except TranslationConflict:
                return False
            return True

        approvals = self.run_concurrently(approve, [application, application])
        self.assertEqual(sorted(approvals), [False, True])
        self.assertEqual(TranslationVersion.objects.filter(translation=application).count(), 1)
