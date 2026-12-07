"""HTTP mutations exercise service authorization, persisted outcomes and immediate revocation."""

import io
from datetime import timedelta
from pathlib import Path
from typing import Any

import pyotp
import pytest
from apps.core.models import User
from apps.identity import real_estate
from apps.identity.administrators import administrative_status
from apps.identity.directory import assign_role
from apps.identity.mfa import enrollment_secret
from apps.identity.models import (
    AdministratorAppointment,
    AdministratorDutyPeriod,
    Company,
    ImportReview,
    Invitation,
    MfaCredential,
    PersonProfile,
    PortalSession,
    ProfessionalProfile,
    RoleAssignment,
    StaffAssignment,
)
from apps.identity.views import member_choices
from apps.real_estate.models import Building, Campus, Floor, Office
from cryptography.fernet import Fernet
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client
from django.utils import timezone

from tests.identity_helpers import activate, context_for, enroll, last_link
from tests.test_identity_authentication import captured_invitation
from tests.test_identity_directory import administrator, invite
from tests.test_identity_foundation import generated_password
from tests.test_identity_real_estate import bind_client, building_for, workbook

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def private_capture(settings: Any, tmp_path: Path) -> None:
    settings.IDENTITY_ENCRYPTION_KEYS = Fernet.generate_key().decode("ascii")
    settings.IDENTITY_PRIVATE_ROOT = tmp_path / "private"


def post(client: Client, path: str, data: dict[str, Any], status: int = 302) -> Any:
    response = client.post("/portal/" + path, {"confirm": True, **data})
    assert response.status_code == status, path
    return response


def date(value: Any) -> str:
    return timezone.localtime(value).strftime("%Y-%m-%dT%H:%M:%S")


def test_WEB_admin_invitation_role_profile_and_lifecycle_mutations(
    client: Client,
    django_capture_on_commit_callbacks: Any,
) -> None:
    capture = django_capture_on_commit_callbacks
    context = administrator(capture)
    bind_client(client, context)
    with capture(execute=True):
        post(client, "admin/invitations/", {"email": "pending@example.test", "roles": ["OWNER"]})
    invitation = Invitation.objects.get(recipient_email="pending@example.test")
    route = f"admin/invitations/{invitation.id}/"
    assert client.get("/portal/" + route).status_code == 200
    with capture(execute=True):
        post(client, route, {"action": "resend"})
    invitation.refresh_from_db()
    assert invitation.state == "REVOKED"
    newer = Invitation.objects.get(recipient_email="pending@example.test", state="ISSUED")
    post(client, f"admin/invitations/{newer.id}/", {"action": "revoke"})
    assert Invitation.objects.get(id=newer.id).state == "REVOKED"
    user, member = invite(context, capture)
    target = Client()
    bind_client(target, context_for(user, member))
    detail = f"admin/users/{user.id}/"
    assert client.get("/portal/" + detail).status_code == 200
    assert client.get("/portal/" + detail + "edit/").status_code == 200
    post(
        client,
        detail + "edit/",
        {
            "first_name": "Nombre sintético",
            "last_name": "Actualizado",
            "primary_phone": "5550000001",
        },
    )
    assert PersonProfile.objects.get(user=user).last_name == "Actualizado"
    post(
        client,
        "admin/roles/",
        {
            "membership_id": str(member.id),
            "role_code": "COMMITTEE_MEMBER",
            "scope_type": "institution",
        },
    )
    assignment = RoleAssignment.objects.get(membership=member, role__code="COMMITTEE_MEMBER")
    # DEC-031 adds an explicit current appointment; the prior lifecycle assertions remain.
    from apps.real_estate_relationships.services import appoint_committee

    assert target.get("/portal/admin/real-estate/").status_code == 403
    appoint_committee(
        context,
        reference="SYN-WEB-COM",
        membership_id=member.id,
        position="MEMBER",
        starts_at=timezone.now(),
        reason="Regresión web DEC-031",
    )
    assert target.get("/portal/admin/real-estate/").status_code == 200
    revoke = f"admin/roles/{assignment.id}/revoke/"
    assert client.get("/portal/" + revoke).status_code == 200
    post(client, revoke, {})
    assert target.get("/portal/admin/real-estate/").status_code == 403
    post(client, detail, {"action": "sessions"})
    assert target.get("/portal/").status_code == 302
    for state in ["SUSPENDED", "DEACTIVATED", "ACTIVE"]:
        post(client, detail, {"action": state})
        user.refresh_from_db()
        assert user.account_state == state
    assert RoleAssignment.objects.get(id=assignment.id).ends_at <= timezone.now()


