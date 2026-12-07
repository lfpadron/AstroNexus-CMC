"""Institutional collections never derive authorization from identifiers supplied by clients."""

from typing import Any, cast
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db.models import Q, QuerySet

from apps.identity.authorization import AccessContext, require_permission
from apps.real_estate.queries import office_query

from .models import (
    CommitteeAppointment,
    LegalEntity,
    LegalRepresentation,
    OfficeAssignment,
    OfficeOwnership,
    PersonRecord,
)

COLLECTIONS = {
    "persons": (PersonRecord, "registry.view_person"),
    "legal_entities": (LegalEntity, "legal_entity.view"),
    "ownership": (OfficeOwnership, "ownership.view"),
    "representatives": (LegalRepresentation, "representation.view"),
    "occupants": (OfficeAssignment, "occupancy.view"),
    "committee": (CommitteeAppointment, "committee.view_appointments"),
}


def collection(context: AccessContext, kind: str) -> QuerySet[Any]:
    if kind not in COLLECTIONS:
        raise ValidationError("Colección de padrón desconocida.")
    model, permission = COLLECTIONS[kind]
    scope = require_permission(context, permission, collection=kind in {"ownership", "occupants"})
    query: QuerySet[Any] = cast(Any, model).objects.filter(institution_id=context.institution_id)
    if kind in {"ownership", "occupants"} and not scope.unrestricted:
        query = query.filter(office__building_id__in=scope.buildings)
    related = {
        "persons": ("profile__user", "professional_profile__primary_specialty"),
        "ownership": ("office__building", "person__profile", "legal_entity"),
        "occupants": ("office__building", "person__profile"),
        "representatives": ("person__profile", "legal_entity"),
        "committee": ("membership__user__profile",),
    }
    return query.select_related(*related.get(kind, ()))


def office_relationships(context: AccessContext, office_id: UUID) -> dict[str, Any]:
    office = office_query().get(
        id=office_id, building__campus__institution_id=context.institution_id
    )
    require_permission(
        context, "office_relationship.view_authorized", building_id=office.building_id
    )
    # Each domain collection checks its own grant; a broad office grant does not reveal people.
    result: dict[str, Any] = {"office": office}
    for kind in ("ownership", "occupants"):
        result[kind] = list(collection(context, kind).filter(office_id=office_id))
    entities = {item.legal_entity_id for item in result["ownership"] if item.legal_entity_id}
    result["representatives"] = list(
        collection(context, "representatives")
        .filter(legal_entity_id__in=entities)
        .filter(
            Q(scope_kind="ALL")
            | Q(selected_offices__office_id=office_id, selected_offices__is_active=True)
        )
        .distinct()
    )
    return result


def integrity_summary(context: AccessContext) -> dict[str, int]:
    require_permission(context, "registry.view_person")
    return {kind: collection(context, kind).count() for kind in COLLECTIONS}
