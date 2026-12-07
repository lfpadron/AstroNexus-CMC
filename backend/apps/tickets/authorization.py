"""Current capabilities, area membership and participation; snapshots never authorize."""

from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID

from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q, QuerySet

from apps.identity.authorization import (
    AccessContext,
    Scope,
    active_assignments,
    current_period,
    identity_transaction,
    require_permission,
)
from apps.identity.models import InstitutionMembership, StaffAssignment
from apps.real_estate_relationships.models import (
    LegalRepresentation,
    OfficeAssignment,
    OfficeOwnership,
    PersonRecord,
    RepresentationOffice,
    RepresentationPower,
)

from .models import ServiceTicket, TicketMandate


class TicketConflict(ValidationError):
    """A stale version/state must be reviewed rather than silently retried."""


def permission_scope(context: AccessContext, permission: str) -> Scope | None:
    try:
        return require_permission(context, permission, collection=True, recent=False)
    except PermissionDenied:
        return None


def staff_areas(context: AccessContext, *, manager: bool = False) -> set[UUID]:
    query = StaffAssignment.objects.filter(
        current_period(),
        current_period("membership__"),
        membership__user_id=context.actor_id,
        membership__institution_id=context.institution_id,
        company__is_active=True,
    )
    if manager:
        query = query.filter(is_manager=True)
    return set(query.values_list("service_area_id", flat=True))


def scope_filter(scope: Scope) -> Q:
    return (
        Q(institution_id=scope.institution_id)
        if scope.unrestricted
        else Q(building_id__in=scope.buildings) | Q(area_id__in=scope.service_areas)
    )


def visible_tickets(context: AccessContext) -> QuerySet[ServiceTicket]:
    allowed = Q(pk__in=[])
    own = permission_scope(context, "ticket.view_own")
    if own:
        allowed |= (
            Q(creator_id=context.actor_id) | Q(requester__profile__user_id=context.actor_id)
        ) & scope_filter(own)
    whole = permission_scope(context, "ticket.view_all")
    if whole:
        allowed |= scope_filter(whole)
    area = permission_scope(context, "ticket.view_area")
    if area:
        allowed |= Q(area_id__in=staff_areas(context)) & scope_filter(area)
    if not any((own, whole, area)):
        raise PermissionDenied("No cuenta con permiso para consultar tickets.")
    return (
        ServiceTicket.objects.filter(allowed, institution_id=context.institution_id)
        .select_related(
            "area",
            "requested_area",
            "requester__profile",
            "represented_entity",
            "building",
            "floor",
            "office",
        )
        .distinct()
    )


def is_requester(context: AccessContext, ticket: ServiceTicket) -> bool:
    return ticket.creator_id == context.actor_id or bool(
        ticket.requester and ticket.requester.profile.user_id == context.actor_id
    )


def representation_valid(
    context: AccessContext, representation_id: UUID, office_id: UUID | None, power: str
) -> LegalRepresentation:
    item = LegalRepresentation.objects.filter(
        current_period(),
        id=representation_id,
        institution_id=context.institution_id,
        person__profile__user_id=context.actor_id,
        person__is_active=True,
        legal_entity__is_active=True,
    ).first()
    if (
        not item
        or not office_id
        or not RepresentationPower.objects.filter(
            representation=item, code=power, is_active=True
        ).exists()
    ):
        raise PermissionDenied("Se requiere una representación vigente con facultad expresa.")
    if (
        item.scope_kind == "SELECTED"
        and not RepresentationOffice.objects.filter(
            representation=item, office_id=office_id, is_active=True
        ).exists()
    ):
        raise PermissionDenied("El consultorio no pertenece al ámbito de representación.")
    if not OfficeOwnership.objects.filter(
        current_period(),
        legal_entity_id=item.legal_entity_id,
        office_id=office_id,
        institution_id=context.institution_id,
    ).exists():
        raise PermissionDenied("La persona moral no tiene titularidad vigente en el consultorio.")
    return item


def mandate_valid(
    context: AccessContext, mandate_id: UUID, office_id: UUID | None, power: str
) -> TicketMandate:
    item = (
        TicketMandate.objects.filter(
            current_period(),
            id=mandate_id,
            institution_id=context.institution_id,
            membership__user_id=context.actor_id,
            person__is_active=True,
        )
        .filter(current_period("membership__"))
        .first()
    )
    if not item or power not in item.powers or item.office_id != office_id:
        raise PermissionDenied(
            "Se requiere un mandato personal vigente para esta operación y ubicación."
        )
    if office_id and not person_office(item.person_id, office_id):
        raise PermissionDenied(
            "La persona representada no tiene relación vigente con el consultorio."
        )
    return item


