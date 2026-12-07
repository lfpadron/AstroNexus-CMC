"""Explicit institutional mutations, serialized with account revocations and audit."""

import re
from datetime import datetime
from decimal import Decimal
from typing import Any, cast
from uuid import UUID

from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from apps.core.models import User
from apps.identity.authorization import AccessContext, authorized, require_permission
from apps.identity.directory import phone
from apps.identity.models import (
    InstitutionMembership,
    PersonProfile,
    ProfessionalProfile,
    ProfessionalSpecialty,
    Specialty,
)
from apps.real_estate.models import Office
from apps.real_estate.queries import effectively_active
from apps.real_estate.services import locked
from apps.real_estate.validators import validate_text

from .audit import fingerprint, registry_event
from .history import record_revision
from .history import snapshot as history_snapshot
from .models import (
    POWERS,
    CommitteeAppointment,
    DirectoryVisibilityPreference,
    LegalEntity,
    LegalRepresentation,
    OfficeAssignment,
    OfficeOwnership,
    PersonRecord,
    Relationship,
    RepresentationOffice,
    RepresentationPower,
)


def stable_reference(value: str) -> str:
    value = value.strip().upper()
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9_.-]{0,39}", value):
        raise ValidationError(
            "La referencia requiere 1–40 letras ASCII, números, punto, guion o guion bajo."
        )
    return value


def period(starts_at: datetime, ends_at: datetime | None) -> None:
    if timezone.is_naive(starts_at) or (ends_at and timezone.is_naive(ends_at)):
        raise ValidationError("Indique fechas con zona horaria explícita.")
    if ends_at and ends_at <= starts_at:
        raise ValidationError(
            "El fin debe ser posterior al inicio; el instante final no está incluido."
        )


def professional(
    person: PersonRecord,
    *,
    is_doctor: bool,
    is_owner: bool,
    primary_specialty_id: UUID | None,
    additional_specialty_ids: list[UUID],
) -> None:
    identifiers = set(additional_specialty_ids) | (
        {primary_specialty_id} if primary_specialty_id else set()
    )
    if Specialty.objects.filter(
        id__in=identifiers, institution_id=person.institution_id, is_active=True
    ).count() != len(identifiers):
        raise ValidationError("Una especialidad no está disponible en esta institución.")
    if is_doctor and not primary_specialty_id:
        raise ValidationError("Una persona médica requiere especialidad principal.")
    membership = (
        InstitutionMembership.objects.filter(
            user_id=person.profile.user_id, institution_id=person.institution_id
        ).first()
        if person.profile.user_id
        else None
    )
    existing = (
        ProfessionalProfile.objects.filter(membership=membership).first() if membership else None
    )
    profile = (
        existing
        or ProfessionalProfile.objects.filter(person_record=person).first()
        or ProfessionalProfile(person_record=person)
    )
    profile.person_record, profile.membership = person, membership
    profile.is_doctor, profile.is_owner = is_doctor, is_owner
    profile.primary_specialty_id = primary_specialty_id
    profile.full_clean()
    profile.save()
    ProfessionalSpecialty.objects.filter(profile=profile).exclude(
        specialty_id__in=additional_specialty_ids
    ).update(is_active=False)
    for identifier in sorted(set(additional_specialty_ids)):
        ProfessionalSpecialty.objects.update_or_create(
            profile=profile, specialty_id=identifier, defaults={"is_active": True}
        )