def test_WEB_organization_staff_and_professional_profile(
    client: Client,
    django_capture_on_commit_callbacks: Any,
) -> None:
    capture = django_capture_on_commit_callbacks
    context = administrator(capture)
    bind_client(client, context)
    for route in ["companies", "service-areas", "specialties"]:
        post(
            client, f"admin/{route}/", {"code": "SYN", "name": "Catálogo sintético", "active": True}
        )
    company = Company.objects.get()
    from apps.identity.models import ServiceArea, Specialty

    area, specialty = ServiceArea.objects.get(), Specialty.objects.get()
    company_route = f"admin/companies/{company.id}/"
    assert client.get("/portal/" + company_route).status_code == 200
    post(
        client, company_route, {"code": company.code, "name": "Empresa actualizada", "active": True}
    )
    doctor, member = invite(context, capture, "DOCTOR")
    post(
        client,
        "admin/staff/",
        {
            "membership_id": str(member.id),
            "company_id": str(company.id),
            "area_id": str(area.id),
            "is_manager": True,
        },
    )
    assignment = StaffAssignment.objects.get()
    stop_route = f"admin/staff/{assignment.id}/end/"
    assert client.get("/portal/" + stop_route).status_code == 200
    post(client, stop_route, {})
    assert StaffAssignment.objects.get(id=assignment.id).ends_at is not None
    ordinary = context_for(doctor, member)
    bind_client(client, ordinary)
    post(
        client,
        "profile/",
        {
            "first_name": "Doctora",
            "last_name": "Sintética",
            "primary_phone": "5550000002",
        },
        status=200,
    )
    post(client, "profile/professional/", {"primary_specialty_id": str(specialty.id)})
    assert ProfessionalProfile.objects.get(membership=member).primary_specialty_id == specialty.id
    assign_role(context, member.id, "AREA_MANAGER", scope_type="service_area", scope_id=area.id)
    assert all("@" not in label for _, label in member_choices(ordinary))
    assert client.get("/portal/admin/staff/").status_code == 200
    assert client.get("/portal/admin/users/").status_code == 403


def test_WEB_administrative_calendar_edit_cancel_alert_and_vacation(
    client: Client,
    django_capture_on_commit_callbacks: Any,
) -> None:
    capture = django_capture_on_commit_callbacks
    context = administrator(capture)
    user, member = invite(context, capture, "SYSTEM_ADMIN")
    enroll(user)
    bind_client(client, context)
    now = timezone.now()
    post(
        client,
        "admin/administrators/",
        {
            "membership_id": str(member.id),
            "reason": "Nombramiento sintético",
            "ends_at": date(now + timedelta(days=6)),
        },
    )
    appointment = AdministratorAppointment.objects.get(membership=member)
    post(
        client,
        "admin/administrators/duties/",
        {
            "appointment_id": str(appointment.id),
            "reason": "Turno sintético futuro",
            "starts_at": date(now + timedelta(days=4)),
            "ends_at": date(now + timedelta(days=5)),
        },
    )
    duty = AdministratorDutyPeriod.objects.get(appointment=appointment)
    edit_route = f"admin/administrators/duties/{duty.id}/"
    assert client.get("/portal/" + edit_route).status_code == 200
    post(
        client,
        edit_route,
        {
            "starts_at": date(now + timedelta(days=3)),
            "ends_at": date(now + timedelta(days=5)),
            "reason": "Cambio sintético autorizado",
        },
    )
    assert administrative_status(context)["alerts"]
    assert "Vencimientos en los próximos siete días" in client.get("/portal/").content.decode()
    post(
        client,
        edit_route,
        {
            "starts_at": date(now + timedelta(days=3)),
            "ends_at": date(now + timedelta(days=5)),
            "reason": "Cancelación sintética",
            "cancel": True,
        },
    )
    assert not AdministratorDutyPeriod.objects.get(id=duty.id).is_active
    original = AdministratorDutyPeriod.objects.get(
        appointment__membership__user_id=context.actor_id
    )
    post(
        client,
        "admin/administrators/vacation/",
        {
            "duty_id": str(original.id),
            "substitute_id": str(appointment.id),
            "starts_at": date(now + timedelta(days=1)),
            "ends_at": date(now + timedelta(days=2)),
            "reason": "Vacaciones sintéticas con suplencia",
        },
    )
    assert AdministratorDutyPeriod.objects.filter(substitute_for=original.appointment).exists()
    end_route = f"admin/administrators/{appointment.id}/end/"
    assert client.get("/portal/" + end_route).status_code == 200
    post(
        client, end_route, {"ends_at": date(now + timedelta(days=3)), "reason": "Término sintético"}
    )
    assert AdministratorAppointment.objects.get(id=appointment.id).ends_at < now + timedelta(days=4)


