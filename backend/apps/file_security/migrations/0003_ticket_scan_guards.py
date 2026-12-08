from django.db import migrations

SQL = r"""
CREATE FUNCTION ticket_scan_binding_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM tickets_stagedattachment u
    JOIN file_security_filescanresult original_scan ON original_scan.id=NEW.original_scan_id
    JOIN file_security_filescanresult sanitized_scan ON sanitized_scan.id=NEW.sanitized_scan_id
    WHERE u.id=NEW.upload_id AND u.institution_id=NEW.institution_id
      AND original_scan.institution_id=NEW.institution_id AND sanitized_scan.institution_id=NEW.institution_id
      AND original_scan.actor_id=u.actor_id AND sanitized_scan.actor_id=u.actor_id
      AND original_scan.result='CLEAN' AND sanitized_scan.result='CLEAN'
      AND original_scan.content_hash=u.original_hash AND sanitized_scan.content_hash=u.sanitized_hash
      AND original_scan.byte_count=u.original_bytes AND sanitized_scan.byte_count=u.sanitized_bytes
  ) THEN RAISE EXCEPTION 'Ticket file scan binding mismatch' USING ERRCODE='23514'; END IF;
  RETURN NEW;
END; $$;
CREATE TRIGGER file_security_fact_guard BEFORE INSERT OR UPDATE OR DELETE ON file_security_ticketfilescan FOR EACH ROW EXECUTE FUNCTION document_guard();
CREATE TRIGGER file_security_no_truncate BEFORE TRUNCATE ON file_security_ticketfilescan FOR EACH STATEMENT EXECUTE FUNCTION document_guard();
CREATE TRIGGER ticket_scan_binding_guard BEFORE INSERT ON file_security_ticketfilescan FOR EACH ROW EXECUTE FUNCTION ticket_scan_binding_guard();
"""


class Migration(migrations.Migration):
    dependencies = [("file_security", "0002_ticketfilescan"), ("documents", "0005_unambiguous_consistency")]
    operations = [migrations.RunSQL(SQL)]
