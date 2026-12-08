from django.db import migrations

SQL = r"""

CREATE OR REPLACE FUNCTION audit_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE filter_pair record; pair record; value jsonb; allowed text[]; owner_id uuid; expected text;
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
    IF NEW.institution_id IS NULL OR NEW.entity_id IS NULL OR NOT ((NEW.channel='local_admin' AND NEW.actor_id IS NULL) OR (NEW.channel IN ('web','api') AND NEW.actor_id IS NOT NULL)) THEN
      RAISE EXCEPTION 'Invalid local catalog audit context' USING ERRCODE='23514';
    END IF;
    IF NEW.actor_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM identity_institutionmembership m JOIN core_user u ON u.id=m.user_id WHERE u.id=NEW.actor_id AND m.institution_id=NEW.institution_id) THEN RAISE EXCEPTION 'Actor outside institution' USING ERRCODE='23514'; END IF;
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
      WHEN 'real_estate.export.completed' THEN allowed := allowed || ARRAY['file_hash','created'];
      ELSE NULL;
    END CASE;
  END IF;

  IF NEW.event_type LIKE 'identity.%' AND NEW.event_type<>'identity.created' THEN
    IF NEW.institution_id IS NULL OR NEW.entity_id IS NULL OR NOT EXISTS (SELECT 1 FROM real_estate_institution WHERE id=NEW.institution_id) THEN
      RAISE EXCEPTION 'Identity audit requires institutional context' USING ERRCODE='23514';
    END IF;
    IF NOT ((NEW.channel='local_admin' AND NEW.actor_id IS NULL) OR (NEW.channel IN ('web','api') AND NEW.actor_id IS NOT NULL)) THEN
      RAISE EXCEPTION 'Invalid identity actor channel' USING ERRCODE='23514';
    END IF;
    IF NEW.actor_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM identity_institutionmembership WHERE user_id=NEW.actor_id AND institution_id=NEW.institution_id) THEN
      RAISE EXCEPTION 'Identity actor outside institution' USING ERRCODE='23514';
    END IF;
    owner_id:=NULL;
    CASE NEW.entity_type
      WHEN 'institution' THEN SELECT id INTO owner_id FROM real_estate_institution WHERE id=NEW.entity_id;
      WHEN 'user' THEN SELECT institution_id INTO owner_id FROM identity_institutionmembership WHERE user_id=NEW.entity_id AND institution_id=NEW.institution_id;
      WHEN 'personprofile' THEN SELECT m.institution_id INTO owner_id FROM identity_personprofile p JOIN identity_institutionmembership m ON m.user_id=p.user_id WHERE p.id=NEW.entity_id AND m.institution_id=NEW.institution_id;
      WHEN 'contactmethod' THEN SELECT m.institution_id INTO owner_id FROM identity_contactmethod p JOIN identity_institutionmembership m ON m.user_id=p.user_id WHERE p.id=NEW.entity_id AND m.institution_id=NEW.institution_id;
      WHEN 'institutionmembership' THEN SELECT institution_id INTO owner_id FROM identity_institutionmembership WHERE id=NEW.entity_id;
      WHEN 'roleassignment' THEN SELECT m.institution_id INTO owner_id FROM identity_roleassignment p JOIN identity_institutionmembership m ON m.id=p.membership_id WHERE p.id=NEW.entity_id;
      WHEN 'company' THEN SELECT institution_id INTO owner_id FROM identity_company WHERE id=NEW.entity_id;
      WHEN 'servicearea' THEN SELECT institution_id INTO owner_id FROM identity_servicearea WHERE id=NEW.entity_id;
      WHEN 'specialty' THEN SELECT institution_id INTO owner_id FROM identity_specialty WHERE id=NEW.entity_id;
      WHEN 'staffassignment' THEN SELECT m.institution_id INTO owner_id FROM identity_staffassignment p JOIN identity_institutionmembership m ON m.id=p.membership_id WHERE p.id=NEW.entity_id;
      WHEN 'invitation' THEN SELECT m.institution_id INTO owner_id FROM identity_invitation p JOIN identity_institutionmembership m ON m.id=p.membership_id WHERE p.id=NEW.entity_id;
      WHEN 'portalsession' THEN SELECT institution_id INTO owner_id FROM identity_portalsession WHERE id=NEW.entity_id;
      WHEN 'administratorappointment' THEN SELECT m.institution_id INTO owner_id FROM identity_administratorappointment p JOIN identity_institutionmembership m ON m.id=p.membership_id WHERE p.id=NEW.entity_id;
      WHEN 'administratordutyperiod' THEN SELECT m.institution_id INTO owner_id FROM identity_administratordutyperiod p JOIN identity_administratorappointment a ON a.id=p.appointment_id JOIN identity_institutionmembership m ON m.id=a.membership_id WHERE p.id=NEW.entity_id;
      ELSE NULL;
    END CASE;
    IF owner_id IS DISTINCT FROM NEW.institution_id THEN RAISE EXCEPTION 'Identity entity outside institution' USING ERRCODE='23514'; END IF;
    expected:=CASE split_part(NEW.event_type,'.',2)
      WHEN 'invitation' THEN 'invitation' WHEN 'role' THEN 'roleassignment'
      WHEN 'profile' THEN 'personprofile' WHEN 'contact' THEN 'contactmethod'
      WHEN 'membership' THEN 'institutionmembership' WHEN 'company' THEN 'company'
      WHEN 'service_area' THEN 'servicearea' WHEN 'specialty' THEN 'specialty'
      WHEN 'staff' THEN 'staffassignment' WHEN 'policy' THEN 'institution'
      WHEN 'session' THEN NEW.entity_type
      WHEN 'admin' THEN CASE
        WHEN NEW.event_type LIKE 'identity.admin.appointment_%' THEN 'administratorappointment'
        WHEN NEW.event_type LIKE 'identity.admin.duty_%' THEN 'administratordutyperiod'
        ELSE 'user' END
      ELSE 'user' END;
    IF expected<>NEW.entity_type OR (NEW.event_type='identity.session.revoked' AND NEW.entity_type NOT IN ('user','portalsession')) THEN
      RAISE EXCEPTION 'Identity event/entity mismatch' USING ERRCODE='23514';
    END IF;
    allowed:=ARRAY['outcome','reason_code','before_hash','after_hash'];
  END IF;
  IF NEW.event_type LIKE 'security.%' AND NEW.event_type<>'security.access_denied' THEN
    IF NEW.channel NOT IN ('web','api','system') OR NEW.entity_type NOT IN ('system','user') THEN
      RAISE EXCEPTION 'Invalid security event context' USING ERRCODE='23514';
    END IF;
    IF NEW.actor_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM core_user WHERE id=NEW.actor_id) THEN
      RAISE EXCEPTION 'Unknown security actor' USING ERRCODE='23503';
    END IF;
  END IF;

  IF NEW.event_type LIKE 'registry.%' THEN
    allowed:=ARRAY['outcome','reason_code','before_hash','after_hash','file_hash','plan_hash','created','updated','unchanged'];
  END IF;

  IF NEW.event_type LIKE 'ticket.%' THEN
    allowed:=ARRAY['outcome','reason_code','file_hash','created'];
  END IF;
  IF NEW.event_type='ticket.exported' THEN allowed:=allowed || ARRAY['filters','cycles','transitions']; END IF;

  IF NEW.event_type LIKE 'document.%' OR NEW.event_type='file.scan_completed' THEN
    allowed:=ARRAY['outcome','reason_code','before_hash','after_hash','file_hash','plan_hash','created','cycles','transitions'];
  END IF;
  FOR pair IN SELECT * FROM jsonb_each_text(NEW.metadata) LOOP
    value := NEW.metadata -> pair.key;
    IF NOT pair.key = ANY(allowed) THEN RAISE EXCEPTION 'Unapproved metadata key' USING ERRCODE='23514'; END IF;
    IF NOT (
      (pair.key IN ('cycles','transitions') AND jsonb_typeof(value)='number' AND pair.value ~ '^[0-9]{1,6}$' AND pair.value::integer BETWEEN 0 AND 100000) OR
      (pair.key='filters' AND jsonb_typeof(value)='object' AND value<>'{}'::jsonb) OR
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
  IF NEW.metadata ? 'filters' THEN
    FOR filter_pair IN SELECT * FROM jsonb_each(NEW.metadata->'filters') LOOP
      IF NOT (CASE filter_pair.key
        WHEN 'has_rebounds' THEN jsonb_typeof(filter_pair.value)='boolean'
        ELSE jsonb_typeof(filter_pair.value)='string' AND (filter_pair.value #>> '{}') ~ CASE
          WHEN filter_pair.key IN ('area','floor','office') THEN '^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$'
          WHEN filter_pair.key='folio_hash' THEN '^[0-9a-f]{64}$'
          WHEN filter_pair.key='state' THEN '^(OPEN|IN_PROGRESS|RESOLVED|CLOSED|CANCELLED)$'
          WHEN filter_pair.key='priority' THEN '^(LOW|NORMAL|HIGH|CRITICAL)$'
          WHEN filter_pair.key='close_type' THEN '^(MANUAL_ACCEPTANCE|AUTO_TIMEOUT)$'
          WHEN filter_pair.key='date_mode' THEN '^(created|last_transition|closed|any_transition)$'
          WHEN filter_pair.key IN ('date_from','date_to') THEN '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
          ELSE '(?!)' END END) THEN
        RAISE EXCEPTION 'Unapproved export filter' USING ERRCODE='23514';
      END IF;
    END LOOP;
  END IF;
  RETURN NEW;
END;
$$;



CREATE FUNCTION document_audit_context() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE owner_id uuid; target text;
BEGIN
  IF NEW.event_type NOT LIKE 'document.%' AND NEW.event_type<>'file.scan_completed' THEN RETURN NEW; END IF;
  IF NEW.actor_id IS NULL OR NEW.institution_id IS NULL OR NEW.entity_id IS NULL OR NEW.channel NOT IN ('web','api','system') OR
    NOT EXISTS(SELECT 1 FROM identity_institutionmembership WHERE user_id=NEW.actor_id AND institution_id=NEW.institution_id) THEN
    RAISE EXCEPTION 'Document audit requires actor and institution' USING ERRCODE='23514';
  END IF;
  IF NEW.entity_type='filescanresult' AND NEW.event_type='file.scan_completed' THEN target:='file_security_filescanresult';
  ELSIF NEW.entity_type IN ('documentcategory','documentcategorypolicy','document','documentdraft','documentdraftrevision','documentfile','documentapproval','documentversion','documentaudience','documentreadingrequirement','documentlifecycleevent','documentrestriction','documentaccessevent','documentacknowledgement','documentsearchprojection') AND NEW.event_type LIKE 'document.%' THEN target:='documents_'||NEW.entity_type;
  ELSE RAISE EXCEPTION 'Document audit entity mismatch' USING ERRCODE='23514'; END IF;
  EXECUTE format('SELECT institution_id FROM %I WHERE id=$1',target) INTO owner_id USING NEW.entity_id;
  IF owner_id IS DISTINCT FROM NEW.institution_id THEN RAISE EXCEPTION 'Document audit outside institution' USING ERRCODE='23514'; END IF;
  IF NEW.event_type IN ('document.published','document.superseded','document.revoked','document.restricted','document.exported','document.search_rebuilt') AND NEW.entity_type<>'documentversion' OR
     NEW.event_type IN ('document.accessed','document.downloaded') AND NEW.entity_type<>'documentaccessevent' OR
     NEW.event_type='document.acknowledged' AND NEW.entity_type<>'documentacknowledgement' THEN
    RAISE EXCEPTION 'Document event/entity mismatch' USING ERRCODE='23514';
  END IF;
  RETURN NEW;
END; $$;
CREATE TRIGGER document_audit_context BEFORE INSERT ON audit_auditevent FOR EACH ROW EXECUTE FUNCTION document_audit_context();

"""

class Migration(migrations.Migration):
    dependencies = [("audit", "0014_remove_auditevent_audit_event_type_allowed_and_more"), ("documents", "0003_document_guards")]
    operations = [migrations.RunSQL(SQL)]
