from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from apps.publications.models import Work, WorkVersion
from apps.publications.services import archive_work


@override_settings(DEBUG=True, SETTINGS_MODULE="config.settings.development")
class ClassicsTests(TestCase):
    def test_import_and_repeat_preserve_versions_and_archives(self):
        call_command("seed_classics", stdout=StringIO())
        works = Work.objects.select_related("current_version", "author")
        self.assertEqual(works.count(), 58)
        self.assertEqual(works.filter(language_id="ky").count(), 14)
        self.assertEqual(works.filter(language_id="ru").count(), 44)
        self.assertEqual(works.filter(kind=Work.Kind.FOLKLORE).count(), 7)
        versions = {}
        for work in works:
            version = work.current_version
            self.assertEqual(work.status, Work.Status.PUBLISHED)
            self.assertFalse(work.author.has_usable_password())
            self.assertRegex(version.description, r"^https://(ru\.)?wikisource\.org/wiki/\S+$")
            self.assertTrue(version.text.strip())
            self.assertNotIn("Примечания редактора", version.text)
            versions[work.pk] = version.pk

        poem = works.get(current_version__title="Аккан суу")
        self.assertEqual(poem.author.display_name, "Токтогул Сатылганов")
        self.assertIn("\n", poem.current_version.text)
        story = works.get(current_version__title="Каштанка")
        self.assertIn("Глава седьмая", story.current_version.text)
        archive_work(poem.pk, poem.author)

        call_command("seed_classics", stdout=StringIO())
        self.assertEqual(dict(works.values_list("id", "current_version_id")), versions)
        self.assertEqual(WorkVersion.objects.count(), len(versions))
        self.assertEqual(self.client.get(f"/api/v1/works/{poem.pk}/").status_code, 404)

    def test_existing_account_cannot_become_a_classic_author(self):
        account = get_user_model().objects.create_user(
            username="classic-pushkin", email="reader@example.test", password="Existing-account-34",
        )
        with self.assertRaises(CommandError):
            call_command("seed_classics", stdout=StringIO())
        self.assertFalse(Work.objects.exists())
        self.assertEqual(get_user_model().objects.count(), 1)
        account.refresh_from_db()
        self.assertEqual(account.email, "reader@example.test")
        self.assertTrue(account.has_usable_password())

    @override_settings(DEBUG=False)
    def test_import_requires_development(self):
        with self.assertRaises(CommandError):
            call_command("seed_classics", stdout=StringIO())
