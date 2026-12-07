from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from apps.identity.accounts import change_account_state, invite_user, revoke_sessions
from apps.identity.administrators import (
    appoint,
    change_duty,
    end_appointment,
    schedule_duty,
    schedule_vacation,
)
from apps.identity.authorization import require_permission
from apps.identity.directory import (
    assign_role,
    assign_staff,
    end_staff,
    profile_readiness,
    revoke_role,
    save_catalog,
    save_contact,
    save_professional_profile,
    update_membership,
    update_profile,
)
from apps.identity.models import (
    AdministratorDutyPeriod,
    ContactMethod,
    InstitutionMembership,
    ProfessionalSpecialty,
    RoleAssignment,
)
from cryptography.fernet import Fernet
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError
from django.utils import timezone

from tests.identity_helpers import activate, context_for, enroll, last_link
from tests.test_identity_authentication import captured_invitation

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def private_capture(settings: Any, tmp_path: Path) -> None:
    settings.IDENTITY_ENCRYPTION_KEYS = Fernet.generate_key().decode("ascii")
    settings.IDENTITY_PRIVATE_ROOT = tmp_path / "private"


def administrator(capture: Any) -> Any:
    invitation = captured_invitation(capture, "SYSTEM_ADMIN")
    user = activate(last_link("invitation"))
    enroll(user)
    return context_for(user, invitation.membership, mfa=True)


def invite(
    context: Any, capture: Any, role: str = "OWNER", email: str = "synthetic@example.test"
) -> Any:
    with capture(execute=True):
        invitation = invite_user(context, email, [role])
    user = activate(last_link("invitation"))
    return user, invitation.membership


def test_IDN_profiles_contacts_and_informational_contact_rules(
    django_capture_on_commit_callbacks: Any,
) -> None:
    admin = administrator(django_capture_on_commit_callbacks)
    user, membership = invite(admin, django_capture_on_commit_callbacks)
    context = context_for(user, membership)
    profile = update_profile(
        context, first_name="Ejemplo", last_name="Sintético", primary_phone="+52 555 000 0000"
    )
    assert profile.user_id == user.id
    contact = save_contact(context, kind="email", value="  EXTRA@EXAMPLE.TEST ")
    assert contact.value == "extra@example.test" and not contact.notification_authorized
    with pytest.raises(ValidationError):
        save_contact(
            context,
            kind="email",
            value=contact.value,
            notification_authorized=True,
            identifier=contact.id,
        )
    save_contact(context, kind="email", value=contact.value, active=False, identifier=contact.id)
    assert ContactMethod.objects.get(id=contact.id).is_active is False
    with pytest.raises(PermissionDenied):
        update_profile(
            context,
            first_name="X",
            last_name="Y",
            primary_phone="5550000000",
            user_id=admin.actor_id,
        )
    with pytest.raises(ValidationError):
        save_contact(context, kind="phone", value="invalid")


def test_ORG_doctor_owner_staff_and_catalog_scope(django_capture_on_commit_callbacks: Any) -> None:
    admin = administrator(django_capture_on_commit_callbacks)
    doctor, membership = invite(admin, django_capture_on_commit_callbacks, "DOCTOR")
    specialty = save_catalog(admin, "specialty", code="s1", name="Especialidad sintética")
    extra = save_catalog(admin, "specialty", code="s2", name="Especialidad adicional sintética")
    context = context_for(doctor, membership)
    assert profile_readiness(doctor, admin.institution_id)
    with pytest.raises(ValidationError):
        save_professional_profile(context, None, [])
    professional = save_professional_profile(context, specialty.id, [extra.id])
    assert not profile_readiness(doctor, admin.institution_id)
    save_professional_profile(context, specialty.id, [])
    assert (
        ProfessionalSpecialty.objects.get(profile=professional, specialty_id=extra.id).is_active
        is False
    )
    company = save_catalog(admin, "company", code="C1", name="Empresa sintética")
    area = save_catalog(admin, "service_area", code="A1", name="Área sintética")
    staff, staff_member = invite(
        admin, django_capture_on_commit_callbacks, "SERVICE_STAFF", "staff@example.test"
    )
    assert profile_readiness(staff, admin.institution_id)
    assignment = assign_staff(admin, staff_member.id, company.id, area.id, is_manager=True)
    assert not profile_readiness(staff, admin.institution_id)
    end_staff(admin, assignment.id)
    assert profile_readiness(staff, admin.institution_id)
    with pytest.raises(PermissionDenied):
        save_catalog(context, "company", code="UNAUTHORIZED", name="Empresa sintética")


