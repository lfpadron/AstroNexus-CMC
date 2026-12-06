"""Bind authenticated security events to their actor and institutional membership."""

from django.db import migrations

SQL = """
CREATE FUNCTION audit_security_context_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.event_type LIKE 'security.%' AND NEW.event_type <> 'security.access_denied' THEN
    IF NEW.actor_id IS NULL THEN
      IF NEW.entity_type <> 'system' OR NEW.entity_id IS NOT NULL OR NEW.institution_id IS NOT NULL THEN
        RAISE EXCEPTION 'Anonymous security context cannot identify an account' USING ERRCODE='23514';
      END IF;
    ELSE
      IF NEW.entity_type <> 'user' OR NEW.entity_id IS DISTINCT FROM NEW.actor_id THEN
        RAISE EXCEPTION 'Security actor and entity mismatch' USING ERRCODE='23514';
      END IF;
      IF NEW.institution_id IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM identity_institutionmembership
        WHERE user_id=NEW.actor_id AND institution_id=NEW.institution_id
      ) THEN
        RAISE EXCEPTION 'Security actor outside institution' USING ERRCODE='23514';
      END IF;
    END IF;
    IF NEW.event_type='security.login.succeeded' AND (
      NEW.actor_id IS NULL OR NEW.institution_id IS NULL OR NEW.metadata->>'outcome' <> 'success'
    ) THEN
      RAISE EXCEPTION 'Successful login requires authenticated context' USING ERRCODE='23514';
    END IF;
  END IF;
  RETURN NEW;
END;
$$;
CREATE TRIGGER audit_security_context BEFORE INSERT ON audit_auditevent
FOR EACH ROW EXECUTE FUNCTION audit_security_context_guard();
"""


class Migration(migrations.Migration):
    dependencies = [("audit", "0007_authenticated_context")]
    operations = [migrations.RunSQL(SQL, reverse_sql=migrations.RunSQL.noop)]
