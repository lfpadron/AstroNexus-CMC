"""Institution-scoped profiles, contacts, roles and organization catalogs."""

import re
from datetime import datetime
from uuid import UUID

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.utils import timezone

from apps.core.models import User

from .audit import identity_event
from .authorization import (
    AccessContext,
    active_assignments,
    authorized,
    current_period,
    member_user,
)
from .models import (
    Company,
    ContactMethod,
    InstitutionMembership,
    PersonProfile,
    ProfessionalProfile,
    ProfessionalSpecialty,
    Role,
    RoleAssignment,
    ServiceArea,
    Specialty,
    StaffAssignment,
)


def phone(value: str) -> str:
    value = value.strip()
    if not re.fullmatch(r"[+0-9() .-]{7,32}", value) or sum(c.isdigit() for c in value) < 7:
        raise ValidationError("Indique un teléfono válido de 7 a 32 caracteres.")
    return value


def update_profile(
    context: AccessContext,
    *,
    first_name: str,
    last_name: str,
    primary_phone: str,
    user_id: UUID | None = None,
) -> PersonProfile:
    target = user_id or context.actor_id
    permission = "profile.update_self" if target == context.actor_id else "identity.update_user"
    with authorized(context, permission, target_users=[target]):
        user = member_user(context, target)
        profile, _ = PersonProfile.objects.get_or_create(user=user)
        profile.first_name, profile.last_name = first_name.strip(), last_name.strip()
        profile.primary_phone = phone(primary_phone)
        profile.full_clean()
        profile.save()
        identity_event("profile.updated", profile, context.institution_id, context=context)
        return profile


def save_contact(
    context: AccessContext,
    *,
    kind: str,
    value: str,
    label: str = "",
    active: bool = True,
    notification_authorized: bool = False,
    identifier: UUID | None = None,
) -> ContactMethod:
    with authorized(context, "contact.manage_self"):
        contact = (
            ContactMethod.objects.get(id=identifier, user_id=context.actor_id)
            if identifier
            else ContactMethod(user_id=context.actor_id)
        )
        normalized = value.strip().lower() if kind == "email" else phone(value)
        if kind == "email":
            validate_email(normalized)
        elif kind != "phone":
            raise ValidationError("Seleccione correo o teléfono.")
        if contact.value != normalized or contact.kind != kind:
            contact.verified_at = None
        contact.kind, contact.value, contact.label = kind, normalized, label.strip()
        contact.is_active, contact.notification_authorized = active, notification_authorized
        if notification_authorized and not contact.verified_at:
            raise ValidationError(
                "Un contacto informativo no autoriza notificaciones confidenciales."
            )
        contact.full_clean()
        contact.save()
        identity_event(
            "contact.updated" if identifier else "contact.created",
            contact,
            context.institution_id,
            context=context,
        )
        return contact


def assign_role(
    context: AccessContext,
    membership_id: UUID,
    role_code: str,
    *,
    scope_type: str = "institution",
    scope_id: UUID | None = None,
    starts_at: datetime | None = None,
    ends_at: datetime | None = None,
) -> RoleAssignment:
    with authorized(context, "identity.assign_role"):
        membership = InstitutionMembership.objects.get(
            id=membership_id, institution_id=context.institution_id
        )
        if membership.user_id == context.actor_id:
            raise ValidationError("No puede asignar ni ampliar sus propios roles.")
        start = starts_at or timezone.now()
        if starts_at and starts_at < timezone.now():
            raise ValidationError("No se permiten asignaciones retroactivas.")
        assignment = RoleAssignment(
            membership=membership,
            role=Role.objects.get(code=role_code),
            scope_type=scope_type,
            scope_id=scope_id,
            starts_at=start,
            ends_at=ends_at,
            authorized_by_id=context.actor_id,
        )
        assignment.full_clean()
        assignment.save()
        identity_event("role.assigned", assignment, context.institution_id, context=context)
        return assignment


def revoke_role(context: AccessContext, identifier: UUID) -> None:
    with authorized(context, "identity.revoke_role"):
        assignment = RoleAssignment.objects.get(
            id=identifier, membership__institution_id=context.institution_id
        )
        if assignment.starts_at > timezone.now():
            assignment.is_active = False
        else:
            assignment.ends_at = timezone.now()
        assignment.save(update_fields=["is_active", "ends_at", "updated_at"])
        identity_event("role.revoked", assignment, context.institution_id, context=context)


def update_membership(
    context: AccessContext, identifier: UUID, *, active: bool, ends_at: datetime | None
) -> None:
    with authorized(context, "identity.update_user"):
        membership = InstitutionMembership.objects.get(
            id=identifier, institution_id=context.institution_id
        )
        membership.is_active, membership.ends_at = active, ends_at
        membership.full_clean()
        membership.save(update_fields=["is_active", "ends_at", "updated_at"])
        identity_event("membership.updated", membership, context.institution_id, context=context)


