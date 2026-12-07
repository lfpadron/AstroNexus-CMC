from datetime import timedelta
from typing import Any
from uuid import uuid4

import pytest
from apps.tickets import services
from apps.tickets.authorization import TicketConflict, visible_tickets
from apps.tickets.models import ServiceTicket, TicketAssignment, TicketCycle, TicketTransition
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError, connection, transaction

from tests.ticket_helpers import new_ticket, ticket_world

pytestmark = pytest.mark.django_db


@pytest.fixture
def world():
    return ticket_world()


def test_TKT_001_idempotence_immutable_identity_and_explicit_visibility(world):
    key = uuid4()
    ticket = new_ticket(world, request_key=key)
    same = new_ticket(world, request_key=key)
    assert ticket.id == same.id and ticket.folio.endswith("-000001")
    assert TicketCycle.objects.filter(ticket=ticket, number=0).count() == 1
    assert TicketTransition.objects.filter(ticket=ticket).count() == 1
    assert visible_tickets(world.owner).filter(id=ticket.id).exists()
    assert not visible_tickets(world.other).filter(id=ticket.id).exists()
    assert visible_tickets(world.manager).filter(id=ticket.id).exists()
    assert not visible_tickets(world.receiver).filter(id=ticket.id).exists()
    with pytest.raises(PermissionDenied):
        visible_tickets(world.technical)
    with pytest.raises(PermissionDenied):
        visible_tickets(world.publisher)
    with pytest.raises(TicketConflict):
        new_ticket(world, request_key=key, priority="HIGH")


def test_TKT_002_rebound_preserves_cycles_twenty_times(world):
    ticket = new_ticket(world)
    services.assign_ticket(world.staff, ticket.id)
    for number in range(20):
        services.resolve(world.manager, ticket.id, solution=f"Solución sintética {number}")
        ticket = services.rebound(world.owner, ticket.id, reason=f"Revisión pendiente {number}")
        assert ticket.current_cycle_number == number + 1 and ticket.state == "IN_PROGRESS"
    services.resolve(world.manager, ticket.id, solution="Solución final sintética")
    ticket = services.accept(world.owner, ticket.id)
    assert ticket.state == "CLOSED" and ticket.close_type == "MANUAL_ACCEPTANCE"
    cycles = list(TicketCycle.objects.filter(ticket=ticket).order_by("number"))
    assert len(cycles) == 21 and all(c.result == "REBOUNCED" for c in cycles[:-1])
    assert all(c.resolved_at and c.close_deadline and c.closed_at is None for c in cycles[:-1])
    assert cycles[-1].closed_at == ticket.closed_at
    assert TicketTransition.objects.filter(ticket=ticket).count() == 44


def test_TKT_003_staff_cannot_resolve_and_owner_cannot_cancel_claimed(world):
    ticket = new_ticket(world)
    services.assign_ticket(world.staff, ticket.id)
    with pytest.raises(PermissionDenied):
        services.resolve(world.staff, ticket.id, solution="Intento no autorizado")
    with pytest.raises(PermissionDenied):
        services.cancel(world.owner, ticket.id, reason="Intento no autorizado")
    with pytest.raises(PermissionDenied):
        services.resolve(world.supervisor, ticket.id, solution="Supervisión sin operación")
    services.cancel(world.coordinator, ticket.id, reason="Cancelación autorizada")
    assert not TicketAssignment.objects.filter(ticket=ticket, ends_at__isnull=True).exists()


def test_TKT_004_information_requires_explicit_response_and_completion(world):
    ticket = new_ticket(world)
    services.assign_ticket(world.staff, ticket.id)
    request = services.request_information(world.staff, ticket.id, question="¿Qué luminaria? ")
    with pytest.raises(ValidationError):
        services.resolve(world.manager, ticket.id, solution="No debe resolver sin cerrar solicitud")
    with pytest.raises(PermissionDenied):
        services.respond_information(
            world.other, ticket.id, request_id=request.id, response="Respuesta ajena"
        )
    services.respond_information(
        world.owner, ticket.id, request_id=request.id, response="La luminaria del vestíbulo"
    )
    with pytest.raises(ValidationError):
        services.respond_information(
            world.owner, ticket.id, request_id=request.id, response="Respuesta repetida"
        )
    services.finish_information(
        world.staff, ticket.id, request_id=request.id, reason="Información suficiente"
    )
    services.resolve(world.manager, ticket.id, solution="Luminaria reparada")
    ticket.refresh_from_db()
    assert ticket.description == "Descripción original sintética"


