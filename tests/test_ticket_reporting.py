import io
from datetime import datetime, timedelta
from typing import Any

import pytest
from apps.identity.models import RoleAssignment
from apps.tickets import administration, queries, services, workbooks
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone
from openpyxl import load_workbook

from tests.ticket_helpers import new_ticket, ticket_world

pytestmark = pytest.mark.django_db


@pytest.fixture
def world():
    return ticket_world()


def test_XLS_TKT_001_three_sheets_complete_cycles_and_types(world):
    ticket = new_ticket(world)
    services.assign_ticket(world.staff, ticket.id)
    for _ in range(2):
        services.resolve(world.manager, ticket.id, solution="Solución sintética")
        services.rebound(world.owner, ticket.id, reason="=SYNTHETIC_FORMULA(1)")
    services.add_entry(world.staff, ticket.id, content="INTERNAL_SENTINEL", internal=True)
    services.resolve(world.manager, ticket.id, solution="Solución final")
    services.accept(world.owner, ticket.id)
    content = workbooks.export_tickets(world.supervisor)
    workbook = load_workbook(io.BytesIO(content))
    assert workbook.sheetnames == ["Incidentes y rebotes", "Transiciones", "Parámetros"]
    cycles = workbook.worksheets[0]
    assert cycles.max_row == 4 and cycles.max_column == 22
    assert [cycles.cell(row, 2).value for row in range(2, 5)] == ["Original", "R1", "R2"]
    assert all(cycles.cell(row, 1).value == ticket.folio for row in range(2, 5))
    assert cycles["Q2"].value is None and cycles["Q3"].value is None
    assert (
        isinstance(cycles["Q4"].value, datetime)
        and cycles["Q4"].number_format == "dd/mm/yyyy hh:mm:ss"
    )
    assert cycles["T3"].data_type == "s" and cycles["T3"].value.startswith("=")
    assert cycles["C2"].data_type == "n" and cycles["A2"].data_type == "s"
    transitions = workbook.worksheets[1]
    assert transitions.max_row == 9
    assert [transitions.cell(row, 3).value for row in range(2, 10)] == list(range(1, 9))
    assert isinstance(transitions["D2"].value, datetime) and transitions["E2"].data_type == "s"
    assert "INTERNAL_SENTINEL" not in str([list(s.values) for s in workbook])
    assert cycles.freeze_panes == "C2" and cycles.auto_filter.ref == "A1:V4"
    with pytest.raises(PermissionDenied):
        workbooks.export_tickets(world.owner)
    with pytest.raises(PermissionDenied):
        workbooks.export_tickets(world.supervisor, include_internal=True)


def test_XLS_TKT_002_date_filter_selects_ticket_then_complete_history(world, monkeypatch: Any):
    current = (
        timezone.now()
        .astimezone(services.MEXICO)
        .replace(hour=23, minute=59, second=0, microsecond=0)
    )
    monkeypatch.setattr(
        services, "timezone", type("Clock", (), {"now": staticmethod(lambda: current)})
    )
    ticket = new_ticket(world)
    start = current.date()
    current += timedelta(minutes=2)
    services.assign_ticket(world.staff, ticket.id)
    services.resolve(world.manager, ticket.id, solution="Resuelto al día siguiente")
    filters = queries.TicketFilters(date_mode="created", date_from=start, date_to=start)
    workbook = load_workbook(io.BytesIO(workbooks.export_tickets(world.supervisor, filters)))
    assert workbook["Transiciones"].max_row == 4
    assert workbook["Transiciones"]["D4"].value.date() == current.date()
    assert not queries.select_tickets(
        world.supervisor, queries.TicketFilters(date_mode="last_transition", date_to=start)
    ).exists()
    assert (
        queries.select_tickets(
            world.supervisor, queries.TicketFilters(date_mode="any_transition", date_to=start)
        ).count()
        == 1
    )
    assert not queries.select_tickets(
        world.supervisor, queries.TicketFilters(date_mode="closed", date_to=start)
    ).exists()