def save_catalog(
    context: AccessContext,
    kind: str,
    *,
    code: str,
    name: str,
    description: str = "",
    active: bool = True,
    identifier: UUID | None = None,
) -> Company | ServiceArea | Specialty:
    models: dict[str, type[Company] | type[ServiceArea] | type[Specialty]] = {
        "company": Company,
        "service_area": ServiceArea,
        "specialty": Specialty,
    }
    if kind not in models:
        raise ValidationError("Catálogo desconocido.")
    with authorized(
        context, kind + ".manage", area_id=identifier if kind == "service_area" else None
    ):
        model = models[kind]
        item = (
            model.objects.get(id=identifier, institution_id=context.institution_id)
            if identifier
            else model(institution_id=context.institution_id)
        )
        item.code, item.name = code.strip().upper(), name.strip()
        item.description, item.is_active = description.strip(), active
        item.full_clean()
        item.save()
        identity_event(
            kind + (".updated" if identifier else ".created"),
            item,
            context.institution_id,
            context=context,
        )
        return item


def save_professional_profile(
    context: AccessContext,
    primary_specialty_id: UUID | None,
    additional_ids: list[UUID],
) -> ProfessionalProfile:
    with authorized(context, "profile.update_self"):
        membership = InstitutionMembership.objects.get(
            user_id=context.actor_id, institution_id=context.institution_id
        )
        roles = set(
            active_assignments(context.actor_id, context.institution_id).values_list(
                "role__code", flat=True
            )
        )
        if not roles.intersection({"DOCTOR", "OWNER"}):
            raise ValidationError("El perfil profesional requiere un rol médico o de propietario.")
        if "DOCTOR" in roles and not primary_specialty_id:
            raise ValidationError(
                "La especialidad principal es obligatoria para completar el perfil médico."
            )
        identifiers = set(additional_ids) | (
            {primary_specialty_id} if primary_specialty_id else set()
        )
        valid = set(
            Specialty.objects.filter(
                id__in=identifiers, institution_id=context.institution_id, is_active=True
            ).values_list("id", flat=True)
        )
        if valid != identifiers or primary_specialty_id in additional_ids:
            raise ValidationError("Revise las especialidades de esta institución.")
        profile, _ = ProfessionalProfile.objects.update_or_create(
            membership=membership,
            defaults={
                "is_doctor": "DOCTOR" in roles,
                "is_owner": "OWNER" in roles,
                "primary_specialty_id": primary_specialty_id,
            },
        )
        ProfessionalSpecialty.objects.filter(profile=profile).exclude(
            specialty_id__in=additional_ids
        ).update(is_active=False)
        for identifier in additional_ids:
            ProfessionalSpecialty.objects.update_or_create(
                profile=profile, specialty_id=identifier, defaults={"is_active": True}
            )
        personal = PersonProfile.objects.get(user_id=context.actor_id)
        identity_event("profile.updated", personal, context.institution_id, context=context)
        return profile


def assign_staff(
    context: AccessContext,
    membership_id: UUID,
    company_id: UUID,
    area_id: UUID,
    *,
    is_manager: bool = False,
    starts_at: datetime | None = None,
    ends_at: datetime | None = None,
) -> StaffAssignment:
    with authorized(context, "service_area.manage", area_id=area_id):
        membership = InstitutionMembership.objects.get(
            id=membership_id, institution_id=context.institution_id
        )
        company = Company.objects.get(
            id=company_id, institution_id=context.institution_id, is_active=True
        )
        area = ServiceArea.objects.get(
            id=area_id, institution_id=context.institution_id, is_active=True
        )
        assignment = StaffAssignment(
            membership=membership,
            company=company,
            service_area=area,
            is_manager=is_manager,
            starts_at=starts_at or timezone.now(),
            ends_at=ends_at,
        )
        assignment.full_clean()
        assignment.save()
        identity_event("staff.assigned", assignment, context.institution_id, context=context)
        return assignment


def end_staff(context: AccessContext, identifier: UUID) -> None:
    item = StaffAssignment.objects.get(
        id=identifier, membership__institution_id=context.institution_id
    )
    with authorized(context, "service_area.manage", area_id=item.service_area_id):
        item.refresh_from_db()
        if item.starts_at > timezone.now():
            item.is_active = False
        else:
            item.ends_at = timezone.now()
        item.save(update_fields=["is_active", "ends_at", "updated_at"])
        identity_event("staff.ended", item, context.institution_id, context=context)


def profile_readiness(user: User, institution_id: UUID) -> list[str]:
    missing = []
    roles = set(active_assignments(user.id, institution_id).values_list("role__code", flat=True))
    if (
        "DOCTOR" in roles
        and not ProfessionalProfile.objects.filter(
            membership__user=user,
            membership__institution_id=institution_id,
            primary_specialty__is_active=True,
        ).exists()
    ):
        missing.append("Especialidad médica principal")
    if (
        roles.intersection({"SERVICE_STAFF", "AREA_MANAGER"})
        and not StaffAssignment.objects.filter(
            current_period(),
            membership__user=user,
            membership__institution_id=institution_id,
            company__is_active=True,
            service_area__is_active=True,
        ).exists()
    ):
        missing.append("Empresa y área de trabajo vigentes")
    return missing
