from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("accounts", "0001_initial")]
    operations = [migrations.RunSQL(
        """
        CREATE TABLE chygarma_cache (
            cache_key varchar(255) PRIMARY KEY,
            value text NOT NULL,
            expires timestamp with time zone NOT NULL
        );
        CREATE INDEX chygarma_cache_expires ON chygarma_cache (expires);
        """,
        "DROP TABLE chygarma_cache;",
    )]