def test_METRIC_001_empty_denominators_and_unique_counts(world):
    result = queries.metrics(world.supervisor)
    assert result["unique_tickets"] == 0 and result["closed_share"] is None
    assert result["average_first_resolution_hours"] is None
    ticket = new_ticket(world)
    services.assign_ticket(world.staff, ticket.id)
    services.resolve(world.manager, ticket.id, solution="Primera solución")
    services.rebound(world.owner, ticket.id, reason="Una revisión")
    services.resolve(world.manager, ticket.id, solution="Segunda solución")
    services.accept(world.owner, ticket.id)
    services.cancel(world.owner, new_ticket(world).id, reason="Cancelado sin resolución")
    new_ticket(world)
    result = queries.metrics(world.supervisor)
    assert result["unique_tickets"] == 3 and result["cycles"] == 4 and result["rebounds"] == 1
    assert result["states"]["CANCELLED"] == 1 and result["closed_share"] == 1 / 3
    assert result["manual_closures"] == 1 and result["automatic_closures"] == 0
    assert result["unassigned"] == 1 and result["average_final_resolution_hours"] >= 0


def test_ALERT_001_role_revocation_hides_notifications_and_clears_effective_assignment(world):
    ticket = new_ticket(world)
    services.assign_ticket(world.staff, ticket.id)
    assert queries.notifications(world.staff).exists()
    RoleAssignment.objects.filter(membership=world.staff_membership).update(is_active=False)
    with pytest.raises(PermissionDenied):
        queries.notifications(world.staff)
    assert queries.unassigned(queries.visible_tickets(world.manager)).count() == 1
    services.transfer(
        world.coordinator, ticket.id, area_id=world.other_area.id, reason="Transferencia"
    )
    assert not queries.notifications(world.manager).exists()


def test_AREA_001_explicit_management_preserves_pending_tickets(world):
    ticket = new_ticket(world)
    with pytest.raises(ValidationError):
        administration.save_area(
            world.coordinator,
            identifier=world.area.id,
            code=world.area.code,
            name=world.area.name,
            active=False,
        )
    services.transfer(
        world.coordinator,
        ticket.id,
        area_id=world.other_area.id,
        reason="Traslado antes de desactivar",
    )
    assert not administration.save_area(
        world.coordinator,
        identifier=world.area.id,
        code=world.area.code,
        name=world.area.name,
        active=False,
    ).is_active
    with pytest.raises(PermissionDenied):
        administration.save_area(world.technical, code="NO", name="No autorizado")
    policy = administration.save_policy(
        world.coordinator,
        prefix="CMC",
        reminder_hours=12,
        recurrence_threshold=3,
        attachment_total_bytes=100 * 1024 * 1024,
    )
    assert policy.reminder_hours == 12


def test_ALERT_002_reminders_are_explicit_deduplicated_and_fresh(world, monkeypatch: Any):
    ticket = new_ticket(world)
    now = timezone.now() + timedelta(days=2)
    monkeypatch.setattr(
        administration, "timezone", type("Clock", (), {"now": staticmethod(lambda: now)})
    )
    assert administration.refresh_reminders(apply=False)["reminders"] == 1
    assert administration.refresh_reminders(apply=True, confirmed=True)["reminders"] == 1
    assert administration.refresh_reminders(apply=True, confirmed=True)["reminders"] == 0
    services.assign_ticket(world.staff, ticket.id)
    assert not queries.notifications(world.owner).filter(kind="UNASSIGNED_REMINDER").exists()


@pytest.mark.parametrize(
    "filters",
    [
        queries.TicketFilters(state="INVALID"),
        queries.TicketFilters(priority="INVALID"),
        queries.TicketFilters(date_mode="invalid"),
        queries.TicketFilters(
            date_from=timezone.now().date(), date_to=timezone.now().date() - timedelta(days=1)
        ),
    ],
)
def test_QUERY_001_invalid_filters_are_not_silently_ignored(world, filters):
    with pytest.raises(ValidationError):
        queries.select_tickets(world.supervisor, filters)


def test_QUERY_002_export_limits_and_internal_detail(world, monkeypatch: Any):
    ticket = new_ticket(world)
    services.assign_ticket(world.staff, ticket.id)
    services.add_entry(world.staff, ticket.id, content="INTERNAL_SENTINEL", internal=True)
    assert (
        not queries.detail(world.owner, ticket.id)["entries"].filter(visibility="INTERNAL").exists()
    )
    assert (
        queries.detail(world.manager, ticket.id)["entries"].filter(visibility="INTERNAL").exists()
    )
    monkeypatch.setattr(workbooks, "MAX_EXPORT_TICKETS", 0)
    with pytest.raises(ValidationError):
        workbooks.export_tickets(world.supervisor)