def person_office(person_id: UUID, office_id: UUID) -> bool:
    return (
        OfficeOwnership.objects.filter(
            current_period(), person_id=person_id, office_id=office_id
        ).exists()
        or OfficeAssignment.objects.filter(
            current_period(), person_id=person_id, office_id=office_id
        ).exists()
    )


def require_ticket(
    context: AccessContext,
    ticket: ServiceTicket,
    permission: str,
    *,
    own: bool = False,
    power: str | None = None,
    recent: bool | None = None,
) -> None:
    if ticket.institution_id != context.institution_id:
        raise PermissionDenied("Ticket fuera del ámbito autorizado.")
    require_permission(
        context, permission, building_id=ticket.building_id, area_id=ticket.area_id, recent=recent
    )
    if not visible_tickets(context).filter(id=ticket.id).exists():
        raise PermissionDenied("Ticket fuera del ámbito autorizado.")
    if own:
        if not is_requester(context, ticket):
            raise PermissionDenied("La operación corresponde al solicitante autorizado.")
        if power and ticket.creator_id == context.actor_id:
            if ticket.representation_id:
                representation_valid(context, ticket.representation_id, ticket.office_id, power)
            if ticket.mandate_id:
                mandate_valid(context, ticket.mandate_id, ticket.office_id, power)
    elif permission not in {
        "ticket.view_all",
        "ticket.supervise",
        "ticket.export",
        "ticket.export_internal",
        "ticket.attachment_download",
        "ticket.attachment_upload",
    }:
        global_scope = permission_scope(context, "ticket.view_all")
        global_access = bool(
            global_scope
            and global_scope.permits(building_id=ticket.building_id, area_id=ticket.area_id)
        )
        if not global_access and ticket.area_id not in staff_areas(
            context, manager=permission in {"ticket.assign", "ticket.resolve", "ticket.reclassify"}
        ):
            raise PermissionDenied("Se requiere una asignación vigente en el área del ticket.")


def internal_visible(context: AccessContext, ticket: ServiceTicket) -> bool:
    try:
        require_ticket(context, ticket, "ticket.view_internal_notes", recent=False)
    except PermissionDenied:
        return False
    return True


def staff_member(institution_id: UUID, area_id: UUID, membership_id: UUID) -> InstitutionMembership:
    member = InstitutionMembership.objects.filter(
        current_period(),
        id=membership_id,
        institution_id=institution_id,
        user__is_active=True,
        user__account_state="ACTIVE",
    ).first()
    if (
        not member
        or not StaffAssignment.objects.filter(
            current_period(), membership=member, service_area_id=area_id, company__is_active=True
        ).exists()
    ):
        raise ValidationError("Seleccione personal vigente del área receptora.")
    assignments = active_assignments(member.user_id, institution_id).filter(
        role__rolepermission__permission__code="ticket.claim", role__rolepermission__is_active=True
    )
    if not assignments.filter(
        Q(scope_type="institution") | Q(scope_type="service_area", scope_id=area_id)
    ).exists():
        raise ValidationError("La persona seleccionada no tiene permiso para atender esta área.")
    return member


@contextmanager
def ticket_transaction(
    context: AccessContext, identifier: UUID, *, expected_version: int | None = None
) -> Iterator[ServiceTicket]:
    with identity_transaction(
        user_ids=[context.actor_id], institution_ids=[context.institution_id]
    ):
        ticket = (
            ServiceTicket.objects.select_for_update(of=("self",))
            .filter(id=identifier, institution_id=context.institution_id)
            .select_related("requester__profile", "area")
            .first()
        )
        if ticket is None or not visible_tickets(context).filter(id=identifier).exists():
            raise PermissionDenied("Ticket fuera del ámbito autorizado.")
        if expected_version is not None and ticket.version != expected_version:
            raise TicketConflict(
                "El ticket cambió. Revise su estado antes de repetir la operación."
            )
        yield ticket


def own_person(context: AccessContext) -> PersonRecord | None:
    return PersonRecord.objects.filter(
        institution_id=context.institution_id, profile__user_id=context.actor_id, is_active=True
    ).first()
