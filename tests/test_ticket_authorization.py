from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from apps.audit.models import AuditEvent
from apps.core.models import User
from apps.identity.models import InstitutionMembership, RoleAssignment, StaffAssignment
from apps.identity.provisioning import assign_initial_roles, bootstrap_administrator
from apps.real_estate_relationships import services as registry
from apps.real_estate_relationships.models import RepresentationPower
from apps.tickets import administration, forms, queries, services
from apps.tickets.authorization import visible_tickets
from apps.tickets.models import ServiceTicket, TicketCycle
from cryptography.fernet import Fernet
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError, transaction
from django.utils import timezone

from tests.identity_helpers import activate, context_for, enroll, last_link
from tests.test_registry_foundation import office_for, person
from tests.ticket_helpers import new_ticket, ticket_world

pytestmark = pytest.mark.django_db


@pytest.fixture
def world(settings: Any, tmp_path: Path) -> Any:
    settings.IDENTITY_ENCRYPTION_KEYS = Fernet.generate_key().decode("ascii")
    settings.IDENTITY_PRIVATE_ROOT = tmp_path / "private"
    return ticket_world()


def registry_admin(world: Any, capture: Any) -> Any:
    with capture(execute=True):
        invitation = bootstrap_administrator(
            world.institution.id, f"{uuid4().hex}@example.test", confirmed=True
        )
    user = activate(last_link("invitation"))
    enroll(user)
    return context_for(user, invitation.membership, mfa=True)


def linked_person(admin: Any, member: InstitutionMembership, reference: str) -> Any:
    profile = member.user.profile
    return registry.save_person(
        admin,
        reference=reference,
        existing_profile_id=profile.id,
        first_name=profile.first_name,
        last_name=profile.last_name,
        primary_phone=profile.primary_phone,
    )


@pytest.mark.parametrize(
    "change", ["suspended", "membership", "role", "staff", "manager_flag", "foreign_institution"]
)
def test_TAUTH_001_fresh_authorization(world: Any, change: str) -> None:
    ticket = new_ticket(world)
    services.assign_ticket(world.staff, ticket.id)
    if change == "suspended":
        User.objects.filter(id=world.manager.actor_id).update(
            account_state="SUSPENDED", is_active=False
        )
    elif change == "membership":
        InstitutionMembership.objects.filter(id=world.manager_membership.id).update(is_active=False)
    elif change == "role":
        RoleAssignment.objects.filter(membership=world.manager_membership).update(is_active=False)
    elif change == "staff":
        StaffAssignment.objects.filter(membership=world.manager_membership).update(is_active=False)
    elif change == "manager_flag":
        StaffAssignment.objects.filter(membership=world.manager_membership).update(is_manager=False)
    else:
        world.manager = ticket_world().manager
    with pytest.raises(PermissionDenied):
        services.resolve(world.manager, ticket.id, solution="No autorizado")
    ticket.refresh_from_db()
    assert ticket.state == "IN_PROGRESS"


def test_TAUTH_002_creator_history_after_sale_new_owner_no_inheritance(
    world: Any, django_capture_on_commit_callbacks: Any
) -> None:
    admin = registry_admin(world, django_capture_on_commit_callbacks)
    owner = linked_person(admin, world.owner_membership, "P-OWNER")
    next_owner = linked_person(admin, world.other_membership, "P-NEXT")
    office = office_for(admin)
    start = timezone.now() - timedelta(days=1)
    ownership = registry.create_ownership(
        admin,
        reference="OWN-OLD",
        office_id=office.id,
        person_id=owner.id,
        starts_at=start,
        reason="Titularidad sintética",
    )
    ticket = services.create_ticket(
        world.owner,
        request_key=uuid4(),
        title="Solicitud anterior a venta",
        description="Descripción sintética",
        area_id=world.area.id,
        location_kind="OFFICE",
        location_id=office.id,
    )
    boundary = timezone.now()
    registry.revise_relationship(
        admin, "ownership", ownership.id, ends_at=boundary, reason="Venta sintética"
    )
    registry.create_ownership(
        admin,
        reference="OWN-NEW",
        office_id=office.id,
        person_id=next_owner.id,
        starts_at=boundary,
        reason="Nuevo titular sintético",
    )
    assert visible_tickets(world.owner).filter(id=ticket.id).exists()
    assert not visible_tickets(world.other).filter(id=ticket.id).exists()
    with pytest.raises(PermissionDenied):
        services.create_ticket(
            world.owner,
            request_key=uuid4(),
            title="Ya no es titular",
            description="Debe denegarse",
            area_id=world.area.id,
            location_kind="OFFICE",
            location_id=office.id,
        )
    assert (
        services.create_ticket(
            world.other,
            request_key=uuid4(),
            title="Nueva titularidad",
            description="Solicitud propia nueva",
            area_id=world.area.id,
            location_kind="OFFICE",
            location_id=office.id,
        ).creator_id
        == world.other.actor_id
    )


