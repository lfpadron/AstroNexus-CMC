"""Authenticated HTTP workflows and negative authorization for the registry portal/API."""

from datetime import timedelta
from typing import Any

import pytest
from apps.identity.models import InstitutionMembership, Invitation
from apps.real_estate_relationships import services, workbooks
from apps.real_estate_relationships.models import (
    DirectoryVisibilityPreference,
    LegalEntity,
    LegalRepresentation,
    OfficeAssignment,
    OfficeOwnership,
    PersonRecord,
    RegistryImportReview,
)
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.utils import timezone

from tests.identity_helpers import context_for
from tests.test_identity_directory import administrator, invite
from tests.test_identity_real_estate import bind_client, building_for
from tests.test_registry_excel import integral_rows, person_row
from tests.test_registry_foundation import office_for, person, private_capture  # noqa: F401

pytestmark = pytest.mark.django_db


def post(client: Client, route: str, data: dict[str, Any], *, expected: int = 302) -> Any:
    response = client.post("/portal/registry/" + route, {"confirm": True, **data})
    assert response.status_code == expected
    return response


def date(value: Any) -> str:
    return timezone.localtime(value).strftime("%Y-%m-%dT%H:%M:%S")


def test_REWEB_001_person_entity_forms_validation_and_permanent_identity(
    django_capture_on_commit_callbacks: Any, client: Client
) -> None:
    admin = administrator(django_capture_on_commit_callbacks)
    bind_client(client, admin)
    for route in (
        "",
        "persons/",
        "persons/new/",
        "legal_entities/",
        "legal_entities/new/",
        "committee/",
        "committee/new/",
        "exchange/",
        "visibility/",
        "my-offices/",
    ):
        response = client.get("/portal/registry/" + route)
        assert response.status_code == 200, route
        assert "no-store" in response["Cache-Control"]
    post(
        client,
        "persons/new/",
        {
            "reference": "WEB-P",
            "first_name": "Persona",
            "last_name": "Sintética",
            "is_active": True,
            "email": "invite@example.test",
        },
    )
    item = PersonRecord.objects.get(reference="WEB-P")
    assert item.profile.user_id is None
    assert client.get(f"/portal/registry/persons/{item.id}/").status_code == 200
    post(
        client,
        f"persons/{item.id}/edit/",
        {
            "reference": "TAMPERED",
            "first_name": "Nombre cambiado",
            "last_name": "Sintética",
            "is_active": True,
        },
    )
    item.refresh_from_db()
    assert item.reference == "WEB-P" and item.profile.first_name == "Nombre cambiado"
    post(
        client,
        "legal_entities/new/",
        {
            "reference": "WEB-LE",
            "legal_name": "Entidad sintética",
            "is_active": True,
            "tax_identifier": "bad",
        },
        expected=200,
    )
    assert not LegalEntity.objects.exists()
    post(
        client,
        "legal_entities/new/",
        {"reference": "WEB-LE", "legal_name": "Entidad sintética", "is_active": True},
    )
    entity = LegalEntity.objects.get(reference="WEB-LE")
    post(
        client,
        f"legal_entities/{entity.id}/edit/",
        {"legal_name": "Entidad actualizada", "trade_name": "Nombre sintético", "is_active": True},
    )
    assert client.get(f"/portal/registry/legal_entities/{entity.id}/").status_code == 200


