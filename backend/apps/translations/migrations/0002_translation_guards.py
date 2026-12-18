from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("translations", "0001_initial")]

    operations = [
        migrations.RunSQL(
            sql="""
            CREATE FUNCTION translations_check_request_language() RETURNS trigger
                LANGUAGE plpgsql AS $$
            BEGIN
                IF TG_OP = 'UPDATE' AND (
                    NEW.work_id IS DISTINCT FROM OLD.work_id OR
                    NEW.target_language_id IS DISTINCT FROM OLD.target_language_id
                ) THEN
                    RAISE EXCEPTION 'A translation request cannot change its work or language'
                        USING ERRCODE = '23514';
                END IF;
                IF NOT EXISTS (
                    SELECT 1 FROM publications_work
                    WHERE id = NEW.work_id AND language_id <> NEW.target_language_id
                ) THEN
                    RAISE EXCEPTION 'The target language must differ from the source'
                        USING ERRCODE = '23514', CONSTRAINT = 'translation_request_distinct_language';
                END IF;
                RETURN NEW;
            END;
            $$;

            CREATE TRIGGER translations_check_request_language
            BEFORE INSERT OR UPDATE OF work_id, target_language_id
            ON translations_translationrequest
            FOR EACH ROW EXECUTE FUNCTION translations_check_request_language();

            CREATE FUNCTION translations_check_version_ownership() RETURNS trigger
                LANGUAGE plpgsql AS $$
            BEGIN
                IF TG_OP = 'UPDATE' AND (
                    NEW.request_id IS DISTINCT FROM OLD.request_id OR
                    NEW.source_version_id IS DISTINCT FROM OLD.source_version_id OR
                    NEW.translator_id IS DISTINCT FROM OLD.translator_id
                ) THEN
                    RAISE EXCEPTION 'A translation cannot change its source or translator'
                        USING ERRCODE = '23514';
                END IF;
                IF NOT EXISTS (
                    SELECT 1 FROM publications_workversion source
                    JOIN translations_translationrequest demand ON demand.work_id = source.work_id
                    WHERE source.id = NEW.source_version_id AND demand.id = NEW.request_id
                ) THEN
                    RAISE EXCEPTION 'The source version must belong to the requested work'
                        USING ERRCODE = '23514', CONSTRAINT = 'translation_source_matches_work';
                END IF;
                IF NEW.published_version_id IS NOT NULL AND NOT EXISTS (
                    SELECT 1 FROM translations_translationversion
                    WHERE id = NEW.published_version_id AND translation_id = NEW.id
                ) THEN
                    RAISE EXCEPTION 'The approved version must belong to this translation'
                        USING ERRCODE = '23514', CONSTRAINT = 'approved_version_matches_translation';
                END IF;
                RETURN NEW;
            END;
            $$;

            CREATE TRIGGER translations_check_version_ownership
            BEFORE INSERT OR UPDATE OF request_id, source_version_id, translator_id, published_version_id
            ON translations_translation
            FOR EACH ROW EXECUTE FUNCTION translations_check_version_ownership();

            CREATE FUNCTION translations_prevent_version_change() RETURNS trigger
                LANGUAGE plpgsql AS $$
            BEGIN
                RAISE EXCEPTION 'Approved translation versions are immutable'
                    USING ERRCODE = '23514';
            END;
            $$;

            CREATE TRIGGER translations_prevent_version_change
            BEFORE UPDATE OR DELETE ON translations_translationversion
            FOR EACH ROW EXECUTE FUNCTION translations_prevent_version_change();
            """,
            reverse_sql="""
            DROP TRIGGER translations_prevent_version_change ON translations_translationversion;
            DROP FUNCTION translations_prevent_version_change();
            DROP TRIGGER translations_check_version_ownership ON translations_translation;
            DROP FUNCTION translations_check_version_ownership();
            DROP TRIGGER translations_check_request_language ON translations_translationrequest;
            DROP FUNCTION translations_check_request_language();
            """,
        ),
    ]
