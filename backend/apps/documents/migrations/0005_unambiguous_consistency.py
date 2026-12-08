from django.db import migrations

SQL = r"""
CREATE OR REPLACE FUNCTION document_consistency() RETURNS trigger LANGUAGE plpgsql AS $$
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
      JOIN documents_documentversion doc_version_ref ON doc_version_ref.id=NEW.version_id JOIN documents_documentdraftrevision doc_revision_ref ON doc_revision_ref.id=doc_version_ref.revision_id
      WHERE f.id=NEW.file_id AND f.draft_id=doc_revision_ref.draft_id AND f.consumed_at IS NOT NULL
        AND f.validation_state='ACCEPTED' AND s.result='CLEAN' AND f.content_hash=s.content_hash
        AND f.byte_count=s.byte_count AND doc_revision_ref.payload->'file_ids' ? f.id::text
    ) THEN RAISE EXCEPTION 'Unaccepted or unrelated document file' USING ERRCODE='23514'; END IF;
  ELSIF TG_TABLE_NAME='documents_documentacknowledgement' THEN
    IF NOT EXISTS(SELECT 1 FROM documents_documentaccessevent e JOIN documents_documentreadingrequirement read_req ON read_req.version_id=e.version_id WHERE e.id=NEW.prior_access_id AND e.actor_id=NEW.actor_id AND e.version_id=NEW.version_id AND read_req.acknowledge) THEN
      RAISE EXCEPTION 'Acknowledgement requires own prior access to exact version' USING ERRCODE='23514';
    END IF;
  ELSIF TG_TABLE_NAME='documents_documentaccessevent' THEN
    IF NOT EXISTS(SELECT 1 FROM documents_documentversionfile f JOIN documents_documentreadingrequirement read_req ON read_req.version_id=f.version_id WHERE f.version_id=NEW.version_id AND f.file_id=NEW.file_id AND read_req.track) THEN
      RAISE EXCEPTION 'Access requires tracked version file' USING ERRCODE='23514';
    END IF;
  END IF;
  RETURN NEW;
END; $$;


"""

class Migration(migrations.Migration):
    dependencies = [("documents", "0004_typed_record_guard")]
    operations = [migrations.RunSQL(SQL)]
