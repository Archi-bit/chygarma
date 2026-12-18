from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.core.management import call_command
from django.db import IntegrityError, connections, transaction
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.moderation.models import ModerationAction, Report
from apps.publications.models import Genre, Language, Work, WorkVersion
from apps.reviews.models import Review
from apps.social.models import Bookmark, Like


def create_published_work(author, language, genre, title):
    work = Work.objects.create(
        author=author, language=language, genre=genre, kind=Work.Kind.PROSE
    )
    version = WorkVersion.objects.create(
        work=work, number=1, title=title, text="Text", content_hash="0" * 64
    )
    work.current_version = version
    work.status = Work.Status.PUBLISHED
    work.first_published_at = timezone.now()
    work.save()
    return work


class CommunityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.author = users.create_user(
            username="author", email="author@example.test", display_name="Author"
        )
        cls.reader = users.create_user(
            username="reader", email="reader@example.test", display_name="Reader"
        )
        cls.other = users.create_user(
            username="other", email="other@example.test", display_name="Another reader"
        )
        cls.moderator = users.create_user(
            username="mod", email="mod@example.test", display_name="Moderator", is_staff=True
        )
        cls.unprivileged_staff = users.create_user(
            username="staff", email="staff@example.test", display_name="Staff", is_staff=True
        )
        language = Language.objects.get_or_create(code="ky", defaults={"name": "Кыргызча"})[0]
        genre = Genre.objects.create(slug="tale", name="Tale")
        cls.work = create_published_work(cls.author, language, genre, "Биринчи")
        cls.another_work = create_published_work(cls.author, language, genre, "Экинчи")

    def setUp(self):
        cache.clear()
        self.api = APIClient()
        self.api.force_authenticate(self.reader)

    def post_review(self, body, **extra):
        return self.api.post(
            reverse("review-list"),
            {"work": str(self.work.pk), "body": body, **extra},
            format="json",
        )

    def admin_action(self, url_name, action, *targets):
        return self.client.post(
            reverse(url_name),
            {"action": action, "_selected_action": [str(obj.pk) for obj in targets], "index": "0"},
        )

    def provision_moderator(self):
        call_command("provision_moderators", verbosity=0)
        self.moderator.groups.add(Group.objects.get(name="Moderators"))
        self.client.force_login(self.moderator)

    def test_review_permissions_and_one_level_replies(self):
        review = self.post_review("Биринчи рецензия")
        self.assertEqual(review.status_code, 201, review.data)
        self.assertNotIn("email", review.data["author"])
        review_id = review.data["id"]
        detail = reverse("review-detail", args=[review_id])

        self.api.force_authenticate(self.other)
        reply = self.post_review("Жооп", parent=review_id)
        self.assertEqual(reply.status_code, 201, reply.data)
        self.assertEqual(self.post_review("Too deep", parent=reply.data["id"]).status_code, 400)
        self.assertEqual(self.post_review("Wrong work", parent=review_id,
                                          work=str(self.another_work.pk)).status_code, 400)
        self.assertEqual(self.api.patch(detail, {"body": "Tampered"}, format="json").status_code, 403)
        self.assertEqual(self.api.delete(detail).status_code, 403)

        self.api.force_authenticate(self.reader)
        self.assertEqual(self.api.patch(detail, {"body": "Updated"}, format="json").status_code, 200)
        own_work = reverse("review-list") + f"?work={self.work.pk}"
        public = APIClient().get(own_work)
        self.assertEqual(public.data["count"], 1)
        self.assertEqual(public.data["results"][0]["body"], "Updated")
        self.assertEqual(public.data["results"][0]["replies"][0]["body"], "Жооп")

        self.assertEqual(self.api.delete(detail).status_code, 204)
        self.assertEqual(APIClient().get(detail).status_code, 404)
        self.assertEqual(APIClient().get(own_work).data["count"], 0)
        self.assertEqual(Review.objects.get(pk=review_id).body, "")
        self.assertTrue(Review.objects.filter(pk=reply.data["id"]).exists())

    def test_reviews_reject_anonymous_and_nonpublic_targets(self):
        self.api.force_authenticate(None)
        self.assertEqual(self.post_review("Anonymous").status_code, 403)
        self.api.force_authenticate(self.reader)
        self.assertEqual(self.post_review(" ").status_code, 400)
        self.assertEqual(self.post_review("x" * 5001).status_code, 400)
        self.assertEqual(self.api.get(reverse("review-list"), {"work": "wrong"}).status_code, 400)

        self.work.status = Work.Status.ARCHIVED
        self.work.save(update_fields=["status"])
        self.assertEqual(self.post_review("Archived work").status_code, 404)

    def test_likes_bookmarks_and_public_visibility(self):
        like_url = reverse("work-like", args=[self.work.pk])
        bookmark_url = reverse("work-bookmark", args=[self.work.pk])
        bookmarks_url = reverse("bookmark-list")
        self.assertEqual(APIClient().get(like_url).data, {"liked": False, "likes_count": 0})
        self.assertEqual(APIClient().put(like_url).status_code, 403)
        self.assertEqual(APIClient().get(bookmarks_url).status_code, 403)

        for _ in range(2):
            self.assertEqual(self.api.put(like_url).data, {"liked": True, "likes_count": 1})
            self.assertEqual(self.api.put(bookmark_url).data, {"bookmarked": True})

        self.api.force_authenticate(self.other)
        self.assertEqual(self.api.get(bookmarks_url).data["count"], 0)
        self.assertEqual(self.api.put(like_url).data["likes_count"], 2)
        self.api.force_authenticate(self.reader)
        self.assertEqual(self.api.get(bookmark_url).data, {"bookmarked": True})
        listed = self.api.get(bookmarks_url)
        self.assertEqual(listed.data["results"][0]["id"], str(self.work.pk))
        self.assertEqual(listed.data["results"][0]["likes_count"], 2)
        self.assertEqual(self.api.delete(like_url).data, {"liked": False, "likes_count": 1})

        self.work.status = Work.Status.HIDDEN
        self.work.save(update_fields=["status"])
        self.assertEqual(self.api.get(bookmarks_url).data["count"], 0)
        self.assertEqual(self.api.get(like_url).status_code, 404)
        self.assertEqual(self.api.put(bookmark_url).status_code, 404)
        self.assertEqual(self.api.delete(bookmark_url).data, {"bookmarked": False})

    def test_postgresql_enforces_unique_likes_and_bookmarks(self):
        for model in (Like, Bookmark):
            model.objects.create(work=self.work, user=self.reader)
            with self.assertRaises(IntegrityError), transaction.atomic():
                model.objects.create(work=self.work, user=self.reader)

    def test_report_validates_targets_and_cannot_be_enumerated(self):
        report_url = reverse("report-create")
        copyright_report = {
            "work": str(self.work.pk), "kind": Report.Kind.COPYRIGHT,
            "reason": "Please verify permission.",
        }
        first = self.api.post(report_url, {**copyright_report, "status": "resolved"}, format="json")
        self.assertEqual(first.status_code, 201, first.data)
        self.assertEqual(first.data["status"], Report.Status.PENDING)
        self.assertEqual(self.api.post(report_url, copyright_report, format="json").status_code, 400)
        self.assertEqual(self.api.post(
            report_url, {**copyright_report, "profile": self.author.username}, format="json"
        ).status_code, 400)
        self.assertEqual(self.api.get(report_url).status_code, 405)
        self.assertEqual(APIClient().post(report_url, copyright_report, format="json").status_code, 403)

        with self.assertRaises(IntegrityError), transaction.atomic():
            Report.objects.create(
                work=self.work, kind=Report.Kind.COPYRIGHT, reason="Duplicate",
                reporter=self.reader,
            )
        with self.assertRaises(IntegrityError), transaction.atomic():
            Report.objects.create(
                kind=Report.Kind.PROFILE, reason="Missing profile", reporter=self.reader
            )

    def test_moderator_can_hide_and_resolve_with_audit(self):
        review = Review.objects.create(author=self.reader, work=self.work, body="Private after hide")
        report = Report.objects.create(
            review=review, kind=Report.Kind.REVIEW, reason="Review", reporter=self.other
        )
        self.provision_moderator()
        response = self.admin_action("admin:reviews_review_changelist", "hide_reviews", review)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(APIClient().get(reverse("review-detail", args=[review.pk])).status_code, 404)

        self.assertEqual(
            self.admin_action("admin:moderation_report_changelist", "resolve_reports", report).status_code,
            302,
        )
        report.refresh_from_db()
        self.assertEqual(report.status, Report.Status.RESOLVED)
        self.assertEqual(report.reviewed_by, self.moderator)

        self.client.force_login(self.unprivileged_staff)
        forbidden = self.admin_action(
            "admin:publications_work_changelist", "hide_works", self.work
        )
        self.assertEqual(forbidden.status_code, 403)
        self.provision_moderator()
        self.another_work.status = Work.Status.ARCHIVED
        self.another_work.save(update_fields=["status"])
        self.assertEqual(self.admin_action(
            "admin:publications_work_changelist", "hide_works", self.work, self.another_work
        ).status_code, 302)
        self.work.refresh_from_db()
        self.another_work.refresh_from_db()
        self.assertEqual(self.work.status, Work.Status.HIDDEN)
        self.assertEqual(self.another_work.status, Work.Status.HIDDEN)
        self.assertEqual(set(ModerationAction.objects.values_list("action", flat=True)), {
            ModerationAction.Action.HIDE_REVIEW,
            ModerationAction.Action.RESOLVE_REPORT,
            ModerationAction.Action.HIDE_WORK,
        })

    def test_blocking_author_hides_community_data_and_is_audited(self):
        Like.objects.create(user=self.other, work=self.work)
        Bookmark.objects.create(user=self.reader, work=self.work)
        self.provision_moderator()
        members = "admin:accounts_user_changelist"
        self.assertEqual(self.admin_action(members, "block_users", self.author).status_code, 302)
        self.author.refresh_from_db()
        self.assertFalse(self.author.is_active)
        self.assertEqual(self.api.get(reverse("bookmark-list")).data["count"], 0)
        self.assertEqual(self.api.get(reverse("work-like", args=[self.work.pk])).status_code, 404)

        self.assertEqual(self.admin_action(members, "unblock_users", self.author).status_code, 302)
        self.author.refresh_from_db()
        self.assertTrue(self.author.is_active)
        self.assertEqual(self.api.get(reverse("bookmark-list")).data["count"], 1)
        self.assertEqual(ModerationAction.objects.filter(
            target_id=str(self.author.pk)
        ).count(), 2)


