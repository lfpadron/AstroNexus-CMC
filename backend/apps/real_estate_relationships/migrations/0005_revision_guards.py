from django.db import migrations

SQL = r"""
CREATE FUNCTION registry_revision_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE institution uuid; payload jsonb; key text;
BEGIN
  IF TG_OP<>'INSERT' THEN RAISE EXCEPTION 'Relationship revisions are append-only' USING ERRCODE='42501'; END IF;
  PERFORM identity_lock_institution(NEW.institution_id);
  SELECT institution_id INTO institution FROM (
    SELECT institution_id FROM registry_officeownership WHERE id=NEW.ownership_id
    UNION ALL SELECT institution_id FROM registry_legalrepresentation WHERE id=NEW.representation_id
    UNION ALL SELECT institution_id FROM registry_officeassignment WHERE id=NEW.occupancy_id
    UNION ALL SELECT institution_id FROM registry_committeeappointment WHERE id=NEW.committee_id
  ) source;
  IF institution IS DISTINCT FROM NEW.institution_id OR NOT EXISTS (
    SELECT 1 FROM identity_institutionmembership WHERE institution_id=institution AND user_id=NEW.recorded_by_id
  ) THEN RAISE EXCEPTION 'Revision subject or actor outside institution' USING ERRCODE='23514'; END IF;
  IF length(btrim(NEW.reason))=0 THEN RAISE EXCEPTION 'Revision requires reason' USING ERRCODE='23514'; END IF;
  FOREACH payload IN ARRAY ARRAY[NEW.before,NEW.after] LOOP
    IF jsonb_typeof(payload)<>'object' OR octet_length(payload::text)>262144 THEN RAISE EXCEPTION 'Invalid revision snapshot' USING ERRCODE='23514'; END IF;
    FOR key IN SELECT jsonb_object_keys(payload) LOOP
      IF key<>ALL(ARRAY['starts_at','ends_at','is_active','administrative_reference','percentage','scope_kind','powers','offices']) THEN
        RAISE EXCEPTION 'Unapproved revision field' USING ERRCODE='23514';
      END IF;
    END LOOP;
  END LOOP;
  RETURN NEW;
END;
$$;
CREATE TRIGGER registry_revision_guard BEFORE INSERT OR UPDATE OR DELETE ON registry_relationshiprevision FOR EACH ROW EXECUTE FUNCTION registry_revision_guard();
CREATE TRIGGER registry_revision_truncate BEFORE TRUNCATE ON registry_relationshiprevision FOR EACH STATEMENT EXECUTE FUNCTION registry_revision_guard();
"""


class Migration(migrations.Migration):
    dependencies = [("real_estate_relationships", "0004_relationshiprevision")]
    operations = [migrations.RunSQL(SQL)]