def save_person(
    context: AccessContext,
    *,
    reference: str,
    first_name: str,
    last_name: str,
    email: str = "",
    primary_phone: str = "",
    is_active: bool = True,
    is_doctor: bool = False,
    is_owner: bool = False,
    primary_specialty_id: UUID | None = None,
    additional_specialty_ids: list[UUID] | None = None,
    identifier: UUID | None = None,
    existing_profile_id: UUID | None = None,
) -> PersonRecord:
    permission = "registry.update_person" if identifier else "registry.create_person"
    with authorized(context, permission):
        if identifier:
            person = PersonRecord.objects.select_related("profile").get(
                id=identifier, institution_id=context.institution_id
            )
            if person.reference != stable_reference(reference) or existing_profile_id:
                raise ValidationError("La referencia y el perfil son permanentes.")
            before = fingerprint(person)
            profile = person.profile
        else:
            profile = (
                PersonProfile.objects.get(id=existing_profile_id)
                if existing_profile_id
                else PersonProfile()
            )
            if existing_profile_id:
                require_permission(context, "registry.link_account")
                if (
                    not profile.user_id
                    or not InstitutionMembership.objects.filter(
                        user_id=profile.user_id, institution_id=context.institution_id
                    ).exists()
                ):
                    raise PermissionDenied("El perfil no pertenece a esta institución.")
            person = PersonRecord(
                institution_id=context.institution_id, reference=stable_reference(reference)
            )
            before = None
        # Reusing an account profile must not silently overwrite its canonical identity.
        if existing_profile_id and (
            first_name.strip(),
            last_name.strip(),
            primary_phone.strip(),
        ) != (profile.first_name, profile.last_name, profile.primary_phone):
            raise ValidationError(
                "Conserve los datos del perfil existente; sus cambios requieren edición explícita."
            )
        profile.first_name = validate_text(first_name, limit=100)
        profile.last_name = validate_text(last_name, limit=150)
        profile.primary_phone = phone(primary_phone) if primary_phone.strip() else ""
        profile.full_clean()
        profile.save()
        person.profile, person.email, person.is_active = profile, email.strip().lower(), is_active
        person.full_clean()
        person.save()
        professional(
            person,
            is_doctor=is_doctor,
            is_owner=is_owner,
            primary_specialty_id=primary_specialty_id,
            additional_specialty_ids=additional_specialty_ids or [],
        )
        registry_event(
            context,
            "person.updated" if identifier else "person.created",
            person,
            **({"before_hash": before, "after_hash": fingerprint(person)} if before else {}),
        )
        return person


def link_account(
    context: AccessContext, person_id: UUID, user_id: UUID, *, confirmed: bool
) -> PersonRecord:
    if not confirmed:
        raise ValidationError("Confirme expresamente la identidad antes de vincular la cuenta.")
    with authorized(context, "registry.link_account", target_users=[user_id]):
        person = PersonRecord.objects.select_related("profile").get(
            id=person_id, institution_id=context.institution_id
        )
        membership = InstitutionMembership.objects.get(
            user_id=user_id, institution_id=context.institution_id
        )
        User.objects.get(id=user_id)
        if person.profile.user_id or PersonProfile.objects.filter(user_id=user_id).exists():
            raise ValidationError(
                "La persona o cuenta ya tiene un vínculo. No se fusionan perfiles automáticamente."
            )
        person.profile.user_id = user_id
        person.profile.save(update_fields=["user", "updated_at"])
        profile = ProfessionalProfile.objects.get(person_record=person)
        profile.membership = membership
        profile.full_clean()
        profile.save(update_fields=["membership", "updated_at"])
        registry_event(context, "person.account_linked", person)
        return person


def invite_person(
    context: AccessContext, person_id: UUID, *, roles: list[str], confirmed: bool
) -> UUID:
    from apps.identity.accounts import issue_invitation
    from apps.identity.mail import development_recipient

    if not confirmed or not roles or set(roles) - {"OWNER", "DOCTOR"}:
        raise ValidationError("Confirme una invitación individual con roles ordinarios explícitos.")
    with authorized(context, "identity.invite_users"):
        require_permission(context, "registry.link_account")
        item = PersonRecord.objects.select_related("profile").get(
            id=person_id, institution_id=context.institution_id, is_active=True
        )
        if item.profile.user_id or not item.email:
            raise ValidationError(
                "La persona requiere correo y no debe tener una cuenta vinculada."
            )
        email = development_recipient(item.email)
        if User.objects.filter(email=email).exists():
            raise ValidationError(
                "Ese correo ya corresponde a una cuenta. Revise su identidad y utilice la "
                "vinculación explícita."
            )
        # A new pending account is authorized only here, after individual confirmation.
        # A uniqueness race fails; it never selects a newly appeared account by email.
        user = User.objects.create_user(email, is_active=False, account_state="PENDING_ACTIVATION")
        membership = InstitutionMembership.objects.create(
            user=user, institution_id=context.institution_id
        )
        link_account(context, item.id, user.id, confirmed=True)
        return issue_invitation(membership, roles, context=context).id