def test_REWEB_002_relationships_committee_history_and_explicit_changes(
    django_capture_on_commit_callbacks: Any, client: Client
) -> None:
    admin = administrator(django_capture_on_commit_callbacks)
    bind_client(client, admin)
    item = person(admin)
    office = office_for(admin)
    entity = services.save_legal_entity(admin, reference="LE-WEB", legal_name="Entidad sintética")
    start = date(timezone.now() - timedelta(days=1))
    base = {"starts_at": start, "reason": "Prueba de formulario"}
    post(
        client,
        "ownership/new/",
        {**base, "reference": "OWN-WEB", "office_id": office.id, "legal_entity_id": entity.id},
    )
    owner = OfficeOwnership.objects.get(reference="OWN-WEB")
    post(
        client,
        "occupants/new/",
        {
            **base,
            "reference": "OCC-WEB",
            "office_id": office.id,
            "person_id": item.id,
            "occupancy_type": "TENANT",
        },
    )
    occupancy = OfficeAssignment.objects.get(reference="OCC-WEB")
    post(
        client,
        "representatives/new/",
        {
            **base,
            "reference": "REP-WEB",
            "person_id": item.id,
            "legal_entity_id": entity.id,
            "scope_kind": "SELECTED",
            "powers": ["VIEW_REPRESENTED_OFFICES"],
            "office_ids": [str(office.id)],
        },
    )
    representation = LegalRepresentation.objects.get(reference="REP-WEB")
    for kind, record in (
        ("ownership", owner),
        ("occupants", occupancy),
        ("representatives", representation),
    ):
        assert client.get(f"/portal/registry/{kind}/{record.id}/").status_code == 200
        assert client.get(f"/portal/registry/{kind}/{record.id}/revise/").status_code == 200
    post(
        client,
        f"representatives/{representation.id}/powers/",
        {
            "scope_kind": "ALL",
            "powers": ["VIEW_REPRESENTED_OFFICES", "VIEW_OWNERSHIP_RELATIONSHIPS"],
            "reason": "Ampliación explícita",
        },
    )
    assert client.get(f"/portal/registry/offices/{office.id}/").status_code == 200
    post(
        client,
        f"occupants/{occupancy.id}/revise/",
        {"action": "end", "ends_at": date(timezone.now()), "reason": "Fin de prueba"},
    )
    post(
        client,
        f"ownership/{owner.id}/revise/",
        {
            "action": "correct",
            "starts_at": start,
            "percentage": "25",
            "reason": "Corrección explícita",
        },
    )
    owner.refresh_from_db()
    assert owner.percentage == 25
    user, membership = invite(admin, django_capture_on_commit_callbacks, "COMMITTEE_MEMBER")
    post(
        client,
        "committee/new/",
        {**base, "reference": "COM-WEB", "membership_id": membership.id, "position": "MEMBER"},
    )
    assert client.get("/portal/registry/committee/").status_code == 200


def test_PRIV_001_ordinary_self_scope_api_idor_and_private_preferences(
    django_capture_on_commit_callbacks: Any, client: Client
) -> None:
    admin = administrator(django_capture_on_commit_callbacks)
    user, membership = invite(admin, django_capture_on_commit_callbacks)
    context = context_for(user, membership)
    item = person(
        admin, existing_profile_id=user.profile.id, primary_phone=user.profile.primary_phone
    )
    office = office_for(admin)
    foreign = office_for(admin, "OTHER", office.floor)
    relation = services.create_ownership(
        admin,
        reference="OWN-SELF",
        office_id=office.id,
        person_id=item.id,
        starts_at=timezone.now() - timedelta(days=1),
        reason="Prueba",
    )
    bind_client(client, context)
    response = client.get("/portal/registry/my-offices/")
    assert (
        response.status_code == 200
        and b"SYN-01" in response.content
        and b"OTHER" not in response.content
    )
    assert client.get(f"/portal/registry/my-offices/{office.id}/").status_code == 200
    assert client.get(f"/portal/registry/my-offices/{foreign.id}/").status_code == 403
    for route in (
        "persons/",
        "legal_entities/",
        "ownership/",
        "representatives/",
        "occupants/",
        "committee/",
        "exchange/",
    ):
        assert client.get("/portal/registry/" + route).status_code == 403, route
    post(
        client,
        "persons/new/",
        {"reference": "DENIED", "first_name": "Persona", "last_name": "Sintética"},
        expected=403,
    )
    assert not PersonRecord.objects.filter(reference="DENIED").exists()
    result = client.get("/api/v1/registry/my-offices/")
    assert result.status_code == 200 and result.json()["count"] == 1
    assert "no-store" in result["Cache-Control"]
    assert client.get(f"/api/v1/registry/my-offices/{foreign.id}/").status_code == 403
    assert client.get("/api/v1/registry/my-offices/?user=other").status_code == 400
    assert client.post("/api/v1/registry/my-offices/", {}).status_code == 403
    post(client, "visibility/", {"email": True}, expected=200)
    preference = DirectoryVisibilityPreference.objects.get(membership=membership)
    assert preference.email and not preference.phone and not preference.offices
    services.revise_relationship(
        admin, "ownership", relation.id, reason="Fin de prueba", ends_at=timezone.now()
    )
    assert client.get("/api/v1/registry/my-offices/").json()["count"] == 0
    assert client.get(f"/api/v1/registry/my-offices/{office.id}/").status_code == 403


