from django.db import migrations

from reading.profiles import PROFILES


def add(apps, schema_editor):
    """The first set of profiles. Later changes are made in the console, as new versions."""
    ExtractionProfile = apps.get_model("reading", "ExtractionProfile")
    ExtractionProfile.objects.bulk_create(
        ExtractionProfile(name=name, category=category, layout=layout) for name, category, layout in PROFILES
    )


class Migration(migrations.Migration):
    dependencies = [("reading", "0002_initial")]
    operations = [migrations.RunPython(add, migrations.RunPython.noop)]