def save_legal_entity(
    context: AccessContext,
    *,
    reference: str,
    legal_name: str,
    trade_name: str = "",
    tax_identifier: str = "",
    email: str = "",
    primary_phone: str = "",
    is_active: bool = True,
    identifier: UUID | None = None,
) -> LegalEntity:
    with authorized(context, "legal_entity.manage"):
        entity = (
            LegalEntity.objects.get(id=identifier, institution_id=context.institution_id)
            if identifier
            else LegalEntity(
                institution_id=context.institution_id, reference=stable_reference(reference)
            )
        )
        if entity.reference != stable_reference(reference):
            raise ValidationError("La referencia es permanente.")
        before = fingerprint(entity) if identifier else None
        entity.legal_name = validate_text(legal_name, limit=200)
        entity.trade_name = validate_text(trade_name, limit=200, required=False)
        entity.tax_identifier = tax_identifier.strip().upper()
        if entity.tax_identifier and not re.fullmatch(
            r"[A-Z&Ñ]{3}[0-9]{6}[A-Z0-9]{3}", entity.tax_identifier
        ):
            raise ValidationError(
                "RFC de persona moral: 12 caracteres. Se comprueba únicamente el formato."
            )
        entity.email, entity.phone = (
            email.strip().lower(),
            phone(primary_phone) if primary_phone.strip() else "",
        )
        entity.is_active = is_active
        entity.full_clean()
        entity.save()
        registry_event(
            context,
            "legal_entity.updated" if identifier else "legal_entity.created",
            entity,
            **({"before_hash": before, "after_hash": fingerprint(entity)} if before else {}),
        )
        return entity


def relationship_values(
    context: AccessContext,
    reference: str,
    starts_at: datetime,
    ends_at: datetime | None,
    reason: str,
    administrative_reference: str,
) -> dict[str, Any]:
    period(starts_at, ends_at)
    return {
        "institution_id": context.institution_id,
        "reference": stable_reference(reference),
        "starts_at": starts_at,
        "ends_at": ends_at,
        "reason": validate_text(reason, limit=500),
        "administrative_reference": validate_text(
            administrative_reference, limit=120, required=False
        ),
        "recorded_by_id": context.actor_id,
    }


def create_ownership(
    context: AccessContext,
    *,
    reference: str,
    office_id: UUID,
    starts_at: datetime,
    reason: str,
    person_id: UUID | None = None,
    legal_entity_id: UUID | None = None,
    ends_at: datetime | None = None,
    percentage: Decimal | None = None,
    administrative_reference: str = "",
    historical: bool = False,
) -> OfficeOwnership:
    with authorized(context, "ownership.manage", collection=True):
        office = Office.objects.select_related("building__campus__institution", "floor").get(
            id=office_id, building__campus__institution_id=context.institution_id
        )
        require_permission(context, "ownership.manage", building_id=office.building_id)
        with locked(office):
            if not effectively_active(office) and not (
                historical and ends_at and ends_at <= timezone.now()
            ):
                raise ValidationError(
                    "El consultorio no está disponible; "
                    "solo se admite un hecho histórico ya concluido."
                )
            if bool(person_id) == bool(legal_entity_id):
                raise ValidationError("Seleccione exactamente una persona física o moral titular.")
            if person_id:
                PersonRecord.objects.get(
                    id=person_id, institution_id=context.institution_id, is_active=True
                )
            if legal_entity_id:
                LegalEntity.objects.get(
                    id=legal_entity_id, institution_id=context.institution_id, is_active=True
                )
            item = OfficeOwnership(
                office=office,
                person_id=person_id,
                legal_entity_id=legal_entity_id,
                percentage=percentage,
                **relationship_values(
                    context, reference, starts_at, ends_at, reason, administrative_reference
                ),
            )
            item.full_clean()
            item.save()
            registry_event(context, "ownership.created", item)
            record_revision(context, item)
            return item


