"""End-to-end command contracts, runtime boundaries and export audit semantics."""

import hashlib
import io
import json
from datetime import timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from apps.audit.models import AuditEvent
from apps.identity.provisioning import assign_initial_roles
from apps.real_estate_relationships import services as registry
from apps.tickets import attachments, queries, services, workbooks
from apps.tickets.models import TicketAttachment, TicketCycle
from cryptography.fernet import Fernet
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import DatabaseError, connection, transaction
from django.test import Client
from django.utils import timezone
from openpyxl import load_workbook

from scripts.evidence import evidence_path
from tests.test_identity_real_estate import bind_client
from tests.test_ticket_attachments import synthetic_image
from tests.test_ticket_authorization import registry_admin
from tests.ticket_helpers import new_ticket, ticket_world

pytestmark = pytest.mark.django_db


@pytest.fixture
def world() -> Any:
    return ticket_world()


def test_TCOMMAND_001_simulation_confirmation_limits_and_reconciliation(
    world: Any, settings: Any, tmp_path: Path
) -> None:
    settings.IDENTITY_PRIVATE_ROOT = tmp_path / "private"
    settings.IDENTITY_ENCRYPTION_KEYS = Fernet.generate_key().decode("ascii")
    new_ticket(world)
    for command in ["close_expired_tickets", "refresh_ticket_reminders"]:
        for options in [("--dry-run",), ("--apply", "--confirm")]:
            output = io.StringIO()
            call_command(command, *options, stdout=output)
            assert json.loads(output.getvalue())["mode"] in {"DRY_RUN", "APPLY"}
        for options in [("--apply",), ("--dry-run", "--limit", "0")]:
            with pytest.raises(CommandError):
                call_command(command, *options, stdout=io.StringIO())
    output = io.StringIO()
    call_command("reconcile_ticket_evidence", "--dry-run", stdout=output)
    assert json.loads(output.getvalue())["deleted"] == 0


def test_TWEB_004_information_assignment_transfer_priority_and_policy(
    world: Any, client: Client
) -> None:
    ticket = new_ticket(world)
    url = f"/portal/tickets/{ticket.id}/actions/"

    def command(actor: Any, action: str, **values: Any) -> None:
        bind_client(client, actor)
        ticket.refresh_from_db()
        assert client.get(url + action + "/").status_code == 200
        response = client.post(
            url + action + "/", {"confirm": True, "expected_version": ticket.version, **values}
        )
        assert response.status_code == 302

    command(
        world.manager,
        "assign",
        membership_id=str(world.staff_membership.id),
        reason="Asignación sintética",
    )
    command(world.manager, "priority", priority="HIGH", reason="Reclasificación sintética")
    command(world.staff, "request-information", question="Detalle requerido", expires_at="")
    request = ticket.information_requests.get()
    command(
        world.owner,
        "respond-information",
        request_id=str(request.id),
        response="Respuesta sintética",
    )
    command(
        world.staff, "finish-information", request_id=str(request.id), reason="Información revisada"
    )
    command(
        world.coordinator, "transfer", area_id=str(world.other_area.id), reason="Cambio de área"
    )
    assert client.get("/portal/tickets/?view=unassigned").status_code == 200
    assert client.get("/portal/tickets/?view=unknown").status_code == 400
    assert client.get("/portal/tickets/policy/").status_code == 200
    assert (
        client.post(
            "/portal/tickets/policy/",
            {
                "confirm": True,
                "prefix": "CMC",
                "reminder_hours": 12,
                "recurrence_threshold": 3,
                "attachment_total_bytes": 104857600,
            },
        ).status_code
        == 302
    )
    assert client.get("/portal/tickets/mandates/").status_code == 200
    assert client.get("/portal/tickets/export/?state=wrong").status_code == 403
    bind_client(client, world.supervisor)
    assert client.get("/portal/tickets/supervision/?state=wrong").status_code == 400
    assert client.get("/portal/tickets/export/?state=wrong").status_code == 400


