from django.db import migrations

SQL = r"""
CREATE FUNCTION document_guard() RETURNS trigger LANGUAGE plpgsql AS $$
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
      OLD.consumed_at IS NOT NULL OR NEW.consumed_at IS NULL OR NEW.validation_state<>'ACCEPTED') THEN
      RAISE EXCEPTION 'File metadata immutable and consumption single-use' USING ERRCODE='23514';
    END IF;
    IF TG_TABLE_NAME='documents_documentdraft' AND (
      (body-ARRAY['revision_number','state','scheduled_at','scheduled_by_id','updated_at'])<>(old_body-ARRAY['revision_number','state','scheduled_at','scheduled_by_id','updated_at']) OR
      OLD.state IN ('PUBLISHED','DISCARDED') OR NEW.revision_number<OLD.revision_number OR NEW.revision_number>OLD.revision_number+1) THEN
      RAISE EXCEPTION 'Draft transition invalid' USING ERRCODE='23514';
    END IF;
    IF TG_TABLE_NAME='documents_documentcategory' AND NEW.code<>OLD.code THEN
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

CREATE FUNCTION document_consistency() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE v documents_documentversion; r documents_documentdraftrevision; d documents_documentdraft;
DECLARE p documents_documentcategorypolicy; a documents_documentapproval; previous_number integer;
DECLARE file_count integer;
BEGIN
  IF TG_TABLE_NAME='documents_documentversion' THEN
    SELECT * INTO v FROM documents_documentversion WHERE id=NEW.id;
    SELECT * INTO r FROM documents_documentdraftrevision WHERE id=v.revision_id;
    SELECT * INTO d FROM documents_documentdraft WHERE id=r.draft_id;
    SELECT * INTO p FROM documents_documentcategorypolicy WHERE id=v.policy_id;
    IF v.document_id<>d.document_id OR v.policy_id<>r.policy_id OR
       v.title IS DISTINCT FROM r.payload->>'title' OR v.description IS DISTINCT FROM r.payload->>'description' OR
       NOT EXISTS(SELECT 1 FROM documents_documentcategory c JOIN documents_document doc ON doc.category_id=c.id WHERE doc.id=v.document_id AND c.id=p.category_id) THEN
      RAISE EXCEPTION 'Version differs from approved revision' USING ERRCODE='23514';
    END IF;
    IF v.previous_id IS NULL THEN previous_number:=0;
    ELSE SELECT number INTO previous_number FROM documents_documentversion WHERE id=v.previous_id AND document_id=v.document_id AND valid_from<=v.valid_from; END IF;
    IF previous_number IS NULL OR v.number<>previous_number+1 THEN
      RAISE EXCEPTION 'Invalid permanent version sequence' USING ERRCODE='23514';
    END IF;
    IF (p.configuration->>'approval_required')::boolean THEN
      SELECT * INTO a FROM documents_documentapproval WHERE id=v.approval_id AND revision_id=r.id AND content_hash=r.content_hash;
      IF NOT FOUND OR (p.configuration->>'separation_required')::boolean AND a.approver_id IN (v.publisher_id,d.preparer_id,r.actor_id,a.submitter_id) THEN
        RAISE EXCEPTION 'Publication approval invalid' USING ERRCODE='23514';
      END IF;
    END IF;
    SELECT count(*) INTO file_count FROM documents_documentversionfile WHERE version_id=v.id;
    IF file_count NOT BETWEEN 1 AND 5 OR file_count<>jsonb_array_length(r.payload->'file_ids') OR NOT EXISTS (
      SELECT 1 FROM documents_documentaudience WHERE version_id=v.id AND groups=r.payload->'audience'
    ) OR NOT EXISTS (
      SELECT 1 FROM documents_documentreadingrequirement WHERE version_id=v.id AND track=(r.payload->>'track')::boolean AND acknowledge=(r.payload->>'acknowledge')::boolean
    ) OR NOT EXISTS(SELECT 1 FROM audit_auditevent WHERE event_type='document.published' AND entity_id=v.id AND institution_id=v.institution_id AND actor_id=v.publisher_id) THEN
      RAISE EXCEPTION 'Publication lacks complete files audience reading or audit' USING ERRCODE='23514';
    END IF;
  ELSIF TG_TABLE_NAME='documents_documentversionfile' THEN
    IF NOT EXISTS (
      SELECT 1 FROM documents_documentfile f JOIN file_security_filescanresult s ON s.id=f.scan_id
      JOIN documents_documentversion v ON v.id=NEW.version_id JOIN documents_documentdraftrevision r ON r.id=v.revision_id
      WHERE f.id=NEW.file_id AND f.draft_id=r.draft_id AND f.consumed_at IS NOT NULL
        AND f.validation_state='ACCEPTED' AND s.result='CLEAN' AND f.content_hash=s.content_hash
        AND f.byte_count=s.byte_count AND r.payload->'file_ids' ? f.id::text
    ) THEN RAISE EXCEPTION 'Unaccepted or unrelated document file' USING ERRCODE='23514'; END IF;
  ELSIF TG_TABLE_NAME='documents_documentacknowledgement' THEN
    IF NOT EXISTS(SELECT 1 FROM documents_documentaccessevent e JOIN documents_documentreadingrequirement r ON r.version_id=e.version_id WHERE e.id=NEW.prior_access_id AND e.actor_id=NEW.actor_id AND e.version_id=NEW.version_id AND r.acknowledge) THEN
      RAISE EXCEPTION 'Acknowledgement requires own prior access to exact version' USING ERRCODE='23514';
    END IF;
  ELSIF TG_TABLE_NAME='documents_documentaccessevent' THEN
    IF NOT EXISTS(SELECT 1 FROM documents_documentversionfile f JOIN documents_documentreadingrequirement r ON r.version_id=f.version_id WHERE f.version_id=NEW.version_id AND f.file_id=NEW.file_id AND r.track) THEN
      RAISE EXCEPTION 'Access requires tracked version file' USING ERRCODE='23514';
    END IF;
  END IF;
  RETURN NEW;
END; $$;

DO $$ DECLARE item record; BEGIN
  FOR item IN SELECT tablename FROM pg_tables WHERE schemaname='public' AND
    (tablename LIKE 'documents\_%' ESCAPE '\' OR tablename='file_security_filescanresult') LOOP
    EXECUTE format('CREATE TRIGGER document_guard BEFORE INSERT OR UPDATE OR DELETE ON %I FOR EACH ROW EXECUTE FUNCTION document_guard()',item.tablename);
    EXECUTE format('CREATE TRIGGER document_no_truncate BEFORE TRUNCATE ON %I FOR EACH STATEMENT EXECUTE FUNCTION document_guard()',item.tablename);
  END LOOP;
END $$;
CREATE CONSTRAINT TRIGGER document_version_complete AFTER INSERT ON documents_documentversion DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION document_consistency();
CREATE CONSTRAINT TRIGGER document_version_file_complete AFTER INSERT ON documents_documentversionfile DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION document_consistency();
CREATE CONSTRAINT TRIGGER document_ack_complete AFTER INSERT ON documents_documentacknowledgement DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION document_consistency();
CREATE CONSTRAINT TRIGGER document_access_complete AFTER INSERT ON documents_documentaccessevent DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION document_consistency();
"""


class Migration(migrations.Migration):
    dependencies = [("documents", "0002_initial"), ("audit", "0014_remove_auditevent_audit_event_type_allowed_and_more")]
    operations = [migrations.RunSQL(SQL)]
