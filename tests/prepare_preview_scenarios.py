"""One-time synthetic enrichment of a new Preview clone, never ordinary startup."""


def main() -> None:
    import json
    import os
    import sys
    from datetime import timedelta
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(root), str(root / "backend")]
    from scripts.preview_state import validate_reference, write_json

    value = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    if value["state"] != "PREPARING":
        raise ValueError("Only a new unfinished Preview may be enriched")
    validate_reference({**value, "state": "PREPARED"})
    if os.environ.get("DATABASE_NAME") != value["database"]:
        raise ValueError("Preview preparation requires the exact new reference")
    import django

    django.setup()
    from apps.core.models import User
    from apps.identity.accounts import invite_user, issue_invitation
    from apps.identity.administrators import schedule_duty
    from apps.identity.directory import assign_staff
    from apps.identity.models import (
        AdministratorAppointment,
        AdministratorDutyPeriod,
        Company,
        InstitutionMembership,
        RoleAssignment,
        ServiceArea,
    )
    from django.utils import timezone

    from tests.identity_helpers import activate, context_for, last_link
    from tests.test_identity_foundation import generated_password

    directory = Path(value["directory"])
    path = directory / "browser-document-fixture.json"
    fixture = json.loads(path.read_text(encoding="utf-8"))
    users = fixture["users"]
    actors = {}
    for label in ("admin", "admin2", "admin3"):
        user = User.objects.get(id=users[label]["id"])
        actors[label] = context_for(user, InstitutionMembership.objects.get(user=user), mfa=True)
    end = timezone.now() + timedelta(days=90)
    for label, author in (("admin2", "admin3"), ("admin3", "admin2")):
        appointment = AdministratorAppointment.objects.get(
            membership__user_id=users[label]["id"], is_active=True
        )
        duty = AdministratorDutyPeriod.objects.filter(
            appointment=appointment, is_active=True
        ).latest("starts_at")
        if duty.ends_at is not None and duty.ends_at < end:
            schedule_duty(
                actors[author],
                appointment.id,
                starts_at=max(duty.ends_at, timezone.now()),
                ends_at=end,
                reason="Continuidad sintética Preview 0.1 por 90 días; autorización separada.",
            )
    # A distinct cleaner retains service-staff powers; no invented business role.
    invite_user(actors["admin2"], "cleaner@example.test", ["SERVICE_STAFF"])
    password = generated_password()
    cleaner = activate(last_link("invitation"), password)
    member = InstitutionMembership.objects.get(user=cleaner)
    area = ServiceArea.objects.get(institution_id=value["institution_id"], code="CLEAN")
    company = Company.objects.filter(institution_id=value["institution_id"], is_active=True).first()
    assert company is not None
    assign_staff(actors["admin2"], member.id, company.id, area.id, is_manager=False)
    users["cleaner"] = {"id": str(cleaner.id), "email": cleaner.email, "password": password}
    pending = User.objects.filter(
        email=users["activation"]["email"], account_state="PENDING_ACTIVATION"
    ).first()
    if pending:
        invitation = issue_invitation(
            InstitutionMembership.objects.get(user=pending), ["OWNER"], context=actors["admin2"]
        )
    else:
        invitation = invite_user(actors["admin2"], "pending-preview@example.test", ["OWNER"])
    users["activation"] = {
        "id": str(invitation.membership.user_id),
        "email": invitation.membership.user.email,
        "password": generated_password(),
        "token": last_link("invitation"),
    }
    scenarios = {
        "doctor": "Médico ocupante: consultorios, incidencias y documentos autorizados.",
        "owner": "Propietario no médico: titularidad y lectura documental.",
        "multiple": "Médico propietario y representante, con varios consultorios.",
        "staff": "Personal de mantenimiento de su área.",
        "cleaner": "Personal de limpieza de su área.",
        "manager": "Responsable de mantenimiento y editor documental.",
        "receiver": "Responsable receptor del área de limpieza.",
        "coordinator": "Coordinación de tickets y custodia documental.",
        "supervisor": "Supervisión de tickets y documentos; aprobación documental.",
        "committee": "Comité: supervisión autorizada sin administración técnica.",
        "publisher": "Publicación documental; separado del aprobador.",
        "suspended": "Cuenta suspendida para verificar acceso denegado.",
        "activation": "Persona pendiente de activación mediante invitación local.",
        "outsider": "Persona de otra institución: denegación del ámbito principal.",
        "reserve": "Administrador suplente; su nombramiento no equivale a habilitación vigente.",
    }
    for label, account in users.items():
        user = User.objects.get(id=account["id"])
        account["initial_roles"] = list(
            RoleAssignment.objects.filter(membership__user=user, is_active=True)
            .values_list("role__code", flat=True)
            .distinct()
        ) or (["OWNER"] if label == "activation" else [])
        account["scenario"] = scenarios.get(
            label, "Administración técnica; sin acceso de negocio por este rol."
        )
        account["validity_note"] = (
            f"Admin2/admin3: continuidad hasta {end.date().isoformat()} UTC. "
            "Suplente sujeto a habilitación; permisos se revalidan en cada operación."
        )
        account["initial_password_matches"] = user.check_password(account["password"])
    fixture["preview"] = {
        "instance_id": value["instance_id"],
        "origin": value["origin"],
        "prepared_at_utc": timezone.now().isoformat(),
        "continuity_until_utc": end.isoformat(),
    }
    write_json(path, fixture, replace=True)
    write_json(
        directory / "scenario-manifest.json",
        {
            "instance_id": value["instance_id"],
            "users": {
                label: {
                    key: account[key]
                    for key in ("id", "initial_roles", "scenario", "initial_password_matches")
                }
                for label, account in users.items()
            },
            "continuity_until_utc": end.isoformat(),
        },
    )
    print(
        "Escenarios sintéticos Preview preparados; credenciales únicamente en su archivo privado."
    )


if __name__ == "__main__":
    main()
