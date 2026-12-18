from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from tempfile import TemporaryDirectory
from threading import Barrier

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, close_old_connections, connections, transaction
from django.test import TestCase, TransactionTestCase, override_settings
from PIL import Image
from rest_framework.test import APIClient

from apps.publications.models import Genre, Language, Work, WorkVersion
from apps.publications.services import WorkConflict, create_work, publish_work
from common.hashing import content_hash

API = "/api/v1"
PASSWORD = "Fresh-Winter-Library-2026"


class SessionWorkflowTests(TestCase):
    def setUp(self):
        cache.clear()
        self.author, self.reader, self.translator = (APIClient(enforce_csrf_checks=True) for _ in range(3))

    def write(self, client, method, path, payload=None, status=200, fmt="json"):
        csrf = client.get(f"{API}/auth/csrf/").data["csrf_token"]
        result = getattr(client, method)(
            f"{API}{path}", payload, format=fmt, HTTP_X_CSRFTOKEN=csrf
        )
        self.assertEqual(result.status_code, status, getattr(result, "data", None))
        return result.data

    def register(self, client, username, name):
        return self.write(client, "post", "/auth/register/", {
            "username": username, "email": f"{username}@example.test",
            "display_name": name, "password": PASSWORD,
        }, status=201)

    def create_draft(self):
        self.register(self.author, "author1", "Өрүк Жазуучу")
        return self.write(self.author, "post", "/works/mine/", {
            "language": "ky", "genre": "lyric", "kind": "poetry",
            "title": "Коңур дүйнө", "description": "Өрөөн",
            "text": "  Жаңы күн\nКоңур үн  ",
        }, status=201)["id"]

    def test_authentication_csrf_logout_and_private_fields(self):
        credentials = {"username": "Author1", "password": PASSWORD}
        self.assertEqual(self.author.post(f"{API}/auth/register/", {}).status_code, 403)
        self.assertEqual(self.author.post(f"{API}/auth/login/", credentials).status_code, 403)
        account = self.register(self.author, "author1", "Ай")
        self.assertEqual(account["email"], "author1@example.test")
        self.assertEqual(self.author.get(f"{API}/auth/me/").data["username"], "author1")
        profile = self.reader.get(f"{API}/users/author1/").data
        self.assertNotIn("email", profile)
        self.assertNotIn("password", profile)
        self.assertEqual(self.author.post(f"{API}/auth/logout/").status_code, 403)
        self.write(self.author, "post", "/auth/logout/", status=204)
        self.assertEqual(self.author.get(f"{API}/auth/me/").status_code, 403)
        self.write(self.author, "post", "/auth/login/", credentials)
        user = get_user_model().objects.get(username="author1")
        self.assertNotEqual(user.password, PASSWORD)
        self.assertTrue(user.check_password(PASSWORD))

    def test_registration_validation_and_login_rate_limit(self):
        self.register(self.author, "author1", "Ай")
        self.write(self.reader, "post", "/auth/register/", {
            "username": "author1", "email": "new@example.test",
            "display_name": "Аруу", "password": PASSWORD,
        }, status=400)
        self.write(self.reader, "post", "/auth/register/", {
            "username": "reader1", "email": "AUTHOR1@example.test",
            "display_name": "Аруу", "password": "password",
        }, status=400)
        self.write(self.reader, "post", "/auth/register/", {
            "username": "..", "email": "reserved@example.test",
            "display_name": "Ай", "password": PASSWORD,
        }, status=400)
        for _ in range(12):
            self.write(self.reader, "post", "/auth/login/", {
                "username": "author1", "password": "bad",
            }, status=403)
        self.write(self.reader, "post", "/auth/login/", {
            "username": "author1", "password": PASSWORD,
        }, status=429)

    def test_avatar_is_a_processed_image_and_follows_profile_visibility(self):
        self.register(self.author, "author1", "Ай")
        with TemporaryDirectory() as directory, override_settings(MEDIA_ROOT=directory):
            blob = BytesIO()
            Image.new("RGB", (800, 600)).save(blob, format="PNG")
            upload = SimpleUploadedFile("portrait.png", blob.getvalue(), content_type="image/png")
            account = self.write(self.author, "patch", "/auth/me/", {"avatar": upload}, fmt="multipart")
            response = self.reader.get(account["avatar"])
            self.assertEqual(response["Content-Type"], "image/jpeg")
            with Image.open(BytesIO(b"".join(response.streaming_content))) as image:
                self.assertEqual(image.size, (512, 384))
            get_user_model().objects.filter(username="author1").update(is_active=False)
            self.assertEqual(self.reader.get(account["avatar"]).status_code, 404)

    def test_unicode_updates_versions_metadata_and_owner_permissions(self):
        work_id = self.create_draft()
        self.assertEqual(self.reader.get(f"{API}/works/{work_id}/").status_code, 404)
        self.register(self.reader, "reader1", "Окурман")
        self.assertEqual(self.reader.get(f"{API}/works/{work_id}/draft/").status_code, 404)
        self.write(self.reader, "post", f"/works/{work_id}/publish/", {"revision": 1}, status=404)
        draft = self.write(self.author, "patch", f"/works/{work_id}/draft/", {
            "revision": 1, "genre": "reflection", "description": "Жаңы сүрөттөмө",
        })
        self.assertEqual(draft["revision"], 2)
        self.write(self.author, "post", f"/works/{work_id}/publish/", {"revision": 1}, status=409)
        published = self.write(self.author, "post", f"/works/{work_id}/publish/", {"revision": 2})
        first_version = published["current_version"]
        self.assertEqual(published["genre"], "reflection")
        self.assertEqual(first_version["text"], "  Жаңы күн\nКоңур үн  ")
        self.assertEqual(first_version["content_hash"], content_hash({
            key: first_version[key] for key in ("title", "description", "text")
        }))
        results = self.reader.get(f"{API}/works/", {
            "search": "КОҢУР", "language": "ky", "genre": "reflection",
            "kind": "poetry", "ordering": "-likes_count", "page_size": 1,
        }).data
        self.assertEqual(results["count"], 1)
        self.assertNotIn("text", results["results"][0]["current_version"])
        author_result = self.reader.get(f"{API}/users/", {"search": "ӨРҮК"}).data
        self.assertEqual(author_result["results"][0]["username"], "author1")
        draft = self.write(self.author, "post", f"/works/{work_id}/new-draft/")
        self.write(self.author, "patch", f"/works/{work_id}/draft/", {
            "revision": draft["revision"], "language": "ru",
        }, status=409)
        edited = self.write(self.author, "patch", f"/works/{work_id}/draft/", {
            "revision": draft["revision"], "text": "Экинчи редакция",
        })
        self.assertEqual(self.reader.get(f"{API}/works/{work_id}/").data["current_version"], first_version)
        second = self.write(self.author, "post", f"/works/{work_id}/publish/", {"revision": edited["revision"]})
        self.assertEqual(second["current_version"]["number"], 2)
        self.assertEqual(second["first_published_at"], published["first_published_at"])
        with self.assertRaises(IntegrityError), transaction.atomic():
            WorkVersion.objects.filter(pk=first_version["id"]).update(text="Replacement")

    def test_author_reader_translator_and_moderator_workflow(self):
        work_id = self.create_draft()
        self.write(self.author, "post", f"/works/{work_id}/publish/", {"revision": 1})
        self.register(self.reader, "reader1", "Окурман")
        self.register(self.translator, "translator1", "Котормочу")
        self.assertEqual(self.reader.get(f"{API}/works/", {"search": "дүйнө"}).data["count"], 1)
        self.write(self.reader, "post", "/reviews/", {"work": work_id, "body": "Жакшы!"}, status=201)
        request = self.write(self.reader, "post", "/translation-requests/", {
            "work": work_id, "target_language": "ru",
        }, status=201)
        application = self.write(self.translator, "post", f"/translation-requests/{request['id']}/apply/", {}, status=201)
        path = f"/translations/{application['id']}"
        self.assertEqual(self.reader.get(f"{API}{path}/").status_code, 404)
        self.write(self.translator, "patch", f"{path}/", {"title": "Перевод", "text": "Текст"}, status=409)
        self.write(self.author, "post", f"{path}/transition/", {"action": "authorize"})
        self.write(self.translator, "patch", f"{path}/", {"title": "Перевод", "text": "Текст"})
        submission = self.write(self.translator, "post", f"{path}/transition/", {"action": "submit"})
        self.write(self.author, "post", f"{path}/transition/", {
            "action": "approve", "expected_updated_at": submission["updated_at"],
        })
        published = self.reader.get(f"{API}{path}/published/")
        self.assertEqual(published.status_code, 200)
        self.assertEqual(published.data["source_number"], 1)
        self.assertEqual(published.data["text"], "Текст")
        self.assertIn("Жаңы күн", published.data["source_text"])
        report = self.write(self.reader, "post", "/reports/", {
            "kind": "copyright", "work": work_id, "reason": "Проверьте сведения о публикации.",
        }, status=201)
        self.assertEqual(report["status"], "pending")
        staff = get_user_model().objects.create_superuser(
            username="moderator", email="mod@example.test", display_name="Moderator", password=PASSWORD,
        )
        admin_client = APIClient(enforce_csrf_checks=True)
        self.assertEqual(admin_client.get("/admin/login/").status_code, 200)
        self.assertEqual(admin_client.post("/admin/login/", {
            "username": staff.username, "password": PASSWORD,
        }).status_code, 403)
        login_response = admin_client.post("/admin/login/", {
            "username": staff.username, "password": PASSWORD,
            "csrfmiddlewaretoken": admin_client.cookies["csrftoken"].value,
        })
        self.assertEqual(login_response.status_code, 302)
        admin_response = admin_client.post("/admin/publications/work/", {
            "action": "hide_works", "_selected_action": work_id,
            "csrfmiddlewaretoken": admin_client.cookies["csrftoken"].value,
        })
        self.assertEqual(admin_response.status_code, 302)
        self.assertEqual(self.reader.get(f"{API}/works/{work_id}/").status_code, 404)
        self.assertEqual(self.reader.get(f"{API}{path}/published/").status_code, 404)
        self.assertEqual(self.reader.get(f"{API}/works/", {"author__username": "author1"}).data["count"], 0)
        self.write(self.author, "post", f"/works/{work_id}/new-draft/", status=409)


class ConcurrentPublicationTest(TransactionTestCase):
    def test_two_calls_commit_one_immutable_version(self):
        author = get_user_model().objects.create_user("concurrent", "c@example.test", "unused", display_name="C")
        # TransactionTestCase flushes data migrations after each test.
        lang, _ = Language.objects.get_or_create(code="ky", defaults={"name": "Кыргызча"})
        genre, _ = Genre.objects.get_or_create(slug="lyric", defaults={"name": "Лирика"})
        work = create_work(author, language=lang, genre=genre, kind="poetry", title="Жаз", text="Күн")
        ready = Barrier(2)

        def publish():
            close_old_connections()
            try:
                ready.wait(timeout=10)
                try:
                    publish_work(work.id, author, 1)
                except WorkConflict:
                    return 409
                return 200
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = [pool.submit(publish) for _ in range(2)]
            self.assertEqual(sorted(item.result(timeout=15) for item in outcomes), [200, 409])
        self.assertEqual(WorkVersion.objects.filter(work=work).count(), 1)
        self.assertEqual(Work.objects.get(pk=work.pk).current_version.number, 1)