def test_WEB_password_email_reauthentication_and_session_revocation(
    client: Client,
    django_capture_on_commit_callbacks: Any,
) -> None:
    capture = django_capture_on_commit_callbacks
    captured_invitation(capture)
    old_password = generated_password()
    user = activate(last_link("invitation"), old_password)
    with capture(execute=True):
        post(client, "password/reset/", {"email": user.email}, status=200)
    password = generated_password()
    post(
        client,
        "password/reset/confirm/",
        {"token": last_link("password_reset"), "password": password},
        status=200,
    )
    user.refresh_from_db()
    assert user.check_password(password) and not user.check_password(old_password)
    post(client, "login/", {"email": user.email, "password": password})
    prior = client.session.session_key
    post(client, "reauthenticate/", {"password": password}, status=200)
    assert prior != client.session.session_key
    with capture(execute=True):
        post(client, "profile/email/", {"email": "new-main@example.test"}, status=200)
    post(client, "profile/email/confirm/", {"token": last_link("email_change")}, status=200)
    user.refresh_from_db()
    assert user.email == "new-main@example.test"
    assert not PortalSession.objects.filter(user=user, revoked_at__isnull=True).exists()
    post(client, "login/", {"email": user.email, "password": password})
    new_password = generated_password()
    post(client, "password/change/", {"old_password": password, "new_password": new_password})
    post(client, "login/", {"email": user.email, "password": new_password})
    post(client, "sessions/", {})
    assert client.get("/portal/").status_code == 302


def test_WEB_recovery_restricts_access_until_factor_replacement_and_optional_disable(
    client: Client,
    django_capture_on_commit_callbacks: Any,
    monkeypatch: Any,
) -> None:
    captured_invitation(django_capture_on_commit_callbacks)
    password = generated_password()
    user = activate(last_link("invitation"), password)
    _, codes = enroll(user)
    post(client, "login/", {"email": user.email, "password": password})
    response = post(client, "mfa/", {"code": codes[0], "recovery": True})
    assert response["Location"] == "/portal/mfa/setup/"
    assert "portal_session" not in client.session
    assert client.get("/portal/mfa/qr/").status_code == 400
    assert client.get("/portal/mfa/setup/").status_code == 200
    user.refresh_from_db()
    secret = enrollment_secret(client.session["mfa_enrollment"], user)
    post(client, "mfa/setup/", {"code": pyotp.TOTP(secret).now()}, status=200)
    assert client.get("/portal/").status_code == 200
    post(client, "mfa/recovery-codes/", {}, status=200)
    assert client.get("/portal/").status_code == 302
    post(client, "login/", {"email": user.email, "password": password})
    future = timezone.now() + timedelta(seconds=31)
    monkeypatch.setattr(timezone, "now", lambda: future)
    post(client, "mfa/", {"code": pyotp.TOTP(secret).at(future)})
    post(client, "mfa/disable/", {})
    assert MfaCredential.objects.get(user=user).enabled_at is None
    post(client, "login/", {"email": user.email, "password": password})
    assert client.get("/portal/").status_code == 200


