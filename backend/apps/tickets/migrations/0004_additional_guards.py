"""Supplemental direct SQL invariants; no historical migration is changed."""

import importlib

from django.db import migrations

foundation = importlib.import_module("apps.tickets.migrations.0002_database_guards")
SQL = foundation.SQL.split("CREATE FUNCTION ticket_consistency()")[0].replace(
    "CREATE FUNCTION ticket_guard()", "CREATE OR REPLACE FUNCTION ticket_guard()", 1
)
EXTRA = r"""
  IF TG_TABLE_NAME='tickets_ticketpolicy' THEN
    IF NEW.folio_prefix !~ '^[A-Z0-9-]{1,12}$' OR NEW.reminder_hours NOT BETWEEN 1 AND 720 OR NEW.recurrence_threshold NOT BETWEEN 1 AND 100 OR NEW.attachment_total_bytes NOT BETWEEN 1024 AND 1073741824 THEN RAISE EXCEPTION 'Invalid ticket policy' USING ERRCODE='23514'; END IF;
  ELSIF TG_TABLE_NAME='tickets_ticketassignment' AND TG_OP='UPDATE' THEN
    IF data-ARRAY['updated_at','ends_at'] IS DISTINCT FROM prior-ARRAY['updated_at','ends_at'] THEN RAISE EXCEPTION 'Assignment facts are immutable' USING ERRCODE='23514'; END IF;
  ELSIF TG_TABLE_NAME='tickets_ticketinformationrequest' THEN
    IF NOT EXISTS(SELECT 1 FROM tickets_ticketentry WHERE id=NEW.question_id AND ticket_id=NEW.ticket_id AND cycle_id=NEW.cycle_id AND kind='INFORMATION_REQUEST' AND visibility='REQUESTER_VISIBLE') OR (NEW.response_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM tickets_ticketentry WHERE id=NEW.response_id AND ticket_id=NEW.ticket_id AND cycle_id=NEW.cycle_id AND kind='INFORMATION_RESPONSE' AND visibility='REQUESTER_VISIBLE')) OR (NEW.closed_at IS NULL)<>(NEW.closed_by_id IS NULL) THEN RAISE EXCEPTION 'Invalid information request links' USING ERRCODE='23514'; END IF;
    IF TG_OP='UPDATE' AND prior->'closed_at'<>'null'::jsonb AND data-'updated_at' IS DISTINCT FROM prior-'updated_at' THEN RAISE EXCEPTION 'Completed information request is immutable' USING ERRCODE='23514'; END IF;
  ELSIF TG_TABLE_NAME='tickets_stagedattachment' THEN
    IF NEW.original_bytes>10485760 OR NEW.sanitized_bytes>10485760 OR NEW.expires_at<=NEW.created_at OR (NEW.consumed_at IS NOT NULL AND (NEW.consumed_at<NEW.created_at OR NEW.consumed_at>=NEW.expires_at)) THEN RAISE EXCEPTION 'Invalid upload size or consumption window' USING ERRCODE='23514'; END IF;
  ELSIF TG_TABLE_NAME='tickets_ticketattachment' THEN
    IF (NEW.restricted_at IS NULL)<>(NEW.restricted_by_id IS NULL) OR (NEW.restricted_at IS NOT NULL AND length(NEW.restriction_reason)=0) OR (NEW.restricted_at IS NULL AND NEW.restriction_reason<>'') THEN RAISE EXCEPTION 'Invalid attachment restriction' USING ERRCODE='23514'; END IF;
    IF TG_OP='INSERT' AND (NEW.restricted_at IS NOT NULL OR NOT EXISTS(SELECT 1 FROM tickets_stagedattachment WHERE id=NEW.upload_id AND consumed_at=NEW.published_at AND consumed_at<expires_at)) THEN RAISE EXCEPTION 'Invalid publication fact' USING ERRCODE='23514'; END IF;
    IF TG_OP='UPDATE' AND (data-ARRAY['updated_at','restricted_at','restricted_by_id','restriction_reason'] IS DISTINCT FROM prior-ARRAY['updated_at','restricted_at','restricted_by_id','restriction_reason'] OR (prior->'restricted_at'<>'null'::jsonb AND data-'updated_at' IS DISTINCT FROM prior-'updated_at')) THEN RAISE EXCEPTION 'Attachment facts are immutable' USING ERRCODE='23514'; END IF;
  ELSIF TG_TABLE_NAME='tickets_ticketrelation' THEN
    IF NEW.kind='RELATED_TO' AND EXISTS(SELECT 1 FROM tickets_ticketrelation WHERE source_id=NEW.target_id AND target_id=NEW.source_id AND kind=NEW.kind) THEN RAISE EXCEPTION 'Symmetric relation already exists' USING ERRCODE='23514'; END IF;
    IF NEW.kind='DUPLICATE_OF' AND EXISTS(WITH RECURSIVE chain(id) AS (SELECT NEW.target_id UNION SELECT r.target_id FROM tickets_ticketrelation r JOIN chain c ON r.source_id=c.id WHERE r.kind='DUPLICATE_OF') SELECT 1 FROM chain WHERE id=NEW.source_id) THEN RAISE EXCEPTION 'Duplicate relation cycle' USING ERRCODE='23514'; END IF;
  END IF;
"""
SQL = SQL.replace("  RETURN NEW;", EXTRA + "  RETURN NEW;", 1)


class Migration(migrations.Migration):
    dependencies = [("tickets", "0003_explicit_permissions")]
    operations = [migrations.RunSQL(SQL)]
