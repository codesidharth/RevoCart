from django.db import migrations


def create_store_location_index(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return

    schema_editor.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    schema_editor.execute(
        """
        CREATE INDEX repairs_verified_store_location_idx
        ON repairs_store USING GIST (
            (ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography)
        )
        WHERE is_verified
        """
    )


def drop_store_location_index(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(
            "DROP INDEX IF EXISTS repairs_verified_store_location_idx"
        )


class Migration(migrations.Migration):
    dependencies = [
        ("repairs", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(
            create_store_location_index,
            reverse_code=drop_store_location_index,
        ),
    ]
