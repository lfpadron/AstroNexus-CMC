import json
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from apps.audit.models import AuditEvent
from apps.identity import real_estate
from apps.identity.authorization import AccessContext
from apps.identity.crypto import token_digest
from apps.identity.directory import assign_role
from apps.identity.models import ImportReview, PortalSession
from apps.real_estate.access import AuthenticatedContext
from apps.real_estate.excel import write_template
from apps.real_estate.models import Building, Institution, Office
from apps.real_estate.services import LocalContext, create_entity, update_entity
from cryptography.fernet import Fernet
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.utils import timezone

from tests.identity_helpers import context_for
from tests.test_identity_directory import administrator, invite

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def private_capture(settings: Any, tmp_path: Path) -> None:
    settings.IDENTITY_ENCRYPTION_KEYS = Fernet.generate_key().decode("ascii")
    settings.IDENTITY_PRIVATE_ROOT = tmp_path / "private"


def building_for(context: AccessContext) -> Building:
    institution = Institution.objects.get(id=context.institution_id)
    campus = create_entity(
        "campus", parent=institution, context=LocalContext(), code="SYN", name="Sede sintética"
    )
    building = create_entity(
        "building", parent=campus, context=LocalContext(), code="SYN", name="Edificio sintético"
    )
    create_entity(
        "floor",
        parent=building,
        context=LocalContext(),
        code="P1",
        name="Piso sintético",
        sort_order=1,
    )
    return Building.objects.get(id=building.id)


def workbook(path: Path, *, description: str = "Descripción sintética", floor: str = "P1") -> bytes:
    write_template(path, [("P1", "Piso sintético")], rows=[(floor, "SYN-01", description, "Sí")])
    return path.read_bytes()


def bind_client(client: Client, context: AccessContext) -> None:
    session = PortalSession.objects.select_related("user").get(id=context.session_id)
    client.force_login(session.user)
    data = client.session
    data["portal_session"] = str(session.id)
    data.save()
    session.key_digest = token_digest(data.session_key or "")
    session.save(update_fields=["key_digest", "updated_at"])


def test_REWEB_primitives_require_authorized_capability_and_audit_actor(
    django_capture_on_commit_callbacks: Any,
) -> None:
    context = administrator(django_capture_on_commit_callbacks)
    building = building_for(context)
    floor = building.floors.get()
    office = real_estate.create(
        context,
        "office",
        "floor",
        floor.id,
        identifier="SYN-01",
        description="Descripción sintética",
    )
    assert Office.objects.filter(id=office.id).exists()
    real_estate.modify(context, "office", office.id, "rename", identifier="SYN-02")
    real_estate.modify(
        context, "office", office.id, "update", description="Descripción actualizada sintética"
    )
    second = real_estate.create(
        context,
        "floor",
        "building",
        building.id,
        code="P2",
        name="Segundo piso sintético",
        sort_order=2,
    )
    real_estate.modify(context, "office", office.id, "move", floor_id=second.id)
    real_estate.modify(context, "office", office.id, "status", active=False)
    assert Office.objects.get(id=office.id).floor_id == second.id
    assert AuditEvent.objects.filter(
        actor_id=context.actor_id, channel="web", event_type="real_estate.office.moved"
    ).exists()
    with pytest.raises(PermissionDenied):
        update_entity(
            office,
            context=AuthenticatedContext(context),
            description="Cambio denegado",
        )


def test_REWEB_excel_server_binding_full_apply_idempotency_and_export(
    django_capture_on_commit_callbacks: Any, tmp_path: Path
) -> None:
    context = administrator(django_capture_on_commit_callbacks)
    building = building_for(context)
    data = workbook(tmp_path / "synthetic.xlsx")
    review = real_estate.prepare_import(context, building.id, data)
    assert review.plan["counts"]["CREATE"] == 1
    assert not Office.objects.filter(building=building).exists()
    readable, differences = real_estate.readable_review(context, review.id)
    assert readable.id == review.id and len(differences) == 1
    result = real_estate.apply_review(context, review.id)
    assert result["applied"] is True
    with pytest.raises(ValidationError):
        real_estate.apply_review(context, review.id)
    repeated = real_estate.prepare_import(context, building.id, data)
    assert repeated.plan["counts"]["UNCHANGED"] == 1
    assert real_estate.export(context, building.id).startswith(b"PK")
    assert real_estate.export(context, building.id, template=True).startswith(b"PK")
    assert (
        AuditEvent.objects.filter(
            event_type="real_estate.import.applied", actor_id=context.actor_id
        ).count()
        == 1
    )