def create_occupancy(
    context: AccessContext,
    *,
    reference: str,
    office_id: UUID,
    person_id: UUID,
    occupancy_type: str,
    starts_at: datetime,
    reason: str,
    ends_at: datetime | None = None,
    administrative_reference: str = "",
    historical: bool = False,
) -> OfficeAssignment:
    with authorized(context, "occupancy.manage", collection=True):
        office = Office.objects.select_related("building__campus__institution", "floor").get(
            id=office_id, building__campus__institution_id=context.institution_id
        )
        require_permission(context, "occupancy.manage", building_id=office.building_id)
        with locked(office):
            if not effectively_active(office) and not (
                historical and ends_at and ends_at <= timezone.now()
            ):
                raise ValidationError(
                    "No se permite asignar ocupación operativa a un consultorio inactivo."
                )
            PersonRecord.objects.get(
                id=person_id, institution_id=context.institution_id, is_active=True
            )
            item = OfficeAssignment(
                office=office,
                person_id=person_id,
                occupancy_type=occupancy_type,
                **relationship_values(
                    context, reference, starts_at, ends_at, reason, administrative_reference
                ),
            )
            item.full_clean()
            item.save()
            registry_event(context, "occupancy.created", item)
            record_revision(context, item)
            return item


def representation_scope(
    context: AccessContext, item: LegalRepresentation, powers: list[str], office_ids: list[UUID]
) -> None:
    if not powers or set(powers) - set(POWERS) or len(powers) != len(set(powers)):
        raise ValidationError("Seleccione facultades explícitas del catálogo permitido.")
    if (
        item.scope_kind not in {"ALL", "SELECTED"}
        or (item.scope_kind == "ALL" and office_ids)
        or (item.scope_kind == "SELECTED" and not office_ids)
    ):
        raise ValidationError("Indique todos los consultorios propios o una selección explícita.")
    owned = OfficeOwnership.objects.filter(
        institution_id=context.institution_id, legal_entity_id=item.legal_entity_id, is_active=True
    ).filter(models_overlap(item.starts_at, item.ends_at))
    if not owned.exists() or set(office_ids) - set(owned.values_list("office_id", flat=True)):
        raise ValidationError(
            "El ámbito requiere titularidad de la persona moral durante el periodo."
        )
    RepresentationPower.objects.filter(representation=item).exclude(code__in=powers).update(
        is_active=False
    )
    RepresentationOffice.objects.filter(representation=item).exclude(
        office_id__in=office_ids
    ).update(is_active=False)
    for power in sorted(powers):
        RepresentationPower.objects.update_or_create(
            representation=item, code=power, defaults={"is_active": True}
        )
    for identifier in sorted(set(office_ids)):
        RepresentationOffice.objects.update_or_create(
            representation=item, office_id=identifier, defaults={"is_active": True}
        )


def models_overlap(starts_at: datetime, ends_at: datetime | None) -> Any:
    from django.db.models import Q

    value = Q(ends_at__isnull=True) | Q(ends_at__gt=starts_at)
    return value & Q(starts_at__lt=ends_at) if ends_at else value


def create_representation(
    context: AccessContext,
    *,
    reference: str,
    person_id: UUID,
    legal_entity_id: UUID,
    scope_kind: str,
    powers: list[str],
    office_ids: list[UUID],
    starts_at: datetime,
    reason: str,
    ends_at: datetime | None = None,
    administrative_reference: str = "",
) -> LegalRepresentation:
    with authorized(context, "representation.manage"):
        PersonRecord.objects.get(
            id=person_id, institution_id=context.institution_id, is_active=True
        )
        LegalEntity.objects.get(
            id=legal_entity_id, institution_id=context.institution_id, is_active=True
        )
        item = LegalRepresentation(
            person_id=person_id,
            legal_entity_id=legal_entity_id,
            scope_kind=scope_kind,
            **relationship_values(
                context, reference, starts_at, ends_at, reason, administrative_reference
            ),
        )
        item.full_clean()
        item.save()
        representation_scope(context, item, powers, office_ids)
        registry_event(context, "representation.created", item)
        record_revision(context, item)
        return item


def change_representation(
    context: AccessContext,
    identifier: UUID,
    *,
    scope_kind: str,
    powers: list[str],
    office_ids: list[UUID],
    reason: str,
) -> LegalRepresentation:
    with authorized(context, "representation.manage"):
        item = LegalRepresentation.objects.get(
            id=identifier, institution_id=context.institution_id, is_active=True
        )
        before = fingerprint(item)
        prior = history_snapshot(item)
        item.scope_kind, item.reason = scope_kind, validate_text(reason, limit=500)
        item.full_clean()
        item.save()
        representation_scope(context, item, powers, office_ids)
        record_revision(context, item, prior)
        registry_event(
            context,
            "representation.changed",
            item,
            before_hash=before,
            after_hash=fingerprint(item),
        )
        return item