def test_REWEB_003_all_exchange_downloads_private_preview_and_atomic_result(
    django_capture_on_commit_callbacks: Any, client: Client
) -> None:
    admin = administrator(django_capture_on_commit_callbacks)
    building = building_for(admin)
    bind_client(client, admin)
    for mode in workbooks.LABELS:
        route = f"exchange/{mode}/"
        assert client.get("/portal/registry/" + route).status_code == 200
        response = post(
            client, route, {"action": "template", "building_id": building.id}, expected=200
        )
        assert response["Content-Type"].endswith("spreadsheetml.sheet")
        assert workbooks.filename(mode) in response["Content-Disposition"]
    data = workbooks.write_workbook(
        "integral", admin.institution_id, building_id=building.id, rows=integral_rows(building.id)
    )
    response = post(
        client,
        "exchange/integral/",
        {
            "action": "simulate",
            "building_id": building.id,
            "file": SimpleUploadedFile("synthetic.xlsx", data),
        },
    )
    receipt = RegistryImportReview.objects.latest("created_at")
    assert response.url.endswith(f"reviews/{receipt.id}/")
    assert client.get(response.url).status_code == 200
    applied = post(client, f"reviews/{receipt.id}/", {})
    assert client.get(applied.url).status_code == 200
    for action in ("compatible", "current", "history"):
        response = post(client, "exchange/persons/", {"action": action}, expected=200)
        assert response["Content-Type"].endswith("spreadsheetml.sheet")
    invalid = workbooks.write_workbook(
        "persons", admin.institution_id, rows={"persons": [{**person_row("BAD"), "first_name": ""}]}
    )
    post(
        client,
        "exchange/persons/",
        {"action": "simulate", "file": SimpleUploadedFile("bad.xlsx", invalid)},
    )
    receipt = RegistryImportReview.objects.latest("created_at")
    response = client.get(f"/portal/registry/reviews/{receipt.id}/")
    assert response.status_code == 200 and b"No aplicable" in response.content


def test_LINK_002_explicit_invitation_reuses_registry_profile_without_bulk_invites(
    django_capture_on_commit_callbacks: Any, client: Client
) -> None:
    admin = administrator(django_capture_on_commit_callbacks)
    item = person(admin, email="registry-invite@example.test")
    profile_id = item.profile_id
    bind_client(client, admin)
    assert client.get(f"/portal/registry/persons/{item.id}/invite/").status_code == 200
    with django_capture_on_commit_callbacks(execute=True):
        post(client, f"persons/{item.id}/invite/", {"roles": ["OWNER"]})
    item.refresh_from_db()
    assert item.profile_id == profile_id and item.profile.user_id is not None
    membership = InstitutionMembership.objects.get(
        user_id=item.profile.user_id, institution_id=admin.institution_id
    )
    assert Invitation.objects.filter(membership=membership, state="ISSUED").exists()
    assert item.profile.user.account_state == "PENDING_ACTIVATION"
    post(client, f"persons/{item.id}/invite/", {"roles": ["SYSTEM_ADMIN"]}, expected=200)