@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_TKT_005_strict_deadline_and_late_scheduler(world, monkeypatch: Any, offset: int):
    ticket = new_ticket(world)
    services.assign_ticket(world.staff, ticket.id)
    ticket = services.resolve(world.manager, ticket.id, solution="Solución sintética")
    now = ticket.close_deadline + timedelta(microseconds=offset)
    # Keep authorization current while controlling only the ticket clock.
    monkeypatch.setattr(services, "timezone", type("Clock", (), {"now": staticmethod(lambda: now)}))
    if offset < 0:
        assert services.accept(world.owner, ticket.id).state == "CLOSED"
    else:
        with pytest.raises(TicketConflict):
            services.accept(world.owner, ticket.id)
        with pytest.raises(TicketConflict):
            services.rebound(world.owner, ticket.id, reason="Fuera de plazo")
        preview = services.automatic_close(apply=False, confirmed=False)
        ticket.refresh_from_db()
        assert ticket.state == "RESOLVED" and preview["candidates"] == 1
        services.automatic_close(apply=True, confirmed=True)
        ticket.refresh_from_db()
        assert ticket.state == "CLOSED" and ticket.closed_at == now
        assert ticket.close_type == "AUTO_TIMEOUT"
        assert services.automatic_close(apply=True, confirmed=True)["closed"] == 0


def test_TKT_006_transfer_reassign_and_optimistic_conflict(world):
    ticket = new_ticket(world)
    services.assign_ticket(world.staff, ticket.id)
    with pytest.raises(TicketConflict):
        services.assign_ticket(world.manager, ticket.id)
    ticket = services.transfer(
        world.coordinator, ticket.id, area_id=world.other_area.id, reason="Competencia de limpieza"
    )
    assert ticket.state == "IN_PROGRESS" and ticket.current_cycle_number == 0
    assert not TicketAssignment.objects.filter(ticket=ticket, ends_at__isnull=True).exists()
    assert not visible_tickets(world.staff).filter(id=ticket.id).exists()
    services.assign_ticket(world.receiver, ticket.id)
    with pytest.raises(TicketConflict):
        services.reclassify(
            world.receiver,
            ticket.id,
            priority="HIGH",
            reason="Cambio sintético",
            expected_version=1,
        )
    services.resolve(world.receiver, ticket.id, solution="Atención del área receptora")
    with pytest.raises(ValidationError):
        services.transfer(
            world.coordinator, ticket.id, area_id=world.area.id, reason="Transferencia tardía"
        )


@pytest.mark.parametrize("change", ["title", "folio", "delete", "state", "cycle", "event", "area"])
def test_TKT_SQL_001_direct_database_invariants(world, change):
    ticket = new_ticket(world)
    with pytest.raises(DatabaseError), transaction.atomic():
        if change in {"title", "folio"}:
            ServiceTicket.objects.filter(id=ticket.id).update(**{change: "ALTERED", "version": 2})
        elif change == "delete":
            ServiceTicket.objects.filter(id=ticket.id).delete()
        elif change == "state":
            ServiceTicket.objects.filter(id=ticket.id).update(state="CLOSED", version=2)
        elif change == "cycle":
            TicketCycle.objects.filter(ticket=ticket).update(number=2)
        elif change == "event":
            TicketTransition.objects.filter(ticket=ticket).update(reason="Reescritura")
        else:
            type(world.area).objects.filter(id=world.area.id).update(is_active=False)
        with connection.cursor() as cursor:
            cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
    ticket.refresh_from_db()
    assert ticket.state == "OPEN"
