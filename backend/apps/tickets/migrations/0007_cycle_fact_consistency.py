from django.db import migrations

SQL = r"""CREATE OR REPLACE FUNCTION ticket_consistency() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE data jsonb; identifier uuid; t tickets_serviceticket%ROWTYPE; c tickets_ticketcycle%ROWTYPE;
  e tickets_tickettransition%ROWTYPE; old_event tickets_tickettransition%ROWTYPE; count_items integer; active_count integer;
BEGIN
  data:=to_jsonb(NEW); identifier:=CASE WHEN TG_TABLE_NAME='tickets_serviceticket' THEN NEW.id ELSE (data->>'ticket_id')::uuid END;
  SELECT * INTO t FROM tickets_serviceticket WHERE id=identifier;
  IF NOT FOUND THEN RETURN NEW; END IF;
  SELECT * INTO c FROM tickets_ticketcycle WHERE ticket_id=t.id AND number=t.current_cycle_number;
  IF NOT FOUND THEN RAISE EXCEPTION 'Ticket has no current cycle' USING ERRCODE='23514'; END IF;
  IF c.final_area_id IS DISTINCT FROM t.area_id THEN RAISE EXCEPTION 'Cycle area differs from ticket' USING ERRCODE='23514'; END IF;
  IF EXISTS(SELECT 1 FROM tickets_ticketcycle WHERE ticket_id=t.id AND number=0 AND (started_at<>t.opened_at OR initial_area_id<>t.requested_area_id)) THEN RAISE EXCEPTION 'Invalid original cycle facts' USING ERRCODE='23514'; END IF;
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
    IF (e.kind='CLAIMED' AND e.occurred_at IS DISTINCT FROM c.in_progress_at) OR (e.kind='RESOLVED' AND e.occurred_at IS DISTINCT FROM c.resolved_at) OR (e.kind IN ('MANUAL_ACCEPTANCE','AUTO_TIMEOUT') AND e.occurred_at IS DISTINCT FROM c.closed_at) OR (e.kind='CANCELLED' AND e.occurred_at IS DISTINCT FROM c.cancelled_at) THEN RAISE EXCEPTION 'Transition timestamp differs from cycle fact' USING ERRCODE='23514'; END IF;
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

"""

class Migration(migrations.Migration):
    dependencies = [("tickets", "0006_alter_ticketcycle_result_alter_tickettransition_kind")]
    operations = [migrations.RunSQL(SQL)]