class ConcurrentCommunityTests(TransactionTestCase):
    def test_concurrent_likes_and_reports_preserve_one_row_per_member(self):
        users = get_user_model().objects
        author = users.create_user(username="author", email="author@example.test")
        reader = users.create_user(username="reader", email="reader@example.test")
        language = Language.objects.get_or_create(code="ky", defaults={"name": "Кыргызча"})[0]
        genre = Genre.objects.get_or_create(slug="tale", defaults={"name": "Tale"})[0]
        work = create_published_work(author, language, genre, "Биринчи")
        like_url = reverse("work-like", args=[work.pk])
        report_url = reverse("report-create")
        start = Barrier(2, timeout=10)

        def submit():
            api = APIClient()
            api.force_authenticate(reader)
            try:
                start.wait()
                like = api.put(like_url)
                start.wait()
                report = api.post(report_url, {
                    "work": str(work.pk), "kind": Report.Kind.WORK, "reason": "Review this",
                }, format="json")
                return like.status_code, like.data, report.status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = [pool.submit(submit), pool.submit(submit)]
            submissions = [response.result(timeout=15) for response in responses]
        self.assertEqual([response[:2] for response in submissions], [
            (200, {"liked": True, "likes_count": 1}),
            (200, {"liked": True, "likes_count": 1}),
        ])
        self.assertCountEqual([response[2] for response in submissions], [201, 400])
        self.assertEqual(Like.objects.filter(work=work, user=reader).count(), 1)
        self.assertEqual(Report.objects.filter(work=work, reporter=reader).count(), 1)
