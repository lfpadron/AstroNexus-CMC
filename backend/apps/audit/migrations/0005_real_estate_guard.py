from django.db import migrations

SQL = """
CREATE OR REPLACE FUNCTION audit_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE pair record; value jsonb; allowed text[]; owner_id uuid; expected text;
BEGIN
  IF TG_OP <> 'INSERT' THEN
    RAISE EXCEPTION 'Audit events are append-only' USING ERRCODE='42501';
  END IF;
  NEW.timestamp := clock_timestamp();
  IF jsonb_typeof(NEW.metadata) <> 'object' OR octet_length(NEW.metadata::text) > 512 THEN
    RAISE EXCEPTION 'Invalid audit metadata' USING ERRCODE='23514';
  END IF;
  allowed := ARRAY['outcome','reason_code'];
  IF NEW.event_type LIKE 'real_estate.%' THEN
    IF NEW.institution_id IS NULL OR NEW.entity_id IS NULL OR NEW.channel <> 'local_admin' OR NEW.actor_id IS NOT NULL THEN
      RAISE EXCEPTION 'Invalid local catalog audit context' USING ERRCODE='23514';
    END IF;
    PERFORM id FROM real_estate_institution WHERE id=NEW.institution_id FOR KEY SHARE;
    IF NOT FOUND THEN
      RAISE EXCEPTION 'Unknown audit institution' USING ERRCODE='23503';
    END IF;
    CASE NEW.entity_type
      WHEN 'institution' THEN SELECT id INTO owner_id FROM real_estate_institution WHERE id=NEW.entity_id;
      WHEN 'campus' THEN SELECT institution_id INTO owner_id FROM real_estate_campus WHERE id=NEW.entity_id;
      WHEN 'building' THEN SELECT c.institution_id INTO owner_id FROM real_estate_building b JOIN real_estate_campus c ON b.campus_id=c.id WHERE b.id=NEW.entity_id;
      WHEN 'floor' THEN SELECT c.institution_id INTO owner_id FROM real_estate_floor f JOIN real_estate_building b ON f.building_id=b.id JOIN real_estate_campus c ON b.campus_id=c.id WHERE f.id=NEW.entity_id;
      WHEN 'office' THEN SELECT c.institution_id INTO owner_id FROM real_estate_office o JOIN real_estate_building b ON o.building_id=b.id JOIN real_estate_campus c ON b.campus_id=c.id WHERE o.id=NEW.entity_id;
      ELSE RAISE EXCEPTION 'Invalid catalog entity type' USING ERRCODE='23514';
    END CASE;
    IF owner_id IS DISTINCT FROM NEW.institution_id THEN
      RAISE EXCEPTION 'Audit entity outside institution' USING ERRCODE='23514';
    END IF;
    IF NEW.event_type LIKE '%.created' THEN
      expected := split_part(NEW.event_type,'.',2);
    ELSIF NEW.event_type LIKE 'real_estate.office.%' THEN expected := 'office';
    ELSIF NEW.event_type = 'real_estate.import.applied' THEN expected := 'building';
    ELSE expected := NEW.entity_type;
    END IF;
    IF expected <> NEW.entity_type THEN RAISE EXCEPTION 'Audit event/entity mismatch' USING ERRCODE='23514'; END IF;
    allowed := ARRAY['outcome'];
    CASE NEW.event_type
      WHEN 'real_estate.entity.updated' THEN allowed := allowed || ARRAY['fields','before_hash','after_hash'];
      WHEN 'real_estate.entity.activated' THEN allowed := allowed || ARRAY['old_active','new_active'];
      WHEN 'real_estate.entity.deactivated' THEN allowed := allowed || ARRAY['old_active','new_active'];
      WHEN 'real_estate.office.renamed' THEN allowed := allowed || ARRAY['old_code','new_code'];
      WHEN 'real_estate.office.moved' THEN allowed := allowed || ARRAY['old_floor','new_floor'];
      WHEN 'real_estate.import.applied' THEN allowed := allowed || ARRAY['file_hash','plan_hash','created','updated','unchanged'];
      ELSE NULL;
    END CASE;
  END IF;
  FOR pair IN SELECT * FROM jsonb_each_text(NEW.metadata) LOOP
    value := NEW.metadata -> pair.key;
    IF NOT pair.key = ANY(allowed) THEN RAISE EXCEPTION 'Unapproved metadata key' USING ERRCODE='23514'; END IF;
    IF NOT (
      (pair.key='outcome' AND jsonb_typeof(value)='string' AND pair.value IN ('success','failure','denied')) OR
      (pair.key='reason_code' AND jsonb_typeof(value)='string' AND pair.value IN ('baseline','policy','validation')) OR
      (pair.key IN ('before_hash','after_hash','file_hash','plan_hash') AND jsonb_typeof(value)='string' AND pair.value ~ '^[0-9a-f]{64}$') OR
      (pair.key IN ('old_code','new_code') AND jsonb_typeof(value)='string' AND char_length(pair.value) BETWEEN 1 AND 32 AND pair.value !~ '[[:cntrl:]]') OR
      (pair.key IN ('old_floor','new_floor') AND jsonb_typeof(value)='string' AND pair.value ~ '^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$') OR
      (pair.key IN ('old_active','new_active') AND jsonb_typeof(value)='boolean') OR
      (pair.key IN ('created','updated','unchanged') AND jsonb_typeof(value)='number' AND pair.value ~ '^[0-9]{1,4}$' AND pair.value::integer BETWEEN 0 AND 5000) OR
      (pair.key='fields' AND jsonb_typeof(value)='array' AND jsonb_array_length(value) BETWEEN 1 AND 4 AND value <@ '["name","address","sort_order","description"]'::jsonb)
    ) THEN RAISE EXCEPTION 'Unapproved metadata value' USING ERRCODE='23514'; END IF;
  END LOOP;
  RETURN NEW;
END;
$$;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("audit", "0004_remove_auditevent_audit_event_type_allowed_and_more"),
        ("real_estate", "0002_database_guards"),
    ]
    operations = [migrations.RunSQL(SQL)]
