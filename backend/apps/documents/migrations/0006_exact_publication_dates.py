from django.db import migrations


SQL = r"""
CREATE FUNCTION document_exact_publication_dates() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE payload jsonb;
BEGIN
  SELECT r.payload INTO payload FROM documents_documentdraftrevision r WHERE r.id=NEW.revision_id;
  IF NEW.document_date IS DISTINCT FROM (payload->>'document_date')::date OR
     NEW.valid_until IS DISTINCT FROM (payload->>'valid_until')::timestamptz OR
     NEW.valid_from IS DISTINCT FROM coalesce((payload->>'valid_from')::timestamptz, NEW.published_at) OR
     NEW.previous_id::text IS DISTINCT FROM payload->>'base_version_id' THEN
    RAISE EXCEPTION 'Publication dates or predecessor differ from revision' USING ERRCODE='23514';
  END IF;
  RETURN NEW;
END; $$;
CREATE TRIGGER document_exact_publication_dates BEFORE INSERT ON documents_documentversion
FOR EACH ROW EXECUTE FUNCTION document_exact_publication_dates();
"""


class Migration(migrations.Migration):
    dependencies = [("documents", "0005_unambiguous_consistency")]
    operations = [migrations.RunSQL(SQL)]
