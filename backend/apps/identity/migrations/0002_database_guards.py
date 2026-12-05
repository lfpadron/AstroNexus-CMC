from django.db import migrations

SQL = r"""
CREATE FUNCTION identity_lock_institution(value uuid) RETURNS void LANGUAGE sql AS $$
  SELECT pg_advisory_xact_lock(hashtextextended('identity:' || value::text, 0));
$$;
CREATE FUNCTION identity_lock_user(value uuid) RETURNS void LANGUAGE sql AS $$
  SELECT pg_advisory_xact_lock(hashtextextended('identity-user:' || value::text, 0));
$$;

CREATE FUNCTION identity_validate_institution(institution uuid) RETURNS void LANGUAGE plpgsql AS $$
DECLARE point timestamptz; appointments integer; duties integer; covered integer;
BEGIN
  PERFORM identity_lock_institution(institution);
  IF EXISTS (
    SELECT 1 FROM identity_administratordutyperiod d
    JOIN identity_administratorappointment a ON a.id=d.appointment_id
    JOIN identity_institutionmembership m ON m.id=a.membership_id
    WHERE m.institution_id=institution AND d.is_active AND
      (NOT a.is_active OR d.starts_at<a.starts_at OR
       (a.ends_at IS NOT NULL AND (d.ends_at IS NULL OR d.ends_at>a.ends_at)))
  ) THEN RAISE EXCEPTION 'Duty outside appointment' USING ERRCODE='23514'; END IF;
  IF EXISTS (
    SELECT 1 FROM identity_administratorappointment a
    JOIN identity_institutionmembership m ON m.id=a.membership_id
    JOIN identity_administratorappointment b ON b.membership_id=m.id AND b.id>a.id
    WHERE m.institution_id=institution AND a.is_active AND b.is_active
      AND tstzrange(a.starts_at,a.ends_at,'[)') && tstzrange(b.starts_at,b.ends_at,'[)')
  ) THEN RAISE EXCEPTION 'Overlapping appointments for one person' USING ERRCODE='23514'; END IF;
  IF EXISTS (
    SELECT 1 FROM identity_administratordutyperiod d
    JOIN identity_administratorappointment a ON a.id=d.appointment_id
    JOIN identity_institutionmembership m ON m.id=a.membership_id
    JOIN identity_administratordutyperiod e ON e.appointment_id=a.id AND e.id>d.id
    WHERE m.institution_id=institution AND d.is_active AND e.is_active
      AND tstzrange(d.starts_at,d.ends_at,'[)') && tstzrange(e.starts_at,e.ends_at,'[)')
  ) THEN RAISE EXCEPTION 'Overlapping duty periods for one person' USING ERRCODE='23514'; END IF;
  FOR point IN
    SELECT a.starts_at FROM identity_administratorappointment a
      JOIN identity_institutionmembership m ON m.id=a.membership_id
      WHERE m.institution_id=institution AND a.is_active
    UNION SELECT d.starts_at FROM identity_administratordutyperiod d
      JOIN identity_administratorappointment a ON a.id=d.appointment_id
      JOIN identity_institutionmembership m ON m.id=a.membership_id
      WHERE m.institution_id=institution AND a.is_active AND d.is_active
  LOOP
    SELECT count(DISTINCT m.user_id) INTO appointments FROM identity_administratorappointment a
      JOIN identity_institutionmembership m ON m.id=a.membership_id
      WHERE m.institution_id=institution AND a.is_active AND a.starts_at<=point
        AND (a.ends_at IS NULL OR point<a.ends_at);
    SELECT count(DISTINCT m.user_id) INTO duties FROM identity_administratordutyperiod d
      JOIN identity_administratorappointment a ON a.id=d.appointment_id
      JOIN identity_institutionmembership m ON m.id=a.membership_id
      WHERE m.institution_id=institution AND a.is_active AND d.is_active
        AND d.starts_at<=point AND (d.ends_at IS NULL OR point<d.ends_at)
        AND a.starts_at<=point AND (a.ends_at IS NULL OR point<a.ends_at);
    IF appointments>4 OR duties>3 THEN
      RAISE EXCEPTION 'Administrative temporal capacity exceeded' USING ERRCODE='23514';
    END IF;
  END LOOP;
  IF NOT EXISTS (SELECT 1 FROM identity_institutionpolicy
                 WHERE institution_id=institution AND administrator_protection) THEN RETURN; END IF;
  -- Check every future boundary, not just the number of administrators right now.
  FOR point IN
    SELECT CURRENT_TIMESTAMP
    UNION SELECT v FROM (
      SELECT unnest(ARRAY[a.starts_at,a.ends_at,d.starts_at,d.ends_at,m.starts_at,m.ends_at,r.starts_at,r.ends_at]) v
      FROM identity_administratorappointment a
      JOIN identity_institutionmembership m ON m.id=a.membership_id
      JOIN identity_administratordutyperiod d ON d.appointment_id=a.id
      JOIN identity_roleassignment r ON r.membership_id=m.id
      WHERE m.institution_id=institution
    ) boundaries WHERE v>CURRENT_TIMESTAMP
  LOOP
    SELECT count(DISTINCT m.user_id) INTO covered FROM identity_administratordutyperiod d
      JOIN identity_administratorappointment a ON a.id=d.appointment_id
      JOIN identity_institutionmembership m ON m.id=a.membership_id
      JOIN real_estate_institution i ON i.id=m.institution_id
      JOIN core_user u ON u.id=m.user_id
      JOIN identity_personprofile p ON p.user_id=u.id
      JOIN identity_mfacredential f ON f.user_id=u.id
      JOIN identity_roleassignment r ON r.membership_id=m.id
      JOIN identity_role role ON role.id=r.role_id
      WHERE m.institution_id=institution AND i.is_active AND m.is_active AND a.is_active AND d.is_active
        AND u.is_active AND u.account_state='ACTIVE' AND u.email_verified_at IS NOT NULL
        AND p.first_name<>'' AND p.last_name<>'' AND p.primary_phone<>''
        AND f.enabled_at IS NOT NULL AND NOT f.recovery_required
        AND role.code='SYSTEM_ADMIN' AND r.is_active AND r.scope_type='institution'
        AND EXISTS (SELECT 1 FROM identity_rolepermission rp JOIN identity_permission perm ON perm.id=rp.permission_id
                    WHERE rp.role_id=role.id AND rp.is_active AND perm.code='system_admin.manage_appointments')
        AND d.starts_at<=point AND (d.ends_at IS NULL OR point<d.ends_at)
        AND a.starts_at<=point AND (a.ends_at IS NULL OR point<a.ends_at)
        AND m.starts_at<=point AND (m.ends_at IS NULL OR point<m.ends_at)
        AND r.starts_at<=point AND (r.ends_at IS NULL OR point<r.ends_at);
    IF covered=0 THEN RAISE EXCEPTION 'Administrative coverage gap' USING ERRCODE='23514'; END IF;
  END LOOP;
END;
$$;

CREATE FUNCTION identity_record_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE data jsonb; prior jsonb; institution uuid; person uuid; parent uuid; other uuid; key text;
BEGIN
  IF TG_OP='DELETE' THEN RAISE EXCEPTION 'Identity history cannot be deleted' USING ERRCODE='42501'; END IF;
  data:=to_jsonb(NEW);
  IF TG_OP='UPDATE' THEN
    prior:=to_jsonb(OLD);
    FOREACH key IN ARRAY ARRAY['id','created_at','user_id','institution_id','membership_id','appointment_id','credential_id','profile_id','role_id','permission_id'] LOOP
      IF data ? key AND data->key IS DISTINCT FROM prior->key THEN
        RAISE EXCEPTION 'Immutable identity reference' USING ERRCODE='23514';
      END IF;
    END LOOP;
    FOREACH key IN ARRAY ARRAY['consumed_at','revoked_at'] LOOP
      IF prior ? key AND prior->key<>'null'::jsonb AND data->key IS DISTINCT FROM prior->key THEN
        RAISE EXCEPTION 'Consumed or revoked credential cannot be restored' USING ERRCODE='23514';
      END IF;
    END LOOP;
  END IF;
  person:=NULLIF(data->>'user_id','')::uuid;
  institution:=NULLIF(data->>'institution_id','')::uuid;
  IF data ? 'membership_id' THEN
    SELECT institution_id,user_id INTO institution,person FROM identity_institutionmembership WHERE id=(data->>'membership_id')::uuid;
  ELSIF data ? 'appointment_id' THEN
    SELECT m.institution_id,m.user_id INTO institution,person FROM identity_administratorappointment a
      JOIN identity_institutionmembership m ON m.id=a.membership_id WHERE a.id=(data->>'appointment_id')::uuid;
  END IF;
  IF institution IS NOT NULL THEN PERFORM identity_lock_institution(institution); END IF;
  IF person IS NOT NULL THEN PERFORM identity_lock_user(person); END IF;
  IF TG_TABLE_NAME='identity_contactmethod' AND (data->>'is_active')::boolean THEN
    IF (SELECT count(*) FROM identity_contactmethod WHERE user_id=NEW.user_id AND is_active AND id<>NEW.id)>=4 THEN
      RAISE EXCEPTION 'At most four active additional contacts' USING ERRCODE='23514';
    END IF;
    IF NEW.notification_authorized AND NEW.verified_at IS NULL THEN
      RAISE EXCEPTION 'Notification contact is not verified' USING ERRCODE='23514';
    END IF;
  ELSIF TG_TABLE_NAME='identity_roleassignment' THEN
    IF NEW.scope_type='building' THEN
      SELECT c.institution_id INTO other FROM real_estate_building b JOIN real_estate_campus c ON c.id=b.campus_id WHERE b.id=NEW.scope_id;
    ELSIF NEW.scope_type='service_area' THEN
      SELECT institution_id INTO other FROM identity_servicearea WHERE id=NEW.scope_id;
    ELSE other:=institution; END IF;
    IF institution IS DISTINCT FROM other THEN RAISE EXCEPTION 'Role scope outside institution' USING ERRCODE='23514'; END IF;
    IF (SELECT code FROM identity_role WHERE id=NEW.role_id)='SYSTEM_ADMIN' AND NEW.scope_type<>'institution' THEN
      RAISE EXCEPTION 'Invalid administrative scope' USING ERRCODE='23514';
    END IF;
  ELSIF TG_TABLE_NAME='identity_staffassignment' THEN
    IF NOT EXISTS (SELECT 1 FROM identity_company c JOIN identity_servicearea a ON a.institution_id=c.institution_id
                   WHERE c.id=NEW.company_id AND a.id=NEW.service_area_id AND c.institution_id=institution) THEN
      RAISE EXCEPTION 'Staff references outside institution' USING ERRCODE='23514';
    END IF;
  ELSIF TG_TABLE_NAME='identity_professionalprofile' AND data->>'primary_specialty_id' IS NOT NULL THEN
    IF NOT EXISTS (SELECT 1 FROM identity_specialty WHERE id=NEW.primary_specialty_id AND institution_id=institution) THEN
      RAISE EXCEPTION 'Specialty outside institution' USING ERRCODE='23514';
    END IF;
  ELSIF TG_TABLE_NAME='identity_professionalspecialty' THEN
    SELECT m.institution_id INTO institution FROM identity_professionalprofile p
      JOIN identity_institutionmembership m ON m.id=p.membership_id WHERE p.id=NEW.profile_id;
    IF NOT EXISTS (SELECT 1 FROM identity_specialty WHERE id=NEW.specialty_id AND institution_id=institution) THEN
      RAISE EXCEPTION 'Additional specialty outside institution' USING ERRCODE='23514';
    END IF;
  ELSIF TG_TABLE_NAME='identity_importreview' THEN
    SELECT c.institution_id INTO other FROM real_estate_building b JOIN real_estate_campus c ON c.id=b.campus_id WHERE b.id=NEW.building_id;
    IF institution IS DISTINCT FROM other OR NOT EXISTS (SELECT 1 FROM identity_institutionmembership WHERE institution_id=institution AND user_id=NEW.user_id) THEN
      RAISE EXCEPTION 'Import context outside institution' USING ERRCODE='23514';
    END IF;
  ELSIF TG_TABLE_NAME='identity_administratordutyperiod' AND data->>'substitute_for_id' IS NOT NULL THEN
    SELECT m.institution_id INTO other FROM identity_administratorappointment a
      JOIN identity_institutionmembership m ON m.id=a.membership_id WHERE a.id=NEW.substitute_for_id;
    IF institution IS DISTINCT FROM other OR NEW.appointment_id=NEW.substitute_for_id THEN
      RAISE EXCEPTION 'Invalid substitution' USING ERRCODE='23514';
    END IF;
  ELSIF TG_TABLE_NAME='identity_invitation' THEN
    IF NEW.state NOT IN ('ISSUED','CONSUMED','EXPIRED','REVOKED') OR jsonb_typeof(NEW.role_codes)<>'array' THEN
      RAISE EXCEPTION 'Invalid invitation state' USING ERRCODE='23514';
    END IF;
    IF TG_OP='UPDATE' AND (NEW.token_digest<>OLD.token_digest OR NEW.recipient_email<>OLD.recipient_email OR NEW.role_codes<>OLD.role_codes OR (OLD.state<>'ISSUED' AND NEW.state<>OLD.state)) THEN
      RAISE EXCEPTION 'Immutable invitation credential' USING ERRCODE='23514';
    END IF;
  ELSIF TG_TABLE_NAME='identity_mfacredential' AND TG_OP='UPDATE' THEN
    IF NEW.encrypted_secret=OLD.encrypted_secret AND NEW.last_counter<OLD.last_counter THEN
      RAISE EXCEPTION 'TOTP counter cannot move backwards' USING ERRCODE='23514';
    END IF;
    IF NEW.encrypted_secret<>OLD.encrypted_secret OR NEW.enabled_at IS DISTINCT FROM OLD.enabled_at OR NEW.recovery_required<>OLD.recovery_required THEN
      UPDATE core_user SET auth_version=auth_version+1 WHERE id=NEW.user_id;
    END IF;
  ELSIF TG_TABLE_NAME='identity_institutionpolicy' AND TG_OP='UPDATE' AND (prior->>'administrator_protection')::boolean AND NOT (data->>'administrator_protection')::boolean THEN
    RAISE EXCEPTION 'Administrative coverage protection cannot be disabled' USING ERRCODE='23514';
  END IF;
  IF data ? 'code' AND (data->>'code'<>upper(btrim(data->>'code')) OR data->>'code'='') AND TG_TABLE_NAME NOT IN ('identity_permission') THEN
    RAISE EXCEPTION 'Catalog code must be canonical' USING ERRCODE='23514';
  END IF;
  RETURN NEW;
END;
$$;

CREATE FUNCTION identity_user_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE institution uuid;
BEGIN
  IF TG_OP='DELETE' THEN RAISE EXCEPTION 'Account history cannot be deleted' USING ERRCODE='42501'; END IF;
  IF NEW.email<>lower(btrim(NEW.email)) OR NEW.account_state NOT IN ('PENDING_ACTIVATION','ACTIVE','SUSPENDED','DEACTIVATED') OR NEW.is_active<>(NEW.account_state='ACTIVE') THEN
    RAISE EXCEPTION 'Invalid canonical account state' USING ERRCODE='23514';
  END IF;
  IF TG_OP='UPDATE' THEN
    IF NEW.id<>OLD.id OR NEW.created_at<>OLD.created_at THEN RAISE EXCEPTION 'Immutable account identity' USING ERRCODE='23514'; END IF;
    FOR institution IN SELECT institution_id FROM identity_institutionmembership WHERE user_id=NEW.id ORDER BY institution_id LOOP
      PERFORM identity_lock_institution(institution);
    END LOOP;
    IF NEW.password<>OLD.password OR NEW.email<>OLD.email OR NEW.account_state<>OLD.account_state THEN
      NEW.auth_version:=greatest(NEW.auth_version,OLD.auth_version+1);
    ELSIF NEW.auth_version<OLD.auth_version THEN RAISE EXCEPTION 'Authorization version cannot decrease' USING ERRCODE='23514'; END IF;
  END IF;
  RETURN NEW;
END;
$$;

CREATE FUNCTION identity_recheck() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE institution uuid; data jsonb;
BEGIN
  data:=CASE WHEN TG_OP='DELETE' THEN to_jsonb(OLD) ELSE to_jsonb(NEW) END;
  -- Deferred checks see the final state of coordinated scheduling/activation transactions.
  FOR institution IN
    SELECT affected FROM (
      SELECT (data->>'institution_id')::uuid affected
      UNION SELECT (data->>'id')::uuid WHERE TG_TABLE_NAME='real_estate_institution'
      UNION SELECT m.institution_id FROM identity_institutionmembership m
        WHERE m.id=(data->>'membership_id')::uuid OR m.user_id=(data->>'user_id')::uuid
           OR (TG_TABLE_NAME='core_user' AND m.user_id=(data->>'id')::uuid)
      UNION SELECT m.institution_id FROM identity_administratorappointment a
        JOIN identity_institutionmembership m ON m.id=a.membership_id WHERE a.id=(data->>'appointment_id')::uuid
      UNION SELECT m.institution_id FROM identity_roleassignment r
        JOIN identity_institutionmembership m ON m.id=r.membership_id
        WHERE r.role_id=(data->>'role_id')::uuid OR (TG_TABLE_NAME='identity_role' AND r.role_id=(data->>'id')::uuid)
      UNION SELECT m.institution_id FROM identity_rolepermission rp
        JOIN identity_roleassignment r ON r.role_id=rp.role_id
        JOIN identity_institutionmembership m ON m.id=r.membership_id
        WHERE TG_TABLE_NAME='identity_permission' AND rp.permission_id=(data->>'id')::uuid
    ) ids WHERE affected IS NOT NULL ORDER BY affected
  LOOP
    PERFORM identity_validate_institution(institution);
  END LOOP;
  RETURN NULL;
END;
$$;
CREATE TRIGGER identity_user_guard BEFORE INSERT OR UPDATE OR DELETE ON core_user FOR EACH ROW EXECUTE FUNCTION identity_user_guard();
CREATE CONSTRAINT TRIGGER identity_user_coverage AFTER INSERT OR UPDATE OR DELETE ON core_user DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION identity_recheck();
CREATE CONSTRAINT TRIGGER identity_institution_coverage AFTER UPDATE ON real_estate_institution DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION identity_recheck();
DO $$ DECLARE name text; BEGIN
  FOREACH name IN ARRAY ARRAY['personprofile','contactmethod','institutionmembership','permission','role','rolepermission','roleassignment','company','servicearea','specialty','staffassignment','professionalprofile','professionalspecialty','invitation','accounttoken','mfacredential','recoverycode','portalsession','administratorappointment','administratordutyperiod','institutionpolicy','maildelivery','importreview'] LOOP
    EXECUTE format('CREATE TRIGGER identity_record_guard BEFORE INSERT OR UPDATE OR DELETE ON identity_%I FOR EACH ROW EXECUTE FUNCTION identity_record_guard()', name);
  END LOOP;
  FOREACH name IN ARRAY ARRAY['personprofile','institutionmembership','role','permission','rolepermission','roleassignment','mfacredential','administratorappointment','administratordutyperiod','institutionpolicy'] LOOP
    EXECUTE format('CREATE CONSTRAINT TRIGGER identity_coverage AFTER INSERT OR UPDATE OR DELETE ON identity_%I DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION identity_recheck()', name);
  END LOOP;
END $$;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("identity", "0001_initial"),
        ("core", "0002_user_account_state_user_auth_version_and_more"),
    ]
    operations = [migrations.RunSQL(SQL)]
