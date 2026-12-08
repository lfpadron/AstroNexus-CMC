from django.db import migrations

SQL = r"""

CREATE OR REPLACE FUNCTION document_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE body jsonb; old_body jsonb; key text; target text; owner_id uuid; actor uuid;
BEGIN
  IF TG_OP IN ('DELETE','TRUNCATE') THEN
    RAISE EXCEPTION 'Document history is retained' USING ERRCODE='42501';
  END IF;
  body:=to_jsonb(NEW);
  PERFORM identity_lock_institution(NEW.institution_id);
  IF TG_OP='UPDATE' THEN
    old_body:=to_jsonb(OLD);
    IF TG_TABLE_NAME NOT IN ('documents_documentcategory','documents_documentdraft','documents_documentfile','documents_documentsearchprojection') THEN
      RAISE EXCEPTION 'Document fact is append-only' USING ERRCODE='42501';
    END IF;
    IF NEW.id<>OLD.id OR NEW.institution_id<>OLD.institution_id OR NEW.created_at<>OLD.created_at THEN
      RAISE EXCEPTION 'Permanent document identity' USING ERRCODE='23514';
    END IF;
    IF TG_TABLE_NAME='documents_documentfile' AND (
      (body-ARRAY['consumed_at','updated_at'])<>(old_body-ARRAY['consumed_at','updated_at']) OR
      (old_body->>'consumed_at') IS NOT NULL OR (body->>'consumed_at') IS NULL OR (body->>'validation_state')<>'ACCEPTED') THEN
      RAISE EXCEPTION 'File metadata immutable and consumption single-use' USING ERRCODE='23514';
    END IF;
    IF TG_TABLE_NAME='documents_documentdraft' AND (
      (body-ARRAY['revision_number','state','scheduled_at','scheduled_by_id','updated_at'])<>(old_body-ARRAY['revision_number','state','scheduled_at','scheduled_by_id','updated_at']) OR
      (old_body->>'state') IN ('PUBLISHED','DISCARDED') OR (body->>'revision_number')::integer<(old_body->>'revision_number')::integer OR (body->>'revision_number')::integer>(old_body->>'revision_number')::integer+1) THEN
      RAISE EXCEPTION 'Draft transition invalid' USING ERRCODE='23514';
    END IF;
    IF TG_TABLE_NAME='documents_documentcategory' AND (body->>'code')<>(old_body->>'code') THEN
      RAISE EXCEPTION 'Permanent category code' USING ERRCODE='23514';
    END IF;
  END IF;
  FOREACH key IN ARRAY ARRAY['actor_id','publisher_id','preparer_id','created_by_id','approver_id','submitter_id','scheduled_by_id','user_id'] LOOP
    actor:=NULLIF(body->>key,'')::uuid;
    IF actor IS NOT NULL AND NOT EXISTS(SELECT 1 FROM identity_institutionmembership WHERE user_id=actor AND institution_id=NEW.institution_id) THEN
      RAISE EXCEPTION 'Document actor outside institution' USING ERRCODE='23514';
    END IF;
  END LOOP;
  FOREACH key IN ARRAY ARRAY['category_id','current_policy_id','policy_id','document_id','draft_id','revision_id','file_id','version_id','previous_id','approval_id','access_id','acknowledgement_id','prior_access_id','scan_id'] LOOP
    IF body->>key IS NULL THEN CONTINUE; END IF;
    target:=CASE key
      WHEN 'category_id' THEN 'documents_documentcategory'
      WHEN 'current_policy_id' THEN 'documents_documentcategorypolicy'
      WHEN 'policy_id' THEN 'documents_documentcategorypolicy'
      WHEN 'document_id' THEN 'documents_document'
      WHEN 'draft_id' THEN 'documents_documentdraft'
      WHEN 'revision_id' THEN 'documents_documentdraftrevision'
      WHEN 'file_id' THEN 'documents_documentfile'
      WHEN 'version_id' THEN 'documents_documentversion'
      WHEN 'previous_id' THEN 'documents_documentversion'
      WHEN 'approval_id' THEN 'documents_documentapproval'
      WHEN 'access_id' THEN 'documents_documentaccessevent'
      WHEN 'prior_access_id' THEN 'documents_documentaccessevent'
      WHEN 'acknowledgement_id' THEN 'documents_documentacknowledgement'
      WHEN 'scan_id' THEN 'file_security_filescanresult' END;
    EXECUTE format('SELECT institution_id FROM %I WHERE id=$1',target) INTO owner_id USING (body->>key)::uuid;
    IF owner_id IS DISTINCT FROM NEW.institution_id THEN
      RAISE EXCEPTION 'Document relation outside institution' USING ERRCODE='23514';
    END IF;
  END LOOP;
  IF body ? 'office_id' AND NOT EXISTS (
    SELECT 1 FROM real_estate_office o JOIN real_estate_building b ON b.id=o.building_id
    JOIN real_estate_campus c ON c.id=b.campus_id WHERE o.id=(body->>'office_id')::uuid AND c.institution_id=NEW.institution_id
  ) THEN RAISE EXCEPTION 'Snapshot office outside institution' USING ERRCODE='23514'; END IF;
  IF body ? 'person_id' AND body->>'person_id' IS NOT NULL AND NOT EXISTS (
    SELECT 1 FROM registry_personrecord p WHERE p.id=(body->>'person_id')::uuid AND p.institution_id=NEW.institution_id
  ) THEN RAISE EXCEPTION 'Recipient person outside institution' USING ERRCODE='23514'; END IF;
  RETURN NEW;
END; $$;


"""

class Migration(migrations.Migration):
    dependencies = [("documents", "0003_document_guards")]
    operations = [migrations.RunSQL(SQL)]
