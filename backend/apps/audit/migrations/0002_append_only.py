from django.db import migrations

SQL = """
CREATE FUNCTION audit_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE pair record;
BEGIN
    IF TG_OP <> 'INSERT' THEN
        RAISE EXCEPTION 'Audit events are append-only' USING ERRCODE = '42501';
    END IF;
    NEW.timestamp := clock_timestamp();
    IF jsonb_typeof(NEW.metadata) <> 'object' OR octet_length(NEW.metadata::text) > 512 THEN
        RAISE EXCEPTION 'Invalid audit metadata' USING ERRCODE = '23514';
    END IF;
    FOR pair IN SELECT * FROM jsonb_each_text(NEW.metadata) LOOP
        IF NOT ((pair.key = 'outcome' AND pair.value IN ('success', 'failure', 'denied'))
             OR (pair.key = 'reason_code' AND pair.value IN ('baseline', 'policy', 'validation')))
             OR jsonb_typeof(NEW.metadata -> pair.key) <> 'string' THEN
            RAISE EXCEPTION 'Unapproved audit metadata' USING ERRCODE = '23514';
        END IF;
    END LOOP;
    RETURN NEW;
END;
$$;
CREATE TRIGGER audit_insert_guard BEFORE INSERT ON audit_auditevent
    FOR EACH ROW EXECUTE FUNCTION audit_guard();
CREATE TRIGGER audit_change_guard BEFORE UPDATE OR DELETE ON audit_auditevent
    FOR EACH ROW EXECUTE FUNCTION audit_guard();
CREATE TRIGGER audit_truncate_guard BEFORE TRUNCATE ON audit_auditevent
    FOR EACH STATEMENT EXECUTE FUNCTION audit_guard();
"""


class Migration(migrations.Migration):
    dependencies = [("audit", "0001_initial")]
    operations = [migrations.RunSQL(SQL)]
