from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("publications", "0001_initial")]
    operations = [migrations.RunSQL(
        """
        CREATE FUNCTION chygarma_immutable_work_version() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Published work versions are immutable'
                USING ERRCODE = '23514';
        END;
        $$;
        CREATE TRIGGER immutable_work_version
        BEFORE UPDATE OR DELETE ON publications_workversion
        FOR EACH ROW EXECUTE FUNCTION chygarma_immutable_work_version();

        CREATE FUNCTION chygarma_work_current_version() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF NEW.current_version_id IS NOT NULL AND NOT EXISTS (
                SELECT 1 FROM publications_workversion
                WHERE id = NEW.current_version_id AND work_id = NEW.id
            ) THEN
                RAISE EXCEPTION 'Current version must belong to its work'
                    USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END;
        $$;
        CREATE TRIGGER work_current_version_integrity
        BEFORE INSERT OR UPDATE OF current_version_id ON publications_work
        FOR EACH ROW EXECUTE FUNCTION chygarma_work_current_version();
        """,
        """
        DROP TRIGGER work_current_version_integrity ON publications_work;
        DROP FUNCTION chygarma_work_current_version();
        DROP TRIGGER immutable_work_version ON publications_workversion;
        DROP FUNCTION chygarma_immutable_work_version();
        """,
    )]
