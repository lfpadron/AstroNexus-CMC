from django.db import migrations

SQL = r"""
CREATE FUNCTION registry_record_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE data jsonb; prior jsonb; institution uuid; other uuid; key text; parent uuid;
BEGIN
  IF TG_OP='DELETE' THEN RAISE EXCEPTION 'Registry history cannot be deleted' USING ERRCODE='42501'; END IF;
  data:=to_jsonb(NEW);
  institution:=(data->>'institution_id')::uuid;
  IF data ? 'representation_id' THEN
    SELECT institution_id INTO institution FROM registry_legalrepresentation WHERE id=(data->>'representation_id')::uuid;
  ELSIF TG_TABLE_NAME='registry_directoryvisibilitypreference' THEN
    SELECT institution_id INTO institution FROM identity_institutionmembership WHERE id=NEW.membership_id;
  END IF;
  IF institution IS NULL THEN RAISE EXCEPTION 'Registry requires institution' USING ERRCODE='23514'; END IF;
  PERFORM identity_lock_institution(institution);
  IF TG_OP='UPDATE' THEN
    prior:=to_jsonb(OLD);
    FOREACH key IN ARRAY ARRAY['id','created_at','institution_id','reference','profile_id','office_id','person_id','legal_entity_id','representation_id','membership_id','user_id','recorded_by_id','code'] LOOP
      IF data ? key AND data->key IS DISTINCT FROM prior->key THEN
        RAISE EXCEPTION 'Immutable registry identity or relationship' USING ERRCODE='23514';
      END IF;
    END LOOP;
    IF data ? 'starts_at' AND NOT (prior->>'is_active')::boolean AND (data->>'is_active')::boolean THEN
      RAISE EXCEPTION 'Cancelled relationship cannot be restored' USING ERRCODE='23514';
    END IF;
    IF TG_TABLE_NAME='registry_registryimportreview' THEN
      IF NEW.plan<>OLD.plan OR NEW.file_hash<>OLD.file_hash OR NEW.mode<>OLD.mode OR NEW.building_id IS DISTINCT FROM OLD.building_id OR NEW.expires_at<>OLD.expires_at
        OR (OLD.consumed_at IS NOT NULL AND NEW.consumed_at IS DISTINCT FROM OLD.consumed_at)
        OR (OLD.purged_at IS NOT NULL AND NEW.purged_at IS DISTINCT FROM OLD.purged_at) THEN
        RAISE EXCEPTION 'Immutable import receipt' USING ERRCODE='23514';
      END IF;
    END IF;
  END IF;
  IF data ? 'reference' AND (data->>'reference' !~ '^[A-Z0-9][A-Z0-9_.-]{0,39}$') THEN
    RAISE EXCEPTION 'Invalid stable registry reference' USING ERRCODE='23514';
  END IF;
  IF data ? 'reason' AND length(btrim(data->>'reason'))=0 THEN
    RAISE EXCEPTION 'Administrative reason required' USING ERRCODE='23514';
  END IF;
  FOREACH key IN ARRAY ARRAY['person_id','legal_entity_id','membership_id','recorded_by_id','office_id','building_id'] LOOP
    parent:=(data->>key)::uuid;
    IF parent IS NOT NULL THEN
      other:=NULL;
      CASE key
        WHEN 'person_id' THEN SELECT institution_id INTO other FROM registry_personrecord WHERE id=parent;
        WHEN 'legal_entity_id' THEN SELECT institution_id INTO other FROM registry_legalentity WHERE id=parent;
        WHEN 'membership_id' THEN SELECT institution_id INTO other FROM identity_institutionmembership WHERE id=parent;
        WHEN 'recorded_by_id' THEN SELECT institution_id INTO other FROM identity_institutionmembership WHERE user_id=parent AND institution_id=institution;
        WHEN 'office_id' THEN SELECT c.institution_id INTO other FROM real_estate_office o JOIN real_estate_building b ON b.id=o.building_id JOIN real_estate_campus c ON c.id=b.campus_id WHERE o.id=parent;
        WHEN 'building_id' THEN SELECT c.institution_id INTO other FROM real_estate_building b JOIN real_estate_campus c ON c.id=b.campus_id WHERE b.id=parent;
      END CASE;
      IF other IS DISTINCT FROM institution THEN RAISE EXCEPTION 'Registry reference outside institution' USING ERRCODE='23514'; END IF;
    END IF;
  END LOOP;
  IF TG_TABLE_NAME='registry_personrecord' THEN
    SELECT user_id INTO parent FROM identity_personprofile WHERE id=NEW.profile_id;
    IF parent IS NOT NULL AND NOT EXISTS (SELECT 1 FROM identity_institutionmembership WHERE institution_id=institution AND user_id=parent) THEN
      RAISE EXCEPTION 'Linked account outside institution' USING ERRCODE='23514';
    END IF;
  ELSIF TG_TABLE_NAME='registry_registryimportreview' AND NOT EXISTS (SELECT 1 FROM identity_institutionmembership WHERE institution_id=institution AND user_id=(data->>'user_id')::uuid) THEN
    RAISE EXCEPTION 'Import owner outside institution' USING ERRCODE='23514';
  ELSIF TG_TABLE_NAME='registry_legalentity' AND data->>'tax_identifier'<>'' AND data->>'tax_identifier' !~ '^[A-Z&Ñ]{3}[0-9]{6}[A-Z0-9]{3}$' THEN
    RAISE EXCEPTION 'Invalid legal entity RFC format' USING ERRCODE='23514';
  END IF;
  RETURN NEW;
END;
$$;

CREATE FUNCTION registry_validate_institution(institution uuid) RETURNS void LANGUAGE plpgsql AS $$
BEGIN
  PERFORM identity_lock_institution(institution);
  IF EXISTS (
    SELECT 1 FROM registry_officeownership a JOIN registry_officeownership b ON a.office_id=b.office_id AND a.id<b.id
      AND a.person_id IS NOT DISTINCT FROM b.person_id AND a.legal_entity_id IS NOT DISTINCT FROM b.legal_entity_id
    WHERE a.institution_id=institution AND a.is_active AND b.is_active AND tstzrange(a.starts_at,a.ends_at,'[)') && tstzrange(b.starts_at,b.ends_at,'[)')
  ) THEN RAISE EXCEPTION 'Overlapping ownership for same owner' USING ERRCODE='23514'; END IF;
  IF EXISTS (
    SELECT 1 FROM registry_officeownership a JOIN registry_officeownership b ON a.office_id=b.office_id AND b.is_active
      AND b.starts_at<=a.starts_at AND (b.ends_at IS NULL OR a.starts_at<b.ends_at)
    WHERE a.institution_id=institution AND a.is_active
    GROUP BY a.id HAVING sum(b.percentage)>100
  ) THEN RAISE EXCEPTION 'Informed ownership percentages exceed 100' USING ERRCODE='23514'; END IF;
  IF EXISTS (
    SELECT 1 FROM registry_officeassignment a JOIN registry_officeassignment b ON a.office_id=b.office_id AND a.person_id=b.person_id AND a.id<b.id
    WHERE a.institution_id=institution AND a.is_active AND b.is_active AND tstzrange(a.starts_at,a.ends_at,'[)') && tstzrange(b.starts_at,b.ends_at,'[)')
  ) THEN RAISE EXCEPTION 'Overlapping occupancy for same person' USING ERRCODE='23514'; END IF;
  IF EXISTS (
    SELECT 1 FROM registry_legalrepresentation a JOIN registry_legalrepresentation b ON a.legal_entity_id=b.legal_entity_id AND a.person_id=b.person_id AND a.id<b.id
    WHERE a.institution_id=institution AND a.is_active AND b.is_active AND tstzrange(a.starts_at,a.ends_at,'[)') && tstzrange(b.starts_at,b.ends_at,'[)')
  ) THEN RAISE EXCEPTION 'Overlapping representation for same person and entity' USING ERRCODE='23514'; END IF;
  IF EXISTS (
    SELECT 1 FROM registry_committeeappointment a JOIN registry_committeeappointment b ON a.membership_id=b.membership_id AND a.id<b.id
    WHERE a.institution_id=institution AND a.is_active AND b.is_active AND tstzrange(a.starts_at,a.ends_at,'[)') && tstzrange(b.starts_at,b.ends_at,'[)')
  ) THEN RAISE EXCEPTION 'Overlapping committee appointment for same person' USING ERRCODE='23514'; END IF;
  IF EXISTS (
    SELECT 1 FROM registry_officeassignment a WHERE a.institution_id=institution AND a.is_active AND a.occupancy_type='OWNER_OCCUPANT'
    AND NOT (tstzrange(a.starts_at,a.ends_at,'[)') <@ coalesce((
      SELECT range_agg(tstzrange(o.starts_at,o.ends_at,'[)')) FROM registry_officeownership o WHERE o.office_id=a.office_id AND o.person_id=a.person_id AND o.is_active
    ), '{}'::tstzmultirange))
  ) THEN RAISE EXCEPTION 'Owner occupancy requires ownership throughout its period' USING ERRCODE='23514'; END IF;
  IF EXISTS (
    SELECT 1 FROM registry_legalrepresentation r WHERE r.institution_id=institution AND r.is_active AND (
      NOT EXISTS (SELECT 1 FROM registry_representationpower p WHERE p.representation_id=r.id AND p.is_active)
      OR (r.scope_kind='SELECTED' AND NOT EXISTS (SELECT 1 FROM registry_representationoffice o WHERE o.representation_id=r.id AND o.is_active))
      OR (r.scope_kind='ALL' AND EXISTS (SELECT 1 FROM registry_representationoffice o WHERE o.representation_id=r.id AND o.is_active))
    )
  ) THEN RAISE EXCEPTION 'Representation requires explicit powers and scope' USING ERRCODE='23514'; END IF;
END;
$$;

CREATE FUNCTION registry_recheck() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE data jsonb; institution uuid;
BEGIN
  data:=to_jsonb(NEW);
  institution:=(data->>'institution_id')::uuid;
  IF data ? 'representation_id' THEN SELECT institution_id INTO institution FROM registry_legalrepresentation WHERE id=(data->>'representation_id')::uuid; END IF;
  IF institution IS NOT NULL THEN PERFORM registry_validate_institution(institution); END IF;
  RETURN NULL;
END;
$$;

DO $$ DECLARE table_name text; BEGIN
  FOREACH table_name IN ARRAY ARRAY['personrecord','legalentity','officeownership','officeassignment','legalrepresentation','representationpower','representationoffice','committeeappointment','directoryvisibilitypreference','registryimportreview'] LOOP
    EXECUTE format('CREATE TRIGGER registry_guard BEFORE INSERT OR UPDATE OR DELETE ON registry_%I FOR EACH ROW EXECUTE FUNCTION registry_record_guard()',table_name);
    EXECUTE format('CREATE CONSTRAINT TRIGGER registry_integrity AFTER INSERT OR UPDATE ON registry_%I DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION registry_recheck()',table_name);
  END LOOP;
END $$;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("real_estate_relationships", "0001_initial"),
        ("identity", "0010_professionalprofile_person_record_and_more"),
    ]
    operations = [migrations.RunSQL(SQL)]
