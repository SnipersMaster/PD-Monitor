from django.db import migrations

TABLE = "audit_auditlog"

POSTGRES = f"""
CREATE FUNCTION audit_append_only() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'The audit log cannot be changed'; END $$;
CREATE TRIGGER audit_no_change BEFORE UPDATE OR DELETE ON {TABLE}
    FOR EACH ROW EXECUTE FUNCTION audit_append_only();
CREATE TRIGGER audit_no_truncate BEFORE TRUNCATE ON {TABLE}
    FOR EACH STATEMENT EXECUTE FUNCTION audit_append_only();
"""
SQLITE = [
    f"CREATE TRIGGER audit_no_{what.lower()} BEFORE {what} ON {TABLE} "
    "BEGIN SELECT RAISE(ABORT, 'The audit log cannot be changed'); END"
    for what in ("UPDATE", "DELETE")
]


def add(apps, schema_editor):
    vendor = schema_editor.connection.vendor
    for statement in [POSTGRES] if vendor == "postgresql" else SQLITE:
        schema_editor.execute(statement)


def remove(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute("DROP FUNCTION audit_append_only() CASCADE")
    else:
        for what in ("update", "delete"):
            schema_editor.execute(f"DROP TRIGGER audit_no_{what}")


class Migration(migrations.Migration):
    dependencies = [("audit", "0001_initial")]
    operations = [migrations.RunPython(add, remove)]