def test_TAPI_004_upload_history_download_restriction_and_schema(
    world: Any, client: Client, settings: Any, tmp_path: Path
) -> None:
    from django.core.files.uploadedfile import SimpleUploadedFile

    settings.IDENTITY_PRIVATE_ROOT = tmp_path / "private"
    settings.IDENTITY_ENCRYPTION_KEYS = Fernet.generate_key().decode("ascii")
    image = synthetic_image()
    settings.TICKETS_SYNTHETIC_UPLOADS = True
    settings.TICKETS_SYNTHETIC_HASHES = (hashlib.sha256(image).hexdigest(),)
    ticket = new_ticket(world)
    bind_client(client, world.owner)
    url = f"/portal/tickets/{ticket.id}/actions/upload/"
    assert client.get(url).status_code == 200
    response = client.post(
        url,
        {
            "confirm": True,
            "expected_version": 1,
            "visibility": "REQUESTER_VISIBLE",
            "caption": "Evidencia controlada",
            "files": SimpleUploadedFile("foto.png", image, content_type="image/png"),
        },
    )
    assert response.status_code == 302
    attachment = TicketAttachment.objects.get(ticket=ticket)
    response = client.get(f"/api/v1/tickets/{ticket.id}/evidence/{attachment.id}/")
    assert response.status_code == 200 and response.content == attachments.read_payload(
        attachment.upload
    )
    assert client.get(f"/api/v1/tickets/{ticket.id}/history/attachments/").json()["count"] == 1
    assert client.get(f"/api/v1/tickets/{ticket.id}/history/unknown/").status_code == 400
    assert client.get("/api/v1/tickets/alerts/").status_code == 200
    bind_client(client, world.coordinator)
    ticket.refresh_from_db()
    assert client.get(f"/portal/tickets/{ticket.id}/actions/restrict/").status_code == 200
    assert (
        client.post(
            f"/portal/tickets/{ticket.id}/actions/restrict/",
            {
                "confirm": True,
                "expected_version": ticket.version,
                "attachment_id": str(attachment.id),
                "reason": "Restricción sintética",
            },
        ).status_code
        == 302
    )
    bind_client(client, world.owner)
    assert client.get(f"/api/v1/tickets/{ticket.id}/evidence/{attachment.id}/").status_code == 403
    assert client.get(f"/api/v1/tickets/{ticket.id}/history/attachments/").json()["count"] == 0


def test_XLS_TKT_012_api_export_filters_audit_and_internal_separation(
    world: Any, client: Client
) -> None:
    ticket = new_ticket(world)
    services.assign_ticket(world.staff, ticket.id)
    services.add_entry(world.staff, ticket.id, content="INTERNAL_EXPORT_SENTINEL", internal=True)
    bind_client(client, world.supervisor)
    assert client.get("/api/v1/tickets/metrics/").json()["unique_tickets"] == 1
    for body in [
        {},
        {"confirm": True, "include_internal": "true"},
        {"confirm": True, "actor": "x"},
    ]:
        assert (
            client.post(
                "/api/v1/tickets/export/", body, content_type="application/json"
            ).status_code
            == 400
        )
    response = client.post(
        "/api/v1/tickets/export/",
        {"confirm": True, "folio": ticket.folio},
        content_type="application/json",
    )
    assert response.status_code == 200
    book = load_workbook(io.BytesIO(response.content))
    assert len(book.sheetnames) == 3
    events = AuditEvent.objects.filter(
        event_type="ticket.exported", institution_id=world.institution.id
    )
    assert events.filter(metadata__cycles=1, metadata__transitions=2).count() == 1
    assert (
        events.filter(
            metadata__filters__folio_hash=hashlib.sha256(ticket.folio.encode()).hexdigest()
        ).count()
        == 1
    )
    assert events.values("correlation_id").distinct().count() == 1
    assert (
        client.post(
            "/api/v1/tickets/export/",
            {"confirm": True, "include_internal": True},
            content_type="application/json",
        ).status_code
        == 403
    )
    from apps.identity.models import Permission, RolePermission

    role = world.manager_membership.role_assignments.get(role__code="AREA_MANAGER").role
    RolePermission.objects.create(
        role=role, permission=Permission.objects.get(code="ticket.export_internal")
    )
    content = workbooks.export_tickets(world.manager, include_internal=True)
    internal = load_workbook(io.BytesIO(content))
    assert internal["Notas internas"]["E2"].value == "INTERNAL_EXPORT_SENTINEL"