def test_TAUTH_003_legal_representation_explicit_powers_and_revocation(
    world: Any, django_capture_on_commit_callbacks: Any
) -> None:
    admin = registry_admin(world, django_capture_on_commit_callbacks)
    representative = linked_person(admin, world.owner_membership, "P-REP")
    entity = registry.save_legal_entity(
        admin, reference="LE-REP", legal_name="Entidad representada sintética"
    )
    office = office_for(admin, "REP-1")
    outside = office_for(admin, "REP-2", floor=office.floor)
    for index, item in enumerate([office, outside]):
        registry.create_ownership(
            admin,
            reference=f"OWN-REP-{index}",
            office_id=item.id,
            legal_entity_id=entity.id,
            starts_at=timezone.now() - timedelta(days=1),
            reason="Titularidad moral",
        )
    representation = registry.create_representation(
        admin,
        reference="REP-001",
        person_id=representative.id,
        legal_entity_id=entity.id,
        scope_kind="SELECTED",
        powers=["VIEW_REPRESENTED_OFFICES"],
        office_ids=[office.id],
        starts_at=timezone.now() - timedelta(days=1),
        reason="Consulta sin facultades de tickets",
    )
    values = {
        "request_key": uuid4(),
        "title": "Incidencia representada",
        "description": "Descripción sintética",
        "area_id": world.area.id,
        "location_kind": "OFFICE",
        "location_id": office.id,
        "representation_id": representation.id,
    }
    with pytest.raises(PermissionDenied):
        services.create_ticket(world.owner, **values)
    RepresentationPower.objects.create(representation=representation, code="TICKET_CREATE")
    RepresentationPower.objects.create(representation=representation, code="TICKET_REBOUND")
    form = forms.CreateTicketForm(world.owner)
    choices = {str(value) for value, _ in form.fields["office_id"].choices}
    assert str(office.id) in choices and str(outside.id) not in choices
    ticket = services.create_ticket(world.owner, **values)
    services.assign_ticket(world.staff, ticket.id)
    services.resolve(world.manager, ticket.id, solution="Solución representada")
    with pytest.raises(PermissionDenied):
        services.accept(world.owner, ticket.id)
    RepresentationPower.objects.filter(representation=representation, code="TICKET_REBOUND").update(
        is_active=False
    )
    with pytest.raises(PermissionDenied):
        services.rebound(world.owner, ticket.id, reason="Facultad revocada")
    assert visible_tickets(world.owner).filter(id=ticket.id).exists()


def test_TAUTH_004_person_without_account_explicit_mandate(
    world: Any, django_capture_on_commit_callbacks: Any
) -> None:
    admin = registry_admin(world, django_capture_on_commit_callbacks)
    represented = person(admin, "P-NO-ACCOUNT")
    assert represented.profile.user_id is None
    mandate = administration.create_mandate(
        world.coordinator,
        membership_id=world.owner_membership.id,
        person_id=represented.id,
        office_id=None,
        powers=["TICKET_CREATE", "TICKET_RESPOND", "TICKET_CANCEL"],
        starts_at=timezone.now() - timedelta(minutes=1),
        ends_at=None,
        reason="Mandato sintético expreso",
    )
    ticket = new_ticket(world, mandate_id=mandate.id)
    assert ticket.requester_id == represented.id and ticket.creator_id == world.owner.actor_id
    services.add_entry(world.owner, ticket.id, content="Información por representante")
    administration.end_mandate(world.coordinator, mandate.id)
    assert visible_tickets(world.owner).filter(id=ticket.id).exists()
    with pytest.raises(PermissionDenied):
        services.cancel(world.owner, ticket.id, reason="Mandato ya revocado")
    with pytest.raises(DatabaseError), transaction.atomic():
        type(mandate).objects.filter(id=mandate.id).update(is_active=True)


