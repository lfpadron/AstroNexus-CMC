"""Explicit policy provisioning and the one-time local administrative invitation."""

from datetime import datetime
from uuid import UUID

from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.core.models import User
from apps.real_estate.models import Institution

from .audit import identity_event
from .authorization import identity_transaction
from .models import (
    AdministratorAppointment,
    AdministratorDutyPeriod,
    InstitutionMembership,
    InstitutionPolicy,
    Invitation,
    Permission,
    Role,
    RoleAssignment,
    RolePermission,
)
from .policy import ALL_PERMISSIONS, ROLE_GRANTS, ROLE_LABELS


def seed_policy() -> None:
    """Add missing explicit grants; never silently reactivate a revoked grant."""
    permissions = {
        code: Permission.objects.get_or_create(code=code, defaults={"label": code})[0]
        for code in sorted(ALL_PERMISSIONS)
    }
    for code, grants in ROLE_GRANTS.items():
        role, _ = Role.objects.get_or_create(code=code, defaults={"label": ROLE_LABELS[code]})
        for grant in sorted(grants):
            RolePermission.objects.get_or_create(role=role, permission=permissions[grant])


def assign_initial_roles(
    membership: InstitutionMembership,
    codes: list[str],
    *,
    actor_id: UUID | None = None,
    starts_at: datetime | None = None,
) -> None:
    for code in sorted(set(codes)):
        if code not in ROLE_GRANTS:
            raise ValidationError("El rol solicitado no está definido.")
        role = Role.objects.get(code=code)
        if not RoleAssignment.objects.filter(
            membership=membership, role=role, is_active=True
        ).exists():
            assignment = RoleAssignment.objects.create(
                membership=membership,
                role=role,
                authorized_by_id=actor_id,
                starts_at=starts_at or timezone.now(),
            )
            identity_event(
                "role.assigned", assignment, membership.institution_id, actor_id=actor_id
            )


def bootstrap_administrator(
    institution_id: UUID, email: str, *, confirmed: bool, resend: bool = False
) -> Invitation:
    """No password or factor is preconfigured; access requires activation and TOTP."""
    from .accounts import issue_invitation
    from .mail import development_recipient

    if not confirmed:
        raise ValidationError("El bootstrap local requiere confirmación explícita.")
    email = development_recipient(email)
    with identity_transaction(institution_ids=[institution_id]):
        Institution.objects.get(id=institution_id, is_active=True)
        if AdministratorAppointment.objects.filter(
            membership__institution_id=institution_id
        ).exists():
            appointments = AdministratorAppointment.objects.filter(
                membership__institution_id=institution_id
            )
            if (
                resend
                and appointments.count() == 1
                and not InstitutionPolicy.objects.filter(
                    institution_id=institution_id, administrator_protection=True
                ).exists()
            ):
                pending = (
                    appointments.filter(
                        membership__user__email=email,
                        membership__user__account_state="PENDING_ACTIVATION",
                        authorized_by__isnull=True,
                        is_active=True,
                    )
                    .select_related("membership__user")
                    .first()
                )
                if pending:
                    return issue_invitation(pending.membership, ["SYSTEM_ADMIN"])
            raise ValidationError("Ya existe un nombramiento; utilice la administración vigente.")
        if User.objects.filter(email=email).exists():
            raise ValidationError("El bootstrap inicial requiere una identidad sintética nueva.")
        seed_policy()
        user = User.objects.create_user(email, is_active=False, account_state="PENDING_ACTIVATION")
        membership = InstitutionMembership.objects.create(user=user, institution_id=institution_id)
        InstitutionPolicy.objects.get_or_create(institution_id=institution_id)
        assign_initial_roles(membership, ["SYSTEM_ADMIN"])
        now = timezone.now()
        appointment = AdministratorAppointment.objects.create(
            membership=membership,
            starts_at=now,
            reason="Bootstrap local confirmado",
        )
        duty = AdministratorDutyPeriod.objects.create(
            appointment=appointment,
            starts_at=now,
            reason="Bootstrap local confirmado",
        )
        identity_event("admin.appointment_created", appointment, institution_id)
        identity_event("admin.duty_scheduled", duty, institution_id)
        return issue_invitation(membership, ["SYSTEM_ADMIN"])
