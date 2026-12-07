from django.db import migrations


SQL = r"""
CREATE FUNCTION ticket_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE data jsonb; prior jsonb; owner uuid; parent uuid; identifier uuid; key text;
  reference text; table_name text; expected uuid; immutable text[];
BEGIN
  IF TG_OP IN ('DELETE','TRUNCATE') THEN RAISE EXCEPTION 'Ticket history cannot be removed' USING ERRCODE='42501'; END IF;
  data:=to_jsonb(NEW); owner:=(data->>'institution_id')::uuid;
  PERFORM identity_lock_institution(owner);
  IF NOT EXISTS (SELECT 1 FROM real_estate_institution WHERE id=owner) THEN RAISE EXCEPTION 'Invalid ticket institution' USING ERRCODE='23514'; END IF;
  IF TG_OP='UPDATE' THEN
    prior:=to_jsonb(OLD);
    IF TG_TABLE_NAME IN ('tickets_tickettransition','tickets_ticketentry','tickets_ticketrelation','tickets_ticketnotification') THEN
      RAISE EXCEPTION 'Business events are append-only' USING ERRCODE='42501';
    END IF;
    immutable:=ARRAY['id','created_at','institution_id','ticket_id','cycle_id','creator_id','requester_id','represented_entity_id','representation_id','mandate_id','request_key','request_hash','folio','folio_year','folio_number','title','description','requested_area_id','initial_priority','location_kind','office_id','floor_id','building_id','location_snapshot','authorization_snapshot','opened_at','number','previous_id','started_at','initial_area_id','rebound_reason','rebound_actor_id','actor_id','assigned_by_id','membership_id','starts_at','question_id','expires_at','entry_id','upload_id','visibility','original_name','media_type','original_bytes','sanitized_bytes','original_hash','sanitized_hash','validation_state','published_at','person_id','granted_by_id'];
    FOREACH key IN ARRAY immutable LOOP
      IF data ? key AND data->key IS DISTINCT FROM prior->key THEN RAISE EXCEPTION 'Permanent ticket field changed' USING ERRCODE='23514'; END IF;
    END LOOP;
    FOREACH key IN ARRAY ARRAY['in_progress_at','resolved_at','close_deadline','closed_at','cancelled_at','ended_at','ends_at','consumed_at','response_id','restricted_at','restricted_by_id'] LOOP
      IF TG_TABLE_NAME='tickets_serviceticket' AND key='close_deadline' THEN CONTINUE; END IF;
      IF data ? key AND prior->key <> 'null'::jsonb AND data->key IS DISTINCT FROM prior->key THEN RAISE EXCEPTION 'Completed ticket fact changed' USING ERRCODE='23514'; END IF;
    END LOOP;
    IF TG_TABLE_NAME='tickets_ticketcycle' AND prior->>'result'<>'ACTIVE' AND data-'updated_at' IS DISTINCT FROM prior-'updated_at' THEN RAISE EXCEPTION 'Completed cycle is immutable' USING ERRCODE='23514'; END IF;
    IF TG_TABLE_NAME='tickets_ticketassignment' AND prior->'ends_at'<>'null'::jsonb AND data-'updated_at' IS DISTINCT FROM prior-'updated_at' THEN RAISE EXCEPTION 'Completed assignment is immutable' USING ERRCODE='23514'; END IF;
    IF TG_TABLE_NAME='tickets_ticketsequence' AND ((data->>'year')::int<>(prior->>'year')::int OR (data->>'last_number')::bigint<=(prior->>'last_number')::bigint) THEN RAISE EXCEPTION 'Sequence cannot be reused' USING ERRCODE='23514'; END IF;
    IF TG_TABLE_NAME='tickets_serviceticket' AND ((data->>'version')::int<>(prior->>'version')::int+1 OR prior->>'state' IN ('CLOSED','CANCELLED')) THEN RAISE EXCEPTION 'Invalid ticket version or terminal mutation' USING ERRCODE='23514'; END IF;
    IF TG_TABLE_NAME='tickets_ticketmandate' AND (data->'powers' IS DISTINCT FROM prior->'powers' OR data->'reason' IS DISTINCT FROM prior->'reason' OR (prior->>'is_active'='false' AND data->>'is_active'='true')) THEN RAISE EXCEPTION 'Mandates require a new explicit authorization' USING ERRCODE='23514'; END IF;
  END IF;
  -- Foreign relationships cannot cross institutions, even through direct SQL.
  FOR key,table_name IN SELECT * FROM (VALUES
    ('ticket_id','tickets_serviceticket'),('source_id','tickets_serviceticket'),('target_id','tickets_serviceticket'),
    ('cycle_id','tickets_ticketcycle'),('previous_id','tickets_ticketcycle'),('entry_id','tickets_ticketentry'),
    ('question_id','tickets_ticketentry'),('response_id','tickets_ticketentry'),('upload_id','tickets_stagedattachment'),
    ('mandate_id','tickets_ticketmandate'),('representation_id','registry_legalrepresentation'),
    ('person_id','registry_personrecord'),('requester_id','registry_personrecord'),('represented_entity_id','registry_legalentity'),
    ('area_id','identity_servicearea'),('initial_area_id','identity_servicearea'),('final_area_id','identity_servicearea'),('requested_area_id','identity_servicearea'),('membership_id','identity_institutionmembership')
  ) fields(k,t) LOOP
    IF data ? key AND data->key<>'null'::jsonb THEN
      identifier:=(data->>key)::uuid;expected:=NULL;
      EXECUTE format('SELECT institution_id FROM %I WHERE id=$1',table_name) INTO expected USING identifier;
      IF expected IS DISTINCT FROM owner THEN RAISE EXCEPTION 'Ticket reference outside institution' USING ERRCODE='23514'; END IF;
      IF data ? 'ticket_id' AND key IN ('cycle_id','entry_id','question_id','response_id','upload_id','previous_id') THEN
        EXECUTE format('SELECT ticket_id FROM %I WHERE id=$1',table_name) INTO parent USING identifier;
        IF parent IS DISTINCT FROM (data->>'ticket_id')::uuid THEN RAISE EXCEPTION 'Reference belongs to another ticket' USING ERRCODE='23514'; END IF;
      END IF;
    END IF;
  END LOOP;
  FOREACH key IN ARRAY ARRAY['creator_id','actor_id','assigned_by_id','rebound_actor_id','granted_by_id','closed_by_id','restricted_by_id'] LOOP
    IF data ? key AND data->key<>'null'::jsonb AND NOT EXISTS(SELECT 1 FROM identity_institutionmembership WHERE user_id=(data->>key)::uuid AND institution_id=owner) THEN RAISE EXCEPTION 'Ticket actor outside institution' USING ERRCODE='23514'; END IF;
  END LOOP;
  IF data ? 'office_id' AND data->'office_id'<>'null'::jsonb THEN
    SELECT c.institution_id INTO expected FROM real_estate_office o JOIN real_estate_building b ON b.id=o.building_id JOIN real_estate_campus c ON c.id=b.campus_id WHERE o.id=(data->>'office_id')::uuid;
    IF expected IS DISTINCT FROM owner THEN RAISE EXCEPTION 'Office outside ticket institution' USING ERRCODE='23514'; END IF;
  END IF;
  IF TG_TABLE_NAME='tickets_serviceticket' THEN
    IF NEW.building_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM real_estate_building b JOIN real_estate_campus c ON c.id=b.campus_id WHERE b.id=NEW.building_id AND c.institution_id=owner) THEN RAISE EXCEPTION 'Invalid ticket building' USING ERRCODE='23514'; END IF;
    IF NEW.floor_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM real_estate_floor WHERE id=NEW.floor_id AND building_id=NEW.building_id) THEN RAISE EXCEPTION 'Invalid ticket floor' USING ERRCODE='23514'; END IF;
    IF NEW.office_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM real_estate_office WHERE id=NEW.office_id AND building_id=NEW.building_id AND floor_id=NEW.floor_id) THEN RAISE EXCEPTION 'Invalid ticket office hierarchy' USING ERRCODE='23514'; END IF;
    IF (NEW.location_kind='OFFICE')<>(NEW.office_id IS NOT NULL) OR (NEW.location_kind='FLOOR' AND NEW.floor_id IS NULL) OR (NEW.location_kind IN ('BUILDING','COMMON') AND NEW.building_id IS NULL) OR (NEW.location_kind='GENERAL' AND (NEW.building_id IS NOT NULL OR NEW.floor_id IS NOT NULL)) THEN RAISE EXCEPTION 'Invalid location shape' USING ERRCODE='23514'; END IF;
    IF NEW.representation_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM registry_legalrepresentation WHERE id=NEW.representation_id AND legal_entity_id=NEW.represented_entity_id) THEN RAISE EXCEPTION 'Invalid represented entity' USING ERRCODE='23514'; END IF;
    IF NEW.mandate_id IS NOT NULL AND (NEW.representation_id IS NOT NULL OR NOT EXISTS(SELECT 1 FROM tickets_ticketmandate WHERE id=NEW.mandate_id AND person_id=NEW.requester_id)) THEN RAISE EXCEPTION 'Invalid personal mandate' USING ERRCODE='23514'; END IF;
    IF TG_OP='INSERT' AND (NEW.state<>'OPEN' OR NEW.current_cycle_number<>0 OR NEW.transition_sequence<>1 OR NEW.version<>1) THEN RAISE EXCEPTION 'Ticket must begin open' USING ERRCODE='23514'; END IF;
  ELSIF TG_TABLE_NAME='tickets_ticketassignment' AND TG_OP='INSERT' THEN
    IF NOT EXISTS(SELECT 1 FROM identity_staffassignment s JOIN identity_institutionmembership m ON m.id=s.membership_id JOIN identity_company c ON c.id=s.company_id WHERE s.membership_id=NEW.membership_id AND s.service_area_id=NEW.area_id AND s.is_active AND s.starts_at<=NEW.starts_at AND (s.ends_at IS NULL OR NEW.starts_at<s.ends_at) AND m.is_active AND m.starts_at<=NEW.starts_at AND (m.ends_at IS NULL OR NEW.starts_at<m.ends_at) AND c.is_active) THEN RAISE EXCEPTION 'Assignee outside current area' USING ERRCODE='23514'; END IF;
    IF NOT EXISTS(SELECT 1 FROM tickets_serviceticket WHERE id=NEW.ticket_id AND area_id=NEW.area_id AND state IN ('OPEN','IN_PROGRESS')) THEN RAISE EXCEPTION 'Assignment outside operative area' USING ERRCODE='23514'; END IF;
  ELSIF TG_TABLE_NAME='tickets_ticketentry' THEN
    IF length(NEW.text)<1 OR length(NEW.text)>8000 OR (NEW.kind='INTERNAL_NOTE' AND NEW.visibility<>'INTERNAL') OR (NEW.actor_id IS NULL AND NEW.kind<>'CLOSURE') THEN RAISE EXCEPTION 'Invalid private log entry' USING ERRCODE='23514'; END IF;
  ELSIF TG_TABLE_NAME='tickets_ticketattachment' THEN
    IF NOT EXISTS(SELECT 1 FROM tickets_stagedattachment s JOIN tickets_ticketentry e ON e.id=NEW.entry_id WHERE s.id=NEW.upload_id AND s.ticket_id=NEW.ticket_id AND s.cycle_id=NEW.cycle_id AND s.actor_id=NEW.actor_id AND s.visibility=NEW.visibility AND s.consumed_at IS NOT NULL AND e.cycle_id=NEW.cycle_id AND e.visibility=NEW.visibility AND s.validation_state IN ('SYNTHETIC_ONLY','SCANNED')) THEN RAISE EXCEPTION 'Attachment is not a consumed valid upload' USING ERRCODE='23514'; END IF;
  ELSIF TG_TABLE_NAME='tickets_stagedattachment' THEN
    IF NEW.visibility NOT IN ('REQUESTER_VISIBLE','INTERNAL') OR NEW.validation_state NOT IN ('SYNTHETIC_ONLY','SCANNED') OR NEW.media_type NOT IN ('image/jpeg','image/png','image/webp','application/pdf') OR NEW.original_bytes<1 OR NEW.sanitized_bytes<1 OR NEW.original_hash !~ '^[0-9a-f]{64}$' OR NEW.sanitized_hash !~ '^[0-9a-f]{64}$' THEN RAISE EXCEPTION 'Invalid staged attachment' USING ERRCODE='23514'; END IF;
  ELSIF TG_TABLE_NAME='tickets_ticketmandate' THEN
    IF jsonb_typeof(NEW.powers)<>'array' OR jsonb_array_length(NEW.powers)=0 OR EXISTS(SELECT 1 FROM jsonb_array_elements_text(NEW.powers) p WHERE p NOT IN ('TICKET_CREATE','TICKET_RESPOND','TICKET_REBOUND','TICKET_ACCEPT','TICKET_CANCEL')) OR EXISTS(SELECT 1 FROM identity_institutionmembership WHERE id=NEW.membership_id AND user_id=NEW.granted_by_id) THEN RAISE EXCEPTION 'Invalid or self-issued personal mandate' USING ERRCODE='23514'; END IF;
  END IF;
  RETURN NEW;
END;
$$;

CREATE FUNCTION ticket_consistency() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE data jsonb; identifier uuid; t tickets_serviceticket%ROWTYPE; c tickets_ticketcycle%ROWTYPE;
  e tickets_tickettransition%ROWTYPE; old_event tickets_tickettransition%ROWTYPE; count_items integer; active_count integer;
BEGIN
  data:=to_jsonb(NEW); identifier:=CASE WHEN TG_TABLE_NAME='tickets_serviceticket' THEN NEW.id ELSE (data->>'ticket_id')::uuid END;
  SELECT * INTO t FROM tickets_serviceticket WHERE id=identifier;
  IF NOT FOUND THEN RETURN NEW; END IF;
  SELECT * INTO c FROM tickets_ticketcycle WHERE ticket_id=t.id AND number=t.current_cycle_number;
  IF NOT FOUND THEN RAISE EXCEPTION 'Ticket has no current cycle' USING ERRCODE='23514'; END IF;
  SELECT count(*),count(*) FILTER(WHERE result='ACTIVE') INTO count_items,active_count FROM tickets_ticketcycle WHERE ticket_id=t.id;
  IF count_items<>t.current_cycle_number+1 OR (t.state IN ('OPEN','IN_PROGRESS','RESOLVED') AND active_count<>1) OR (t.state IN ('CLOSED','CANCELLED') AND active_count<>0) THEN RAISE EXCEPTION 'Invalid operative cycle count' USING ERRCODE='23514'; END IF;
  IF EXISTS(SELECT 1 FROM tickets_ticketcycle a LEFT JOIN tickets_ticketcycle b ON b.id=a.previous_id WHERE a.ticket_id=t.id AND ((a.number=0 AND a.previous_id IS NOT NULL) OR (a.number>0 AND (b.id IS NULL OR b.ticket_id<>t.id OR b.number<>a.number-1 OR b.result<>'REBOUNCED' OR a.started_at<>b.ended_at)) OR a.started_at>coalesce(a.in_progress_at,a.started_at) OR coalesce(a.in_progress_at,a.started_at)>coalesce(a.resolved_at,a.ended_at,a.in_progress_at,a.started_at) OR a.resolved_at>coalesce(a.ended_at,a.resolved_at) OR (a.closed_at IS NOT NULL AND a.result<>'CLOSED') OR (a.cancelled_at IS NOT NULL AND a.result<>'CANCELLED'))) THEN RAISE EXCEPTION 'Invalid cycle chronology' USING ERRCODE='23514'; END IF;
  IF (t.state='OPEN' AND c.in_progress_at IS NOT NULL) OR (t.state='IN_PROGRESS' AND (c.in_progress_at IS NULL OR c.resolved_at IS NOT NULL)) OR (t.state='RESOLVED' AND (c.resolved_at IS NULL OR c.close_deadline IS DISTINCT FROM t.close_deadline)) OR (t.state='CLOSED' AND (c.result<>'CLOSED' OR c.closed_at IS DISTINCT FROM t.closed_at OR c.close_type<>t.close_type)) OR (t.state='CANCELLED' AND (c.result<>'CANCELLED' OR c.cancelled_at IS DISTINCT FROM t.cancelled_at)) THEN RAISE EXCEPTION 'Materialized state differs from cycle' USING ERRCODE='23514'; END IF;
  IF (t.state IN ('OPEN','IN_PROGRESS','CANCELLED') AND t.close_deadline IS NOT NULL) OR (t.state<>'CLOSED' AND (t.closed_at IS NOT NULL OR t.close_type<>'')) OR (t.state<>'CANCELLED' AND t.cancelled_at IS NOT NULL) THEN RAISE EXCEPTION 'Inconsistent terminal timestamps' USING ERRCODE='23514'; END IF;
  SELECT count(*) INTO count_items FROM tickets_tickettransition WHERE ticket_id=t.id;
  SELECT * INTO e FROM tickets_tickettransition WHERE ticket_id=t.id ORDER BY sequence DESC LIMIT 1;
  IF count_items<>t.transition_sequence OR e.sequence<>t.transition_sequence OR e.after_state<>t.state OR e.occurred_at<>t.last_transition_at OR e.cycle_id<>c.id THEN RAISE EXCEPTION 'Materialized state differs from transition history' USING ERRCODE='23514'; END IF;
  FOR e IN SELECT * FROM tickets_tickettransition WHERE ticket_id=t.id ORDER BY sequence LOOP
    SELECT * INTO c FROM tickets_ticketcycle WHERE id=e.cycle_id;
    IF e.sequence=1 THEN
      IF e.kind<>'CREATED' OR e.before_state<>'' OR e.after_state<>'OPEN' OR c.number<>0 OR e.occurred_at<>t.opened_at THEN RAISE EXCEPTION 'Invalid initial transition' USING ERRCODE='23514'; END IF;
    ELSE
      SELECT * INTO old_event FROM tickets_tickettransition WHERE ticket_id=t.id AND sequence=e.sequence-1;
      IF NOT FOUND OR e.before_state<>old_event.after_state OR e.occurred_at<old_event.occurred_at THEN RAISE EXCEPTION 'Broken transition chain' USING ERRCODE='23514'; END IF;
      IF NOT ((e.kind='CLAIMED' AND e.before_state='OPEN' AND e.after_state='IN_PROGRESS') OR (e.kind='RESOLVED' AND e.before_state='IN_PROGRESS' AND e.after_state='RESOLVED') OR (e.kind='REBOUNDED' AND e.before_state='RESOLVED' AND e.after_state='IN_PROGRESS') OR (e.kind IN ('MANUAL_ACCEPTANCE','AUTO_TIMEOUT') AND e.before_state='RESOLVED' AND e.after_state='CLOSED') OR (e.kind='CANCELLED' AND e.before_state IN ('OPEN','IN_PROGRESS','RESOLVED') AND e.after_state='CANCELLED')) THEN RAISE EXCEPTION 'Forbidden state transition' USING ERRCODE='23514'; END IF;
      IF e.kind='REBOUNDED' THEN
        IF c.previous_id IS DISTINCT FROM old_event.cycle_id OR c.started_at<>e.occurred_at OR e.occurred_at>=(SELECT close_deadline FROM tickets_ticketcycle WHERE id=old_event.cycle_id) THEN RAISE EXCEPTION 'Invalid rebound deadline or cycle' USING ERRCODE='23514'; END IF;
      ELSIF e.cycle_id<>old_event.cycle_id THEN RAISE EXCEPTION 'Transition moved between cycles' USING ERRCODE='23514'; END IF;
      IF e.kind='MANUAL_ACCEPTANCE' AND e.occurred_at>=c.close_deadline OR e.kind='AUTO_TIMEOUT' AND e.occurred_at<c.close_deadline THEN RAISE EXCEPTION 'Invalid closure boundary' USING ERRCODE='23514'; END IF;
    END IF;
  END LOOP;
  IF EXISTS(SELECT 1 FROM tickets_ticketcycle WHERE ticket_id=t.id AND resolved_at IS NOT NULL AND (close_deadline IS NULL OR close_deadline IS DISTINCT FROM (((resolved_at AT TIME ZONE 'America/Mexico_City')+INTERVAL '5 days') AT TIME ZONE 'America/Mexico_City'))) THEN RAISE EXCEPTION 'Invalid calendar deadline' USING ERRCODE='23514'; END IF;
  RETURN NEW;
END;
$$;

CREATE FUNCTION ticket_area_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF OLD.is_active AND NOT NEW.is_active AND EXISTS(SELECT 1 FROM tickets_serviceticket WHERE area_id=NEW.id AND state NOT IN ('CLOSED','CANCELLED')) THEN RAISE EXCEPTION 'Active tickets require an area transfer before deactivation' USING ERRCODE='23514'; END IF;
  RETURN NEW;
END;
$$;
CREATE TRIGGER ticket_area_guard BEFORE UPDATE ON identity_servicearea FOR EACH ROW EXECUTE FUNCTION ticket_area_guard();
"""

TABLES = ["serviceticket", "ticketcycle", "tickettransition", "ticketassignment", "ticketentry", "ticketinformationrequest", "ticketrelation", "ticketnotification", "ticketpolicy", "ticketsequence", "ticketmandate", "stagedattachment", "ticketattachment"]
for table in TABLES:
    SQL += f"\nCREATE TRIGGER ticket_guard BEFORE INSERT OR UPDATE OR DELETE ON tickets_{table} FOR EACH ROW EXECUTE FUNCTION ticket_guard();\nCREATE TRIGGER ticket_no_truncate BEFORE TRUNCATE ON tickets_{table} FOR EACH STATEMENT EXECUTE FUNCTION ticket_guard();\n"
for table in ["serviceticket", "ticketcycle", "tickettransition"]:
    SQL += f"\nCREATE CONSTRAINT TRIGGER ticket_consistency AFTER INSERT OR UPDATE ON tickets_{table} DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION ticket_consistency();\n"


class Migration(migrations.Migration):
    dependencies = [("tickets", "0001_initial"), ("identity", "0012_servicearea_sort_order")]
    operations = [migrations.RunSQL(SQL)]
