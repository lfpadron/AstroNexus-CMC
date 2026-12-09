"""Real PostgreSQL checks for the integrated home and authorized UX corrections."""

import hashlib
from pathlib import Path
from typing import Any

import pytest
from apps.identity.models import RoleAssignment
from django.test import Client

from tests.document_helpers import document_world, published_version
from tests.test_identity_real_estate import bind_client
from tests.ticket_helpers import new_ticket, ticket_world

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    "priorities",
    [
        [],
        ["LOW", "HIGH", "NORMAL", "CRITICAL"],
        ["LOW", "LOW", "HIGH", "CRITICAL", "CRITICAL", "CRITICAL"],
    ],
)
def test_F31_UX_003_priority_order_is_semantic_with_zero_equal_and_different_counts(
    priorities: list[str],
) -> None:
    world = ticket_world()
    for priority in priorities:
        new_ticket(world, priority=priority)
    client = Client()
    bind_client(client, world.supervisor)
    for suffix in ("", "?area=" + str(world.area.id), "?area=" + str(world.other_area.id)):
        response = client.get("/portal/tickets/supervision/" + suffix)
        assert response.status_code == 200
        assert [row[0] for row in response.context["priority_counts"]] == [
            "Crítica",
            "Alta",
            "Normal",
            "Baja",
        ]
        if suffix.endswith(str(world.other_area.id)):
            assert all(count == 0 for _, count in response.context["priority_counts"])
    bind_client(client, world.owner)
    assert client.get("/portal/tickets/supervision/").status_code == 403


def test_F31_UX_004_export_digest_only_on_valid_authorized_delivery(
    settings: Any, tmp_path: Path
) -> None:
    world = document_world(settings, tmp_path)
    version = published_version(world)
    client = Client()
    bind_client(client, world.supervisor)
    route = "/portal/documents/reports/export/"
    page = client.get(route)
    assert b"data-document-export" in page.content
    assert "Revise la información" in page.content.decode()
    invalid = client.post(route, {})
    assert "X-Export-SHA256" not in invalid
    assert "Reporte Excel generado correctamente." not in invalid.content.decode()
    response = client.post(route, {"confirm": True, "version": str(version.id), "nominal": True})
    assert response.status_code == 200
    assert response["X-Export-SHA256"] == hashlib.sha256(response.content).hexdigest()
    assert response.content.startswith(b"PK") and "no-store" in response["Cache-Control"]
    RoleAssignment.objects.filter(membership=world.supervisor_membership).update(is_active=False)
    denied = client.post(route, {"confirm": True})
    assert denied.status_code in (302, 403)
    assert "X-Export-SHA256" not in denied


def test_F31_UX_004_native_export_keeps_csrf_and_local_referrer_scope(
    settings: Any, tmp_path: Path
) -> None:
    world = document_world(settings, tmp_path)
    published_version(world)
    client = Client(enforce_csrf_checks=True)
    bind_client(client, world.supervisor)
    route = "/portal/documents/reports/export/?native=1"
    response = client.get(route)
    assert response["Referrer-Policy"] == "same-origin"
    assert client.post(route, {"confirm": True}, HTTP_ORIGIN="http://testserver").status_code == 403
    token = client.cookies["csrftoken"].value
    assert (
        client.post(
            route,
            {"confirm": True, "csrfmiddlewaretoken": token},
            HTTP_ORIGIN="http://evil.example.test",
        ).status_code
        == 403
    )
    success = client.post(
        route, {"confirm": True, "csrfmiddlewaretoken": token}, HTTP_ORIGIN="http://testserver"
    )
    assert success.status_code == 200 and "X-Export-SHA256" in success
    assert client.get("/portal/?native=1")["Referrer-Policy"] == "no-referrer"


def test_F31_home_counters_and_links_follow_current_permissions(
    settings: Any, tmp_path: Path
) -> None:
    settings.PREVIEW_VERSION = "Preview 0.1"
    world = document_world(settings, tmp_path)
    published_version(world)
    new_ticket(world)
    client = Client()
    bind_client(client, world.owner)
    response = client.get("/portal/")
    assert response.status_code == 200 and "Preview 0.1 · DEMO" in response.content.decode()
    cards = {item["title"]: item["value"] for item in response.context["cards"]}
    assert cards["Incidencias abiertas en mi ámbito"] == 1
    assert cards["Lecturas pendientes"] == 1
    bind_client(client, world.technical)
    response = client.get("/portal/")
    assert response.status_code == 200
    cards = {item["title"]: item["value"] for item in response.context["cards"]}
    assert "Lecturas pendientes" not in cards and "Incidencias abiertas en mi ámbito" not in cards
    assert "documents:list" not in [route for route, _ in response.context["navigation"]]
    assert client.get("/portal/documents/").status_code == 403
    result = client.post("/portal/logout/")
    assert result.status_code == 302 and result["Location"] == "/"
    assert client.get("/portal/").status_code == 302
