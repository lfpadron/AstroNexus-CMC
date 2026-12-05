import uuid

import pytest
from apps.audit.models import AuditEvent
from apps.real_estate.models import Building, Campus, Floor, Institution, Office
from django.db import DatabaseError, transaction


@pytest.mark.django_db
def test_RE_AUD_014_existing_wrong_institution_and_context() -> None:
    first = Institution.objects.create(code="AUD-FIRST", name="Institución sintética")
    other = Institution.objects.create(code="AUD-OTHER", name="Otra institución sintética")
    campus = Campus.objects.create(institution=first, code="C", name="Sede sintética")
    building = Building.objects.create(campus=campus, code="B", name="Torre sintética")
    floor = Floor.objects.create(building=building, code="PB", name="Planta baja")
    office = Office.objects.create(building=building, floor=floor, identifier="001")
    values = {
        "event_type": "real_estate.office.created",
        "entity_type": "office",
        "entity_id": office.id,
        "institution_id": first.id,
        "channel": "local_admin",
    }
    for changes in [
        {"institution_id": other.id},
        {"actor_id": uuid.uuid4()},
        {"channel": "api"},
        {"event_type": "real_estate.import.applied"},
        {"metadata": {"created": 1}},
    ]:
        with pytest.raises(DatabaseError), transaction.atomic():
            AuditEvent.objects.bulk_create([AuditEvent(**(values | changes))])
    assert AuditEvent.objects.count() == 0
    AuditEvent.objects.bulk_create([AuditEvent(**values)])
    assert AuditEvent.objects.count() == 1
