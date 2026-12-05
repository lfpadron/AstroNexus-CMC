import unicodedata

from django.db import migrations

# Freeze this Unicode character set in the migration execution environment. PostgreSQL's
# POSIX character classes alone do not reject zero-width format controls.
CONTROLS = "".join(chr(n) for n in range(0x110000) if n and unicodedata.category(chr(n)) in {"Cc", "Cf"})
SQL = r"""
ALTER TABLE real_estate_office ADD CONSTRAINT re_office_floor_building_fk
 FOREIGN KEY (floor_id, building_id) REFERENCES real_estate_floor (id, building_id);
CREATE FUNCTION real_estate_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE field text; content text; original jsonb; proposed jsonb; parent_key text;
BEGIN
  proposed := to_jsonb(NEW);
  IF TG_OP = 'UPDATE' THEN
    original := to_jsonb(OLD);
    IF NEW.id <> OLD.id OR NEW.created_at <> OLD.created_at THEN
      RAISE EXCEPTION 'Immutable catalog identity' USING ERRCODE='23514';
    END IF;
    parent_key := CASE TG_TABLE_NAME WHEN 'real_estate_campus' THEN 'institution_id'
      WHEN 'real_estate_building' THEN 'campus_id'
      WHEN 'real_estate_floor' THEN 'building_id'
      WHEN 'real_estate_office' THEN 'building_id' ELSE NULL END;
    IF parent_key IS NOT NULL AND original -> parent_key IS DISTINCT FROM proposed -> parent_key THEN
      RAISE EXCEPTION 'Immutable catalog parent' USING ERRCODE='23514';
    END IF;
  ELSE
    NEW.created_at := clock_timestamp();
  END IF;
  FOREACH field IN ARRAY ARRAY['code','identifier','name','address','description'] LOOP
    IF proposed ? field THEN
      content := proposed ->> field;
      IF content ~ '__CONTROL_PATTERN__' THEN
        RAISE EXCEPTION 'Control characters forbidden' USING ERRCODE='23514';
      END IF;
      IF field IN ('code','identifier') THEN
        content := upper(btrim(content));
        IF content = '' OR char_length(content) > 32 THEN
          RAISE EXCEPTION 'Invalid catalog code' USING ERRCODE='23514';
        END IF;
        proposed := jsonb_set(proposed, ARRAY[field], to_jsonb(content));
      ELSIF field = 'name' AND btrim(content) = '' THEN
        RAISE EXCEPTION 'Empty catalog name' USING ERRCODE='23514';
      END IF;
    END IF;
  END LOOP;
  proposed := jsonb_set(proposed, '{created_at}', to_jsonb(NEW.created_at));
  proposed := jsonb_set(proposed, '{updated_at}', to_jsonb(clock_timestamp()));
  NEW := jsonb_populate_record(NEW, proposed);
  RETURN NEW;
END;
$$;
""".replace("__CONTROL_PATTERN__", "[" + CONTROLS.replace("'", "''") + "]")
for name in ["institution", "campus", "building", "floor", "office"]:
    SQL += f"CREATE TRIGGER re_{name}_guard BEFORE INSERT OR UPDATE ON real_estate_{name} FOR EACH ROW EXECUTE FUNCTION real_estate_guard();\n"


class Migration(migrations.Migration):
    dependencies = [("real_estate", "0001_initial")]
    operations = [migrations.RunSQL(SQL)]