def test_REWEB_excel_malformed_expired_tampered_and_stale_plans(
    django_capture_on_commit_callbacks: Any, tmp_path: Path, monkeypatch: Any
) -> None:
    context = administrator(django_capture_on_commit_callbacks)
    building = building_for(context)
    malformed = real_estate.prepare_import(context, building.id, b"not an xlsx")
    assert malformed.plan["applicable"] is False
    with pytest.raises(ValidationError):
        real_estate.apply_review(context, malformed.id)
    data = workbook(tmp_path / "synthetic.xlsx")
    stale = real_estate.prepare_import(context, building.id, data)
    real_estate.modify(
        context, "building", building.id, "update", name="Edificio sintético actualizado"
    )
    with pytest.raises(ValidationError):
        real_estate.apply_review(context, stale.id)
    current = real_estate.prepare_import(context, building.id, data)
    real_estate.upload_path(current.id).write_bytes(b"invalid encrypted data")
    with pytest.raises(ValidationError):
        real_estate.apply_review(context, current.id)
    expiry = timezone.now() + timedelta(minutes=31)
    monkeypatch.setattr(timezone, "now", lambda: expiry)
    PortalSession.objects.filter(id=context.session_id).update(last_activity_at=expiry)
    with pytest.raises(ValidationError):
        real_estate.reviewed_import(context, stale.id)
    assert not Office.objects.filter(building=building).exists()


def test_REWEB_import_review_is_owned_and_descriptions_are_ui_only(
    django_capture_on_commit_callbacks: Any, client: Client, tmp_path: Path
) -> None:
    context = administrator(django_capture_on_commit_callbacks)
    building = building_for(context)
    unsafe = '<script>alert("synthetic")</script>'
    review = real_estate.prepare_import(
        context, building.id, workbook(tmp_path / "synthetic.xlsx", description=unsafe)
    )
    contains_content = unsafe in json.dumps(review.plan)
    assert contains_content is False
    bind_client(client, context)
    response = client.get(f"/portal/admin/real-estate/review/{review.id}/")
    assert response.status_code == 200
    contains_script = unsafe.encode() in response.content
    assert contains_script is False
    other, membership = invite(context, django_capture_on_commit_callbacks, "OWNER")
    with pytest.raises(PermissionDenied):
        real_estate.reviewed_import(context_for(other, membership), review.id)


def test_API_final_scope_ordinary_denial_and_invalid_filters(
    django_capture_on_commit_callbacks: Any, client: Client
) -> None:
    context = administrator(django_capture_on_commit_callbacks)
    building = building_for(context)
    real_estate.create(context, "office", "floor", building.floors.get().id, identifier="SYN-API")
    ordinary, membership = invite(context, django_capture_on_commit_callbacks)
    ordinary_context = context_for(ordinary, membership)
    bind_client(client, ordinary_context)
    assert client.get("/api/v1/real-estate/offices/").status_code == 403
    assign_role(
        context, membership.id, "COMMITTEE_MEMBER", scope_type="building", scope_id=building.id
    )
    from apps.real_estate_relationships.services import appoint_committee

    appoint_committee(
        context,
        reference="SYN-COM",
        membership_id=membership.id,
        position="MEMBER",
        starts_at=timezone.now(),
        reason="Regresión DEC-031",
    )
    for plural in ["institutions", "campuses", "buildings", "floors", "offices"]:
        response = client.get(f"/api/v1/real-estate/{plural}/")
        assert response.status_code == 200 and response.json()["count"] == 1
    assert client.get("/api/v1/real-estate/offices/?building=invalid").status_code == 400
    assert client.post("/api/v1/real-estate/offices/", {}).status_code == 403
    outsider = administrator(django_capture_on_commit_callbacks)
    foreign = building_for(outsider)
    assert client.get(f"/api/v1/real-estate/buildings/{foreign.id}/").status_code == 404
    assert client.get(f"/api/v1/real-estate/offices/?building={foreign.id}").json()["count"] == 0
    with pytest.raises(PermissionDenied):
        real_estate.export(ordinary_context, building.id)


def test_REWEB_upload_review_and_export_endpoints(
    client: Client, django_capture_on_commit_callbacks: Any, tmp_path: Path
) -> None:
    context = administrator(django_capture_on_commit_callbacks)
    building = building_for(context)
    bind_client(client, context)
    data = workbook(tmp_path / "synthetic.xlsx")
    response = client.post(
        f"/portal/admin/real-estate/building/{building.id}/import/",
        {"file": SimpleUploadedFile("synthetic.xlsx", data), "confirm": True},
    )
    assert response.status_code == 302
    review = ImportReview.objects.get()
    assert review.user_id == context.actor_id
    assert client.get(response["Location"]).status_code == 200
    assert client.post(response["Location"], {"confirm": True}).status_code == 200
    assert Office.objects.filter(building=building).count() == 1
    response = client.post(
        f"/portal/admin/real-estate/building/{building.id}/export/",
        {"format": "compatible", "confirm": True},
    )
    assert response.status_code == 200 and response.content.startswith(b"PK")
    assert "attachment" in response["Content-Disposition"]
