from django.db import migrations

from records.fields import rows


def add(apps, schema_editor):
    """The first set of fields. Later changes are made in the console, not here."""
    FieldDefinition = apps.get_model("records", "FieldDefinition")
    FieldDefinition.objects.bulk_create(
        FieldDefinition(order=order, **row) for order, row in enumerate(rows(), start=1)
    )
    RetentionPolicy = apps.get_model("records", "RetentionPolicy")
    RetentionPolicy.objects.bulk_create(RetentionPolicy(data=data) for data in ("photos", "drafts"))


class Migration(migrations.Migration):
    dependencies = [("records", "0001_initial")]
    operations = [migrations.RunPython(add, migrations.RunPython.noop)]
