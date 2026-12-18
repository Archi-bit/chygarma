import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.publications.models import Genre, Work
from apps.publications.services import create_work, publish_work
from apps.translations.models import TranslationReviewPolicy

COLLECTION = Path(__file__).resolve().parents[2] / "data" / "classics.json"
GENRES = {
    "lyric": (Work.Kind.POETRY, "Лирика"),
    "narrative-poem": (Work.Kind.POETRY, "Поэма"),
    "fable": (Work.Kind.POETRY, "Тамсил · Басня"),
    "aitysh": (Work.Kind.POETRY, "Айтыш"),
    "verse-tale": (Work.Kind.POETRY, "Ыр жомок · Сказка в стихах"),
    "folk-tale": (Work.Kind.FOLKLORE, "Эл жомогу · Народная сказка"),
    "short-story": (Work.Kind.PROSE, "Аңгеме · Рассказ"),
    "prose-poem": (Work.Kind.PROSE, "Кара сөз түрүндөгү ыр · Стихотворение в прозе"),
    "reflection": (Work.Kind.ESSAY, "Ой жүгүртүү · Размышления"),
}


class Command(BaseCommand):
    help = "Load the local public-domain collection without modifying existing works."

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG or settings.SETTINGS_MODULE != "config.settings.development":
            raise CommandError("This collection is for local development only.")

        collection = json.loads(COLLECTION.read_text(encoding="utf-8"))
        authors = {}
        for slug, profile in collection["authors"].items():
            username = f"classic-{slug}"
            email = f"{username}@chygarma.example"
            author, _ = get_user_model().objects.get_or_create(
                username=username,
                defaults={
                    "email": email,
                    "display_name": profile["name"],
                    "bio": f"Архив · {profile['details']}",
                    "password": make_password(None),
                },
            )
            if author.email != email or author.has_usable_password():
                raise CommandError(f"Username {username} is already in use.")
            authors[slug] = author

        for slug, (_, name) in GENRES.items():
            Genre.objects.get_or_create(slug=slug, defaults={"name": name})

        added = 0
        for entry in collection["works"]:
            work_id = uuid5(NAMESPACE_URL, entry["source"])
            author = authors[entry["author"]]
            existing = Work.objects.select_for_update().filter(pk=work_id).first()
            if existing:
                if existing.author_id == author.pk and existing.current_version and (
                    existing.current_version.description == entry["source"]
                ):
                    TranslationReviewPolicy.objects.get_or_create(
                        work=existing, defaults={"basis": entry["source"]}
                    )
                continue
            work = create_work(
                author, id=work_id, title=entry["title"], text="\n".join(entry["lines"]),
                description=entry["source"], language_id=collection["authors"][entry["author"]]["language"],
                genre_id=entry["genre"], kind=GENRES[entry["genre"]][0],
            )
            publish_work(work.pk, author, work.last_draft_revision)
            TranslationReviewPolicy.objects.create(work=work, basis=entry["source"])
            added += 1
        self.stdout.write(self.style.SUCCESS(f"Classics added: {added} of {len(collection['works'])}."))
