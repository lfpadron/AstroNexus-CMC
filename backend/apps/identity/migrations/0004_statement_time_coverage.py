from django.db import migrations

SQL = r"""
CREATE OR REPLACE FUNCTION identity_validate_institution(institution uuid) RETURNS void LANGUAGE plpgsql AS $$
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
    SELECT statement_timestamp()
    UNION SELECT v FROM (
      SELECT unnest(ARRAY[a.starts_at,a.ends_at,d.starts_at,d.ends_at,m.starts_at,m.ends_at,r.starts_at,r.ends_at]) v
      FROM identity_administratorappointment a
      JOIN identity_institutionmembership m ON m.id=a.membership_id
      JOIN identity_administratordutyperiod d ON d.appointment_id=a.id
      JOIN identity_roleassignment r ON r.membership_id=m.id
      WHERE m.institution_id=institution
    ) boundaries WHERE v>statement_timestamp()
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

"""


class Migration(migrations.Migration):
    dependencies = [("identity", "0003_portalsession_administrative")]
    operations = [migrations.RunSQL(SQL)]
