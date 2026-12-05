from django.db import migrations

SQL = r"""

CREATE OR REPLACE FUNCTION identity_credential_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE data jsonb; prior jsonb; key text; immutable text[];
BEGIN
  data:=to_jsonb(NEW);
  IF TG_TABLE_NAME='identity_accounttoken' AND data->>'kind' NOT IN ('password_reset','email_change') THEN
    RAISE EXCEPTION 'Invalid account token kind' USING ERRCODE='23514';
  END IF;
  IF TG_OP='UPDATE' THEN
    prior:=to_jsonb(OLD);
    immutable:=CASE TG_TABLE_NAME
      WHEN 'identity_invitation' THEN ARRAY['token_digest','recipient_email','role_codes','expires_at','issued_by_id','correlation_id']
      WHEN 'identity_accounttoken' THEN ARRAY['token_digest','kind','new_email','expires_at']
      WHEN 'identity_recoverycode' THEN ARRAY['digest','expires_at']
      WHEN 'identity_importreview' THEN ARRAY['building_id','file_hash','plan','expires_at']
      WHEN 'identity_portalsession' THEN ARRAY['authenticated_at','auth_version','mfa_at']
      ELSE ARRAY[]::text[] END;
    FOREACH key IN ARRAY immutable LOOP
      IF data->key IS DISTINCT FROM prior->key THEN
        RAISE EXCEPTION 'Immutable credential or reviewed receipt' USING ERRCODE='23514';
      END IF;
    END LOOP;
    IF TG_TABLE_NAME='identity_portalsession' THEN
      IF NEW.absolute_expires_at>OLD.absolute_expires_at OR (OLD.administrative AND NOT NEW.administrative)
         OR (OLD.recovery_only AND NOT NEW.recovery_only) THEN
        RAISE EXCEPTION 'Session authority cannot be extended in place' USING ERRCODE='23514';
      END IF;
    END IF;
  END IF;
  RETURN NEW;
END;
$$;
CREATE FUNCTION identity_emergency_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF TG_OP<>'INSERT' THEN RAISE EXCEPTION 'Emergency history is append-only' USING ERRCODE='42501'; END IF;
  PERFORM identity_lock_institution(NEW.institution_id);
  PERFORM identity_lock_user(NEW.user_id);
  IF NOT EXISTS (SELECT 1 FROM identity_institutionmembership WHERE user_id=NEW.user_id AND institution_id=NEW.institution_id) THEN
    RAISE EXCEPTION 'Emergency identity outside institution' USING ERRCODE='23514';
  END IF;
  RETURN NEW;
END;
$$;
CREATE TRIGGER identity_emergency_guard BEFORE INSERT OR UPDATE OR DELETE ON identity_emergencyrecovery FOR EACH ROW EXECUTE FUNCTION identity_emergency_guard();
"""


class Migration(migrations.Migration):
    dependencies = [("identity", "0008_recoverycode_expires_at")]
    operations = [migrations.RunSQL(SQL)]