def test_RBAC_self_assignment_revocation_and_membership_are_immediate(
    django_capture_on_commit_callbacks: Any,
) -> None:
    admin = administrator(django_capture_on_commit_callbacks)
    user, membership = invite(admin, django_capture_on_commit_callbacks)
    context = context_for(user, membership)
    with pytest.raises(ValidationError):
        assign_role(admin, InstitutionMembership.objects.get(user_id=admin.actor_id).id, "OWNER")
    role = assign_role(admin, membership.id, "COMMITTEE_MEMBER")
    from apps.real_estate_relationships.services import appoint_committee

    appoint_committee(
        admin,
        reference="SYN-COM",
        membership_id=membership.id,
        position="MEMBER",
        starts_at=timezone.now(),
        reason="Regresión DEC-031",
    )
    assert require_permission(context, "real_estate.view").unrestricted
    revoke_role(admin, role.id)
    with pytest.raises(PermissionDenied):
        require_permission(context, "real_estate.view")
    update_membership(admin, membership.id, active=False, ends_at=None)
    with pytest.raises(PermissionDenied):
        require_permission(context, "profile.view_self")


def test_IDN_suspension_reactivation_preserves_uuid_and_expired_roles(
    django_capture_on_commit_callbacks: Any,
) -> None:
    admin = administrator(django_capture_on_commit_callbacks)
    user, membership = invite(admin, django_capture_on_commit_callbacks)
    context = context_for(user, membership)
    role = assign_role(admin, membership.id, "COMMITTEE_MEMBER")
    revoke_role(admin, role.id)
    change_account_state(admin, user.id, "SUSPENDED")
    with pytest.raises(PermissionDenied):
        require_permission(context, "profile.view_self")
    change_account_state(admin, user.id, "ACTIVE")
    user.refresh_from_db()
    assert user.id == context.actor_id and user.is_active
    context = context_for(user, membership)
    with pytest.raises(PermissionDenied):
        require_permission(context, "real_estate.view")
    revoke_sessions(admin, user.id)
    with pytest.raises(PermissionDenied):
        require_permission(context, "profile.view_self")
    assert RoleAssignment.objects.get(id=role.id).ends_at


def test_ADM_vacation_substitute_and_return_without_losing_other_roles(
    django_capture_on_commit_callbacks: Any,
) -> None:
    admin = administrator(django_capture_on_commit_callbacks)
    user, membership = invite(admin, django_capture_on_commit_callbacks, "SYSTEM_ADMIN")
    enroll(user)
    appointment = appoint(admin, membership.id, reason="Nombramiento sintético")
    start = timezone.now() + timedelta(days=1)
    end = start + timedelta(days=3)
    original = AdministratorDutyPeriod.objects.get(appointment__membership__user_id=admin.actor_id)
    replacement = schedule_vacation(
        admin,
        original.id,
        appointment.id,
        starts_at=start,
        ends_at=end,
        reason="Vacaciones sintéticas",
    )
    assert replacement.ends_at == end and replacement.substitute_for_id == original.appointment_id
    periods = AdministratorDutyPeriod.objects.filter(appointment=original.appointment).order_by(
        "starts_at"
    )
    returning = periods.last()
    assert returning is not None and periods.count() == 2 and returning.starts_at == end
    # Administrative coverage cannot be cancelled while the principal is on vacation.
    with pytest.raises(DatabaseError):
        change_duty(admin, replacement.id, reason="Cancelación sintética", ends_at=end, cancel=True)
    assert require_permission(
        context_for(user, membership, mfa=True), "profile.view_self"
    ).unrestricted


def test_ADM_no_own_extension_retroactive_change_or_last_admin_loss(
    django_capture_on_commit_callbacks: Any,
) -> None:
    admin = administrator(django_capture_on_commit_callbacks)
    original = AdministratorDutyPeriod.objects.get(appointment__membership__user_id=admin.actor_id)
    with pytest.raises(ValidationError):
        schedule_duty(admin, original.appointment_id, reason="Ampliación propia sintética")
    with pytest.raises(ValidationError):
        change_duty(
            admin,
            original.id,
            starts_at=timezone.now() - timedelta(days=1),
            ends_at=None,
            reason="Cambio retroactivo sintético",
        )
    with pytest.raises(DatabaseError):
        end_appointment(admin, original.appointment_id, reason="Término sintético")
    assert AdministratorDutyPeriod.objects.get(id=original.id).ends_at is None
