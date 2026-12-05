import json
from pathlib import Path

import pytest
from apps.real_estate.api import contract
from apps.real_estate.models import Building, Campus, Floor, Institution, Office
from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import ValidationError


@pytest.mark.django_db
def test_INT_001_003_json_schema_and_actual_serializer() -> None:
    schema = json.loads(Path("contracts/real-estate-v1.schema.json").read_text(encoding="utf-8"))
    example = json.loads(Path("contracts/real-estate-v1.example.json").read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    validator.validate(example)
    institution = Institution.objects.create(code="SCHEMA", name="Sintética")
    campus = Campus.objects.create(institution=institution, code="C", name="Sintética")
    building = Building.objects.create(campus=campus, code="B", name="Sintético")
    floor = Floor.objects.create(building=building, code="PB", name="Planta baja")
    office = Office.objects.create(building=building, floor=floor, identifier="001")
    validator.validate(contract(office))
    for changes in [
        {"office_id": "bad"},
        {"is_active": "true"},
        {"updated_at": "2026-12-04"},
        {"unexpected": "field"},
    ]:
        with pytest.raises(ValidationError):
            validator.validate({**example, **changes})
