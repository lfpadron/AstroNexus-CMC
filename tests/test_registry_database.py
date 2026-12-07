"""Direct PostgreSQL rejection and retained corrections, independent of form validation."""

import json
from datetime import timedelta
from decimal import Decimal
from typing import Any
from uuid import uuid4

import pytest
from apps.audit.models import AuditEvent
from apps.real_estate_relationships import services
from apps.real_estate_relationships.models import OfficeOwnership, RelationshipRevision
from django.db import DatabaseError, connection, transaction
from django.utils import timezone

from tests.test_identity_directory import administrator
from tests.test_registry_foundation import office_for, person, private_capture  # noqa: F401

pytestmark = pytest.mark.django_db


def direct(sql: str, values: list[Any] | None = None) -> None:
    with connection.cursor() as cursor:
        cursor.execute(sql, values or [])
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
        cursor.execute("SET CONSTRAINTS ALL DEFERRED")


def test_REL_001_corrections_retain_previous_values_and_append_only_history(
    django_capture_on_commit_callbacks: Any,
) -> None:
    context = administrator(django_capture_on_commit_callbacks)
    item, office = person(context), office_for(context)
    start = timezone.now() - timedelta(days=2)
    owner = services.create_ownership(
        context,
        reference="OWN-HISTORY",
        office_id=office.id,
        person_id=item.id,
        starts_at=start,
        percentage=Decimal("25"),
        reason="Alta sintética",
    )
    services.revise_relationship(
        context,
        "ownership",
        owner.id,
        correction=True,
        starts_at=start,
        percentage=Decimal("40"),
        reason="Corrección explícita",
    )
    revisions = list(RelationshipRevision.objects.filter(ownership=owner))
    assert len(revisions) == 2 and revisions[0].before == {}
    assert (
        Decimal(revisions[1].before["percentage"]) == 25
        and Decimal(revisions[1].after["percentage"]) == 40
    )
    for sql in (
        "UPDATE registry_relationshiprevision SET reason='altered' WHERE id=%s",
        "DELETE FROM registry_relationshiprevision WHERE id=%s",
    ):
        with pytest.raises(DatabaseError), transaction.atomic():
            direct(sql, [revisions[1].id])
    with pytest.raises(DatabaseError), transaction.atomic():
        direct("TRUNCATE registry_relationshiprevision")
    assert RelationshipRevision.objects.filter(ownership=owner).count() == 2


@pytest.mark.parametrize(
    "mutation",
    [
        "foreign_person",
        "foreign_office",
        "no_owner",
        "two_owners",
        "negative_percentage",
        "above_hundred",
        "bad_interval",
        "duplicate_period",
        "sum_over_hundred",
        "delete",
        "change_identity",
    ],
)
def test_SEC_001_direct_sql_relationship_invariants(
    django_capture_on_commit_callbacks: Any, mutation: str
) -> None:
    context = administrator(django_capture_on_commit_callbacks)
    outsider = administrator(django_capture_on_commit_callbacks)
    item, office = person(context), office_for(context)
    other_person, other_office = person(outsider), office_for(outsider)
    legal = services.save_legal_entity(context, reference="LE-SQL", legal_name="Entidad sintética")
    start = timezone.now() - timedelta(days=1)
    owner = services.create_ownership(
        context,
        reference="OWN-SQL",
        office_id=office.id,
        person_id=item.id,
        starts_at=start,
        percentage=Decimal("60"),
        reason="Prueba",
    )
    updates = {
        "foreign_person": ("person_id=%s", [other_person.id]),
        "foreign_office": ("office_id=%s", [other_office.id]),
        "no_owner": ("person_id=NULL", []),
        "two_owners": ("legal_entity_id=%s", [legal.id]),
        "negative_percentage": ("percentage=-1", []),
        "above_hundred": ("percentage=101", []),
        "bad_interval": ("ends_at=starts_at", []),
        "change_identity": ("reference='CHANGED'", []),
    }
    with pytest.raises(DatabaseError), transaction.atomic():
        if mutation in updates:
            expression, values = updates[mutation]
            direct(
                "UPDATE registry_officeownership SET " + expression + " WHERE id=%s",
                [*values, owner.id],
            )
        elif mutation == "delete":
            direct("DELETE FROM registry_officeownership WHERE id=%s", [owner.id])
        else:
            target = person(context, "SECOND") if mutation == "sum_over_hundred" else item
            direct(
                "INSERT INTO registry_officeownership (id,created_at,updated_at,institution_id,"
                "reference,is_active,starts_at,ends_at,administrative_reference,reason,"
                "recorded_by_id,office_id,person_id,legal_entity_id,percentage) VALUES "
                "(%s,clock_timestamp(),clock_timestamp(),%s,'DUP',true,%s,NULL,'','SQL test',"
                "%s,%s,%s,NULL,60)",
                [uuid4(), context.institution_id, start, context.actor_id, office.id, target.id],
            )
    assert OfficeOwnership.objects.filter(id=owner.id, percentage=60).exists()


@pytest.mark.parametrize(
    "mismatch",
    [
        "foreign_actor",
        "foreign_entity",
        "wrong_kind",
        "pii_metadata",
        "update",
        "delete",
        "truncate",
    ],
)
def test_AUD_002_registry_audit_binding_and_append_only_direct_sql(
    django_capture_on_commit_callbacks: Any, mismatch: str
) -> None:
    context = administrator(django_capture_on_commit_callbacks)
    other = administrator(django_capture_on_commit_callbacks)
    item, foreign = person(context), person(other)
    event = AuditEvent.objects.get(entity_id=item.id, event_type="registry.person.created")
    with pytest.raises(DatabaseError), transaction.atomic():
        if mismatch == "update":
            direct("UPDATE audit_auditevent SET channel='api' WHERE id=%s", [event.id])
        elif mismatch == "delete":
            direct("DELETE FROM audit_auditevent WHERE id=%s", [event.id])
        elif mismatch == "truncate":
            direct("TRUNCATE audit_auditevent")
        else:
            direct(
                "INSERT INTO audit_auditevent (id,timestamp,event_type,actor_id,entity_type,"
                "entity_id,institution_id,correlation_id,channel,metadata) VALUES "
                "(%s,clock_timestamp(),'registry.person.created',%s,%s,%s,%s,%s,'web',%s)",
                [
                    uuid4(),
                    other.actor_id if mismatch == "foreign_actor" else context.actor_id,
                    "legalentity" if mismatch == "wrong_kind" else "personrecord",
                    foreign.id if mismatch == "foreign_entity" else item.id,
                    context.institution_id,
                    uuid4(),
                    json.dumps(
                        {"email": "not-permitted@example.test"}
                        if mismatch == "pii_metadata"
                        else {"outcome": "success"}
                    ),
                ],
            )
    assert AuditEvent.objects.filter(id=event.id).exists()