def test_WEB_catalog_mutations_keep_uuid_and_authorized_audit_export(
    client: Client,
    django_capture_on_commit_callbacks: Any,
) -> None:
    context = administrator(django_capture_on_commit_callbacks)
    bind_client(client, context)
    root = "admin/real-estate/"
    post(
        client,
        root + "campus/new/",
        {
            "parent_id": str(context.institution_id),
            "code": "WEB",
            "name": "Sede sintética",
        },
    )
    campus = Campus.objects.get()
    post(
        client,
        root + "building/new/",
        {"parent_id": str(campus.id), "code": "WEB", "name": "Edificio sintético"},
    )
    building = Building.objects.get()
    for number in [1, 2]:
        post(
            client,
            root + "floor/new/",
            {
                "parent_id": str(building.id),
                "code": f"P{number}",
                "name": "Piso sintético",
                "sort_order": number,
            },
        )
    first, second = Floor.objects.order_by("sort_order")
    post(client, root + "office/new/", {"parent_id": str(first.id), "identifier": "WEB-01"})
    office = Office.objects.get()
    route = root + f"office/{office.id}/"
    for action in ["edit", "rename", "move", "status"]:
        assert client.get("/portal/" + route + action + "/").status_code == 200
    post(client, route + "edit/", {"description": "Descripción sintética actualizada"})
    post(client, route + "rename/", {"identifier": "WEB-02"})
    post(client, route + "move/", {"floor_id": str(second.id)})
    post(client, route + "status/", {})
    office.refresh_from_db()
    assert office.identifier == "WEB-02" and office.floor_id == second.id and not office.is_active
    response = post(client, "admin/audit/", {}, status=200)
    assert response["Content-Type"] == "application/json"
    events = response.json()
    assert events and all(row["actor_id"] in [None, str(context.actor_id)] for row in events)
    assert all("password" not in row["metadata"] for row in events)


def test_EXCEL_preview_rejects_changed_catalog_before_showing_differences(
    django_capture_on_commit_callbacks: Any,
    tmp_path: Path,
) -> None:
    context = administrator(django_capture_on_commit_callbacks)
    building = building_for(context)
    receipt = real_estate.prepare_import(context, building.id, workbook(tmp_path / "sample.xlsx"))
    real_estate.modify(context, "floor", building.floors.get().id, "update", name="Piso modificado")
    with pytest.raises(ValidationError, match="catálogo cambió"):
        real_estate.readable_review(context, receipt.id)
    assert not Office.objects.exists()


def test_EXCEL_expired_cleanup_is_confined_confirmed_and_preserves_receipts(
    django_capture_on_commit_callbacks: Any,
    tmp_path: Path,
    monkeypatch: Any,
    settings: Any,
) -> None:
    context = administrator(django_capture_on_commit_callbacks)
    building = building_for(context)
    receipt = real_estate.prepare_import(context, building.id, workbook(tmp_path / "sample.xlsx"))
    path = real_estate.upload_path(receipt.id)
    protected = Path(settings.IDENTITY_PRIVATE_ROOT) / "retained-evidence.json"
    protected.write_text("synthetic evidence", encoding="utf-8")
    future = receipt.expires_at + timedelta(seconds=1)
    monkeypatch.setattr(timezone, "now", lambda: future)
    output = io.StringIO()
    call_command("purge_expired_imports", stdout=output)
    assert "dry-run" in output.getvalue() and path.exists()
    with pytest.raises(CommandError):
        call_command("purge_expired_imports", apply=True, stdout=output)
    call_command("purge_expired_imports", apply=True, confirm=True, stdout=output)
    assert not path.exists() and protected.exists()
    assert ImportReview.objects.get(id=receipt.id).purged_at is not None
    assert User.objects.filter(id=context.actor_id).exists()
