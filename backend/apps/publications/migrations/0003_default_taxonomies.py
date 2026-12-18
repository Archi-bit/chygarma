from django.db import migrations


def install_taxonomies(apps, schema_editor):
    language = apps.get_model("publications", "Language")
    genre = apps.get_model("publications", "Genre")
    for code, name in (("ky", "Кыргызча"), ("ru", "Русский"), ("en", "English")):
        language.objects.get_or_create(code=code, defaults={"name": name})
    for slug, name in (
        ("lyric", "Лирика"), ("short-story", "Аңгеме · Рассказ"),
        ("legend", "Уламыш · Легенда"), ("travel", "Саякат · Путешествия"),
        ("reflection", "Ой жүгүртүү · Размышления"),
    ):
        genre.objects.get_or_create(slug=slug, defaults={"name": name})


class Migration(migrations.Migration):
    dependencies = [("publications", "0002_version_integrity")]
    operations = [migrations.RunPython(install_taxonomies, migrations.RunPython.noop)]