def test_TTIME_002_natural_committee_expiry_exact_boundary(
    world: Any, django_capture_on_commit_callbacks: Any, monkeypatch: Any
) -> None:
    admin = registry_admin(world, django_capture_on_commit_callbacks)
    assign_initial_roles(world.other_membership, ["COMMITTEE_MEMBER"])
    new_ticket(world)
    end = timezone.now() + timedelta(minutes=1)
    registry.appoint_committee(
        admin,
        reference="COM-EXACT",
        membership_id=world.other_membership.id,
        position="MEMBER",
        starts_at=timezone.now() - timedelta(days=1),
        ends_at=end,
        reason="Vigencia sintética exacta",
    )
    assert queries.metrics(world.other)["unique_tickets"] == 1
    monkeypatch.setattr(timezone, "now", lambda: end)
    with pytest.raises(PermissionDenied):
        queries.metrics(world.other)
    assert not queries.select_tickets(world.other).exists()


def test_DB_TKT_002_cycle_facts_and_audit_filter_guards(world: Any) -> None:
    ticket = new_ticket(world)
    with pytest.raises(DatabaseError), transaction.atomic():
        TicketCycle.objects.filter(ticket=ticket).update(final_area=world.other_area)
        with connection.cursor() as cursor:
            cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
    for metadata in [
        {"filters": {"unknown": "arbitrary"}},
        {"filters": {"folio": "arbitrary"}},
        {"cycles": 100001},
        {"filters": {"date_mode": "arbitrary"}},
    ]:
        with pytest.raises(DatabaseError), transaction.atomic(), connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO audit_auditevent "
                "(id,timestamp,event_type,actor_id,entity_type,entity_id,institution_id,"
                "correlation_id,channel,metadata) "
                "VALUES (%s,clock_timestamp(),'ticket.exported',%s,'institution',"
                "%s,%s,%s,'web',%s)",
                [
                    uuid4(),
                    world.owner.actor_id,
                    world.institution.id,
                    world.institution.id,
                    uuid4(),
                    json.dumps(metadata),
                ],
            )


@pytest.mark.parametrize(
    "label,can_list,can_read,can_supervise",
    [
        ("owner", True, True, False),
        ("other", True, False, False),
        ("staff", True, True, False),
        ("manager", True, True, True),
        ("receiver", True, False, True),
        ("coordinator", True, True, False),
        ("supervisor", True, True, True),
        ("publisher", False, False, False),
        ("technical", False, False, False),
    ],
)
def test_AUTH_MATRIX_001_actual_api_role_boundaries(
    world: Any, client: Client, label: str, can_list: bool, can_read: bool, can_supervise: bool
) -> None:
    ticket = new_ticket(world)
    bind_client(client, getattr(world, label))
    checks = []
    for endpoint, expected in [
        ("", 200 if can_list else 403),
        (str(ticket.id) + "/", 200 if can_read else 403),
        ("metrics/", 200 if can_supervise else 403),
    ]:
        response = client.get("/api/v1/tickets/" + endpoint)
        assert response.status_code == expected
        checks.append(
            {
                "endpoint": endpoint,
                "expected": expected,
                "observed": response.status_code,
                "status": "PASS",
            }
        )
    evidence_path("permissions/" + label + ".json").write_text(
        json.dumps({"actor_role": label, "checks": checks}), encoding="utf-8"
    )
