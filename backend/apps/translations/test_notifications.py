from django.contrib.auth.models import Group
from rest_framework.test import APITestCase

from apps.publications.models import Work

from .models import TranslationReviewPolicy
from .reviewers import EDITORS
from .services import (
    apply_for_translation,
    edit_translation,
    request_translation,
    set_vote,
    transition_translation,
)
from .tests import create_fixtures


class NotificationTests(APITestCase):
    inbox = "/api/v1/translation-notifications/"

    @classmethod
    def setUpTestData(cls):
        cls.author, cls.translator, cls.reader, cls.other, cls.work, target = create_fixtures()
        cls.request, _ = request_translation(
            work_id=cls.work.pk, target_language=target, user=cls.reader
        )
        cls.translation, _ = apply_for_translation(
            translation_request=cls.request, translator=cls.translator
        )

    def messages(self, user):
        self.client.force_authenticate(user)
        response = self.client.get(self.inbox)
        self.assertEqual(response.status_code, 200, response.data)
        return response.json()["results"]

    def test_recipient_only_read_and_unread_order(self):
        self.assertEqual(self.client.get(self.inbox).status_code, 403)
        apply_for_translation(translation_request=self.request, translator=self.translator)
        messages = self.messages(self.author)
        self.assertEqual([item["event"] for item in messages], ["apply", "request"])
        self.assertEqual(messages[0]["translation"], str(self.translation.pk))
        self.assertEqual(messages[0]["work"], str(self.work.pk))
        self.assertEqual(messages[0]["request"], str(self.request.pk))
        self.assertFalse(messages[0]["read"])
        self.assertIsNone(messages[1]["translation"])

        read = f"{self.inbox}{messages[0]['id']}/read/"
        self.assertEqual(self.messages(self.other), [])
        self.assertEqual(self.client.post(read).status_code, 404)
        self.client.force_authenticate(self.author)
        for _ in range(2):
            self.assertTrue(self.client.post(read).json()["read"])
        self.assertEqual([item["read"] for item in self.messages(self.author)], [False, True])

        self.translator.is_active = False
        self.translator.save(update_fields=["is_active"])
        self.assertEqual([item["event"] for item in self.messages(self.author)], ["request"])
        self.work.status = Work.Status.HIDDEN
        self.work.save(update_fields=["status"])
        self.assertEqual(self.messages(self.author), [])
        self.assertEqual(self.client.post(read).status_code, 404)

    def test_reviewer_loses_access_after_reassignment_or_role_removal(self):
        editors, _ = Group.objects.get_or_create(name=EDITORS)
        self.other.groups.add(editors)
        TranslationReviewPolicy.objects.create(
            work=self.work, editor=self.other, basis="Written permission"
        )
        self.assertEqual(self.messages(self.author), [])
        transition_translation(translation=self.translation, user=self.translator, action="cancel")
        messages = self.messages(self.other)
        self.assertEqual([item["event"] for item in messages], ["cancel"])
        self.assertEqual(messages[0]["translation"], str(self.translation.pk))
        self.other.groups.remove(editors)
        self.assertEqual(self.messages(self.other), [])
        self.assertEqual(self.client.post(f"{self.inbox}{messages[0]['id']}/read/").status_code, 404)

    def test_publication_notifies_voters_without_private_links(self):
        for user in (self.author, self.translator):
            set_vote(translation_request=self.request, user=user, supported=True)
        transition_translation(translation=self.translation, user=self.author, action="authorize")
        edit_translation(translation=self.translation, user=self.translator, title="Весна", text="Текст")
        submission = transition_translation(
            translation=self.translation, user=self.translator, action="submit"
        )
        self.assertEqual(self.messages(self.reader), [])
        transition_translation(
            translation=self.translation, user=self.author, action="approve",
            expected_updated_at=submission.updated_at,
        )
        self.assertEqual(
            [item["event"] for item in self.messages(self.author)], ["submit", "apply", "request"]
        )
        translator = self.messages(self.translator)
        self.assertEqual([item["event"] for item in translator], ["approve", "authorize"])
        self.assertEqual(translator[0]["translation"], str(self.translation.pk))
        reader = self.messages(self.reader)
        self.assertEqual([item["event"] for item in reader], ["approve"])
        self.assertIsNone(reader[0]["translation"])
        self.assertEqual(reader[0]["work_title"], self.work.current_version.title)
        self.assertEqual(self.messages(self.other), [])
        transition_translation(translation=self.translation, user=self.author, action="revoke")
        self.assertEqual(self.messages(self.reader), [])