def appoint_committee(
    context: AccessContext,
    *,
    reference: str,
    membership_id: UUID,
    position: str,
    starts_at: datetime,
    reason: str,
    ends_at: datetime | None = None,
    administrative_reference: str = "",
) -> CommitteeAppointment:
    with authorized(context, "committee.manage_appointments"):
        membership = InstitutionMembership.objects.get(
            id=membership_id, institution_id=context.institution_id
        )
        if membership.user_id == context.actor_id:
            raise ValidationError(
                "No puede nombrarse ni ampliar su propio nombramiento del comité."
            )
        item = CommitteeAppointment(
            membership=membership,
            position=position,
            **relationship_values(
                context, reference, starts_at, ends_at, reason, administrative_reference
            ),
        )
        item.full_clean()
        item.save()
        registry_event(context, "committee.appointment_created", item)
        record_revision(context, item)
        return item


RELATIONSHIPS: dict[str, tuple[type[Relationship], str, str]] = {
    "ownership": (OfficeOwnership, "ownership.manage", "ownership"),
    "occupancy": (OfficeAssignment, "occupancy.manage", "occupancy"),
    "representation": (LegalRepresentation, "representation.manage", "representation"),
    "committee": (CommitteeAppointment, "committee.manage_appointments", "committee.appointment"),
}


def revise_relationship(
    context: AccessContext,
    kind: str,
    identifier: UUID,
    *,
    reason: str,
    ends_at: datetime | None = None,
    starts_at: datetime | None = None,
    cancel: bool = False,
    correction: bool = False,
    percentage: Decimal | None = None,
) -> Relationship:
    if kind not in RELATIONSHIPS:
        raise ValidationError("Relación desconocida.")
    model, permission, event = RELATIONSHIPS[kind]
    with authorized(context, permission, collection=True):
        item = cast(
            Relationship,
            cast(Any, model).objects.get(
                id=identifier, institution_id=context.institution_id, is_active=True
            ),
        )
        office = getattr(item, "office", None)
        require_permission(context, permission, building_id=office.building_id if office else None)
        if isinstance(item, CommitteeAppointment) and item.membership.user_id == context.actor_id:
            raise ValidationError("No puede modificar su propio nombramiento del comité.")
        before = fingerprint(item)
        prior = history_snapshot(item)
        item.reason = validate_text(reason, limit=500)
        if correction:
            item.starts_at = starts_at or item.starts_at
            item.ends_at = ends_at
            if isinstance(item, OfficeOwnership):
                item.percentage = percentage
        elif cancel:
            item.is_active = False
        else:
            item.ends_at = ends_at or timezone.now()
            if item.ends_at > timezone.now():
                raise ValidationError(
                    "Para programar un fin futuro utilice la corrección administrativa explícita."
                )
        period(item.starts_at, item.ends_at)
        item.full_clean()
        item.save()
        record_revision(context, item, prior)
        suffix = (
            "_corrected"
            if kind == "committee"
            else ".changed"
            if kind == "representation"
            else ".corrected"
        )
        ending = "_ended" if kind == "committee" else ".ended"
        registry_event(
            context,
            event + (suffix if correction else ending),
            item,
            before_hash=before,
            after_hash=fingerprint(item),
        )
        return item


def save_visibility(context: AccessContext, **preferences: bool) -> DirectoryVisibilityPreference:
    allowed = {"professional_name", "email", "phone", "description", "specialties", "offices"}
    if set(preferences) != allowed or any(
        type(value) is not bool for value in preferences.values()
    ):
        raise ValidationError("Indique únicamente las seis preferencias de visibilidad.")
    with authorized(context, "directory.manage_self_preferences"):
        membership = InstitutionMembership.objects.get(
            user_id=context.actor_id, institution_id=context.institution_id
        )
        item, _ = DirectoryVisibilityPreference.objects.get_or_create(membership=membership)
        for key, value in preferences.items():
            setattr(item, key, value)
        item.save()
        registry_event(context, "directory.preferences_changed", item)
        return item