def test_TAUTH_005_committee_requires_current_appointment(
    world: Any, django_capture_on_commit_callbacks: Any
) -> None:
    admin = registry_admin(world, django_capture_on_commit_callbacks)
    assign_initial_roles(world.other_membership, ["COMMITTEE_MEMBER"])
    ticket = new_ticket(world)
    assert not visible_tickets(world.other).filter(id=ticket.id).exists()
    appointment = registry.appoint_committee(
        admin,
        reference="COM-F2",
        membership_id=world.other_membership.id,
        position="MEMBER",
        starts_at=timezone.now() - timedelta(days=1),
        reason="Nombramiento sintético",
    )
    assert queries.metrics(world.other)["unique_tickets"] == 1
    with pytest.raises(PermissionDenied):
        services.assign_ticket(world.other, ticket.id)
    registry.revise_relationship(
        admin, "committee", appointment.id, ends_at=timezone.now(), reason="Fin del nombramiento"
    )
    assert not visible_tickets(world.other).filter(id=ticket.id).exists()


def test_TTIME_001_mexico_folio_year_equal_timestamps_and_old_deadline(
    world: Any, monkeypatch: Any
) -> None:
    current = datetime(2027, 1, 1, 5, 59, tzinfo=UTC)
    monkeypatch.setattr(
        services, "timezone", type("Clock", (), {"now": staticmethod(lambda: current)})
    )
    ticket = new_ticket(world)
    assert ticket.folio.startswith("CMC-2026-")
    services.assign_ticket(world.staff, ticket.id)
    ticket = services.resolve(world.manager, ticket.id, solution="Resolución inicial")
    old_deadline = ticket.close_deadline
    services.rebound(world.owner, ticket.id, reason="Revisión inmediata")
    current += timedelta(days=1)
    ticket = services.resolve(world.manager, ticket.id, solution="Nueva resolución")
    assert ticket.close_deadline == old_deadline + timedelta(days=1)
    current = old_deadline
    assert services.automatic_close(apply=True, confirmed=True)["closed"] == 0
    assert ticket.transitions.filter(occurred_at=ticket.opened_at).count() == 4
    other = new_ticket(world)
    assert other.folio.startswith("CMC-2027-")


def test_TAUDIT_001_failure_rolls_back_and_direct_sql_context(world: Any, monkeypatch: Any) -> None:
    def fail(*args: Any, **kwargs: Any) -> None:
        raise ValidationError("Fallo de auditoría sintético")

    monkeypatch.setattr(services, "event", fail)
    with pytest.raises(ValidationError):
        new_ticket(world)
    assert not ServiceTicket.objects.filter(institution=world.institution).exists()
    with pytest.raises(DatabaseError), transaction.atomic():
        AuditEvent.objects.create(
            event_type="ticket.created",
            entity_type="serviceticket",
            entity_id=uuid4(),
            institution_id=world.institution.id,
            actor_id=world.owner.actor_id,
            channel="web",
            metadata={"outcome": "success"},
        )


def test_TSTATE_001_related_cycle_guard_and_terminal_preservation(world: Any) -> None:
    first, second = new_ticket(world), new_ticket(world)
    relation = services.relate(
        world.coordinator,
        first.id,
        target_id=second.id,
        kind="DUPLICATE_OF",
        reason="Duplicado sintético",
    )
    with pytest.raises(ValidationError):
        services.relate(
            world.coordinator,
            second.id,
            target_id=first.id,
            kind="DUPLICATE_OF",
            reason="No debe formar ciclo",
        )
    with pytest.raises(DatabaseError), transaction.atomic():
        type(relation).objects.create(
            institution=world.institution,
            source=second,
            target=first,
            kind="DUPLICATE_OF",
            reason="Ciclo por SQL",
            actor_id=world.coordinator.actor_id,
            occurred_at=timezone.now(),
        )
    services.cancel(world.owner, first.id, reason="Cancelación sintética")
    assert TicketCycle.objects.get(ticket=first).result == "CANCELLED"
    with pytest.raises(ValidationError):
        services.relate(
            world.coordinator, first.id, target_id=second.id, kind="RELATED_TO", reason="Terminal"
        )
