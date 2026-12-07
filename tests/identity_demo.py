"""Reproducible synthetic browser fixtures; never an operational shared account."""

import json
from datetime import timedelta
from pathlib import Path
from typing import Any
from unittest.mock import patch

from apps.core.models import User
from apps.identity.accounts import change_account_state, invite_user, issue_invitation
from apps.identity.administrators import appoint, schedule_duty, schedule_vacation
from apps.identity.directory import assign_staff, save_catalog, save_professional_profile
from apps.identity.local_files import private_write
from apps.identity.models import (
    AdministratorDutyPeriod,
    InstitutionMembership,
    Invitation,
)
from apps.identity.provisioning import bootstrap_administrator
from apps.real_estate.excel import write_template
from apps.real_estate.services import LocalContext, create_entity
from django.core.exceptions import ValidationError
from django.db import DatabaseError, connection
from django.utils import timezone

from tests.identity_helpers import activate, context_for, enroll, last_link
from tests.test_identity_foundation import generated_password


def seed_demo(directory: Path) -> dict[str, Any]:
    if (
        not connection.settings_dict["NAME"].startswith(("f12_demo_", "f13_demo_"))
        or User.objects.exists()
    ):
        raise ValidationError("La demostración requiere una base sintética nueva y vacía.")
    institution = create_entity(
        "institution", context=LocalContext(), code="SYN-F12", name="CMC · Institución sintética"
    )
    bootstrap_administrator(institution.id, "admin@example.test", confirmed=True)
    admin_password = generated_password()
    admin = activate(last_link("invitation"), admin_password)
    secret, _ = enroll(admin)
    member = InstitutionMembership.objects.get(user=admin)
    context = context_for(admin, member, mfa=True)
    users = {
        "admin": {
            "id": str(admin.id),
            "email": admin.email,
            "password": admin_password,
            "secret": secret,
        }
    }
    members = {}
    now = timezone.now()
    for label, roles in [
        ("doctor", ["DOCTOR"]),
        ("owner", ["OWNER"]),
        ("staff", ["SERVICE_STAFF"]),
        ("manager", ["AREA_MANAGER"]),
        ("committee", ["COMMITTEE_MEMBER"]),
        ("publisher", ["PUBLISHER"]),
        ("multiple", ["DOCTOR", "OWNER"]),
        ("suspended", ["OWNER"]),
        ("admin2", ["SYSTEM_ADMIN"]),
        ("admin3", ["SYSTEM_ADMIN"]),
        ("reserve", ["SYSTEM_ADMIN"]),
    ]:
        invitation = invite_user(context, f"{label}@example.test", roles)
        password = generated_password()
        user = activate(last_link("invitation"), password)
        user.profile.first_name = label.capitalize()
        user.profile.save(update_fields=["first_name", "updated_at"])
        members[label] = invitation.membership
        users[label] = {"id": str(user.id), "email": user.email, "password": password}
        if "COMMITTEE_MEMBER" in roles:
            from apps.real_estate_relationships.services import appoint_committee

            appoint_committee(
                context,
                reference="SYN-COM",
                membership_id=invitation.membership_id,
                position="MEMBER",
                starts_at=now,
                reason="Demostración DEC-031",
            )
        if "SYSTEM_ADMIN" in roles:
            users[label]["secret"], _ = enroll(user)
            appointment = appoint(
                context, invitation.membership_id, reason="Nombramiento sintético de validación"
            )
            users[label]["appointment_id"] = str(appointment.id)
            if label != "reserve":
                schedule_duty(
                    context,
                    appointment.id,
                    reason="Periodo sintético de validación",
                    ends_at=now + timedelta(days=6),
                )
    main_duty = AdministratorDutyPeriod.objects.get(appointment__membership=member)
    from uuid import UUID

    schedule_vacation(
        context,
        main_duty.id,
        UUID(users["reserve"]["appointment_id"]),
        starts_at=now + timedelta(days=1),
        ends_at=now + timedelta(days=2),
        reason="Vacaciones sintéticas con suplencia",
    )
    conflict = False
    try:
        schedule_duty(
            context,
            UUID(users["reserve"]["appointment_id"]),
            reason="Conflicto sintético de cuatro habilitados",
            ends_at=now + timedelta(hours=2),
        )
    except ValidationError, DatabaseError:
        conflict = True
    if not conflict:
        raise AssertionError("Expected administrative conflict was accepted")
    specialty = save_catalog(context, "specialty", code="SYN-ESP", name="Especialidad sintética")
    company = save_catalog(
        context, "company", code="SYN-EMP", name="Empresa sintética de servicios"
    )
    area = save_catalog(
        context, "service_area", code="SYN-AREA", name="Área sintética de mantenimiento"
    )
    for label in ["doctor", "multiple"]:
        save_professional_profile(
            context_for(members[label].user, members[label]), specialty.id, []
        )
    for label in ["staff", "manager"]:
        assign_staff(context, members[label].id, company.id, area.id, is_manager=label == "manager")
    change_account_state(context, members["suspended"].user_id, "SUSPENDED")
    pending = invite_user(context, "activation@example.test", ["OWNER"])
    users["activation"] = {
        "email": "activation@example.test",
        "password": generated_password(),
        "token": last_link("invitation"),
    }
    expired = invite_user(context, "expired@example.test", ["OWNER"])
    with patch.object(timezone, "now", return_value=now - timedelta(days=4)):
        expired = issue_invitation(expired.membership, ["OWNER"], context=context)
    other = create_entity(
        "institution", context=LocalContext(), code="SYN-OTHER", name="Otra institución sintética"
    )
    outsider = User.objects.create_user(
        "outsider@example.test", is_active=False, account_state="PENDING_ACTIVATION"
    )
    other_member = InstitutionMembership.objects.create(user=outsider, institution_id=other.id)
    issue_invitation(other_member, ["OWNER"])
    other_password = generated_password()
    outsider = activate(last_link("invitation"), other_password)
    users["outsider"] = {
        "id": str(outsider.id),
        "email": outsider.email,
        "password": other_password,
    }
    campus = create_entity(
        "campus", parent=institution, context=LocalContext(), code="SYN", name="Sede sintética"
    )
    building = create_entity(
        "building", parent=campus, context=LocalContext(), code="SYN", name="Torre sintética"
    )
    floors = []
    for number in [1, 2]:
        floors.append(
            create_entity(
                "floor",
                parent=building,
                context=LocalContext(),
                code=f"P{number}",
                name=f"Piso sintético {number}",
                sort_order=number,
            )
        )
    create_entity(
        "office",
        parent=floors[0],
        context=LocalContext(),
        identifier="SYN-001",
        description="Descripción sintética anterior",
    )
    for name, rows in [
        (
            "valid",
            [
                ("P1", "SYN-001", "Descripción sintética posterior", "Sí"),
                ("P2", "SYN-002", "Alta sintética", "Sí"),
            ],
        ),
        ("invalid", [("NO-EXISTE", "SYN-003", "Error sintético de piso", "Sí")]),
        (
            "performance",
            [("P1", f"PERF-{n:03}", "Descripción sintética de medición", "Sí") for n in range(250)],
        ),
    ]:
        write_template(directory / f"{name}.xlsx", [("P1", "Piso 1"), ("P2", "Piso 2")], rows=rows)
    payload = {
        "database": connection.settings_dict["NAME"],
        "users": users,
        "institution_id": str(institution.id),
        "building_id": str(building.id),
        "pending_invitation_id": str(pending.id),
        "expired_invitation_id": str(expired.id),
        "duty_id": str(main_duty.id),
    }
    private_write(directory / "browser-fixture.json", json.dumps(payload).encode())
    return {
        "database": payload["database"],
        "institution_id": str(institution.id),
        "users": User.objects.count(),
        "expired_invitation": Invitation.objects.get(id=expired.id).expires_at < now,
        "administrative_conflict_rejected": conflict,
        "synthetic_only": True,
    }
