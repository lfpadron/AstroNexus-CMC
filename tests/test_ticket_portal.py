from typing import Any
from uuid import uuid4

import pytest
from apps.tickets import services
from apps.tickets.models import ServiceTicket
from django.test import Client

from tests.test_identity_real_estate import bind_client
from tests.ticket_helpers import new_ticket, ticket_world

pytestmark = pytest.mark.django_db


@pytest.fixture
def world():
    return ticket_world()


def payload(world: Any) -> dict[str, Any]:
    return {
        "request_key": str(uuid4()),
        "title": "Foco sintético",
        "description": "<script>SYNTHETIC_XSS</script>",
        "area_id": str(world.area.id),
        "priority": "NORMAL",
        "location_kind": "GENERAL",
        "location_description": "Recepción sintética",
        "confirm": True,
    }


def test_TWEB_001_create_detail_list_and_public_escape(world, client: Client):
    bind_client(client, world.owner)
    assert client.get("/portal/tickets/new/").status_code == 200
    response = client.post("/portal/tickets/new/", payload(world))
    assert response.status_code == 302
    ticket = ServiceTicket.objects.get()
    detail = client.get(f"/portal/tickets/{ticket.id}/")
    assert detail.status_code == 200 and "no-store" in detail["Cache-Control"]
    assert b"<script>SYNTHETIC_XSS</script>" not in detail.content
    assert b"&lt;script&gt;SYNTHETIC_XSS" in detail.content
    for route in ["", "?view=all", "alerts/", "?state=OPEN"]:
        assert client.get("/portal/tickets/" + route).status_code == 200
    assert client.get("/portal/tickets/?state=INVALID").status_code == 400
    bind_client(client, world.other)
    assert client.get(f"/portal/tickets/{ticket.id}/").status_code == 403
    assert ticket.folio.encode() not in client.get("/portal/tickets/").content


def test_TWEB_002_actions_and_internal_visibility(world, client: Client):
    ticket = new_ticket(world)
    bind_client(client, world.staff)
    base = f"/portal/tickets/{ticket.id}/"
    assert client.get(base + "actions/claim/").status_code == 200
    assert (
        client.post(base + "actions/claim/", {"confirm": True, "expected_version": 1}).status_code
        == 302
    )
    ticket.refresh_from_db()
    assert (
        client.post(
            base + "actions/internal-note/",
            {"confirm": True, "expected_version": ticket.version, "content": "INTERNAL_SENTINEL"},
        ).status_code
        == 302
    )
    assert b"INTERNAL_SENTINEL" in client.get(base).content
    bind_client(client, world.owner)
    assert b"INTERNAL_SENTINEL" not in client.get(base).content
    assert client.get(base + "actions/resolve/").status_code == 403
    bind_client(client, world.manager)
    ticket.refresh_from_db()
    assert (
        client.post(
            base + "actions/resolve/",
            {"confirm": True, "expected_version": ticket.version, "solution": "Solución sintética"},
        ).status_code
        == 302
    )
    bind_client(client, world.owner)
    ticket.refresh_from_db()
    assert (
        client.post(
            base + "actions/accept/", {"confirm": True, "expected_version": ticket.version}
        ).status_code
        == 302
    )
    assert client.get(base + "actions/rebound/").status_code == 403


def test_TWEB_003_supervision_export_and_area_permissions(world, client: Client):
    new_ticket(world)
    bind_client(client, world.supervisor)
    assert client.get("/portal/tickets/supervision/").status_code == 200
    assert client.get("/portal/tickets/export/").status_code == 200
    response = client.post("/portal/tickets/export/", {"confirm": True})
    assert response.status_code == 200 and response.content[:2] == b"PK"
    bind_client(client, world.coordinator)
    assert client.get("/portal/tickets/areas/").status_code == 200
    assert (
        client.post(
            "/portal/tickets/areas/",
            {
                "confirm": True,
                "code": "NEW",
                "name": "Área sintética nueva",
                "sort_order": 4,
                "active": True,
            },
        ).status_code
        == 302
    )
    bind_client(client, world.technical)
    assert client.get("/portal/tickets/supervision/").status_code == 403
    assert client.get("/portal/tickets/areas/").status_code == 403


def test_TAPI_001_schema_idempotence_idor_and_pagination(world, client: Client):
    bind_client(client, world.owner)
    body = payload(world)
    url = "/api/v1/tickets/"
    response = client.post(url, body, content_type="application/json")
    assert response.status_code == 201
    item = response.json()
    assert client.post(url, body, content_type="application/json").json()["id"] == item["id"]
    assert (
        client.post(
            url, {**body, "actor_id": str(world.other.actor_id)}, content_type="application/json"
        ).status_code
        == 400
    )
    listing = client.get(url + "?limit=1").json()
    assert listing["count"] == 1 and len(listing["results"]) == 1
    assert client.get(url + "?limit=1000").status_code == 400
    assert client.get(url + "?institution_id=" + str(world.institution.id)).status_code == 400
    assert client.get(url + item["id"] + "/").status_code == 200
    for part in [
        "cycles",
        "transitions",
        "entries",
        "attachments",
        "information_requests",
        "relations",
        "assignments",
    ]:
        assert client.get(url + item["id"] + "/history/" + part + "/").status_code == 200
    bind_client(client, world.other)
    assert client.get(url + item["id"] + "/").status_code == 403
    assert (
        client.post(
            url + item["id"] + "/commands/cancel/",
            {"confirm": True, "expected_version": 1, "reason": "Ajeno"},
            content_type="application/json",
        ).status_code
        == 403
    )


def test_TAPI_002_commands_conflict_and_no_internal_leak(world, client: Client):
    ticket = new_ticket(world)
    bind_client(client, world.staff)
    url = f"/api/v1/tickets/{ticket.id}/commands/"
    assert (
        client.post(
            url + "claim/",
            {"confirm": True, "expected_version": 1},
            content_type="application/json",
        ).status_code
        == 200
    )
    assert (
        client.post(
            url + "claim/",
            {"confirm": True, "expected_version": 1},
            content_type="application/json",
        ).status_code
        == 409
    )
    assert (
        client.post(
            url + "resolve/",
            {"confirm": True, "expected_version": 2, "solution": "No permitido"},
            content_type="application/json",
        ).status_code
        == 403
    )
    services.add_entry(world.staff, ticket.id, content="INTERNAL_SENTINEL", internal=True)
    bind_client(client, world.owner)
    response = client.get(f"/api/v1/tickets/{ticket.id}/history/entries/")
    assert response.status_code == 200 and b"INTERNAL_SENTINEL" not in response.content
    assert "no-store" in response["Cache-Control"]
    assert (
        client.patch(
            f"/api/v1/tickets/{ticket.id}/", {}, content_type="application/json"
        ).status_code
        == 403
    )


def test_TAPI_003_csrf_is_enforced_and_no_anonymous_access(world):
    client = Client(enforce_csrf_checks=True)
    assert client.get("/api/v1/tickets/").status_code in {302, 403}
    bind_client(client, world.owner)
    assert (
        client.post("/api/v1/tickets/", payload(world), content_type="application/json").status_code
        == 403
    )
