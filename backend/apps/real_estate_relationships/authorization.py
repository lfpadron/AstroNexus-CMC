"""Fresh office access from independently valid functional and relationship grants."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, cast
from uuid import UUID

from django.core.exceptions import PermissionDenied
from django.db.models import Prefetch
from django.utils import timezone

from apps.identity.authorization import (
    AccessContext,
    authorized,
    current_period,
    require_permission,
)
from apps.real_estate.models import Office
from apps.real_estate.queries import office_query

from .models import (
    LegalRepresentation,
    OfficeAssignment,
    OfficeOwnership,
    PersonRecord,
    RepresentationOffice,
    RepresentationPower,
)


@dataclass(frozen=True)
class AccessReason:
    kind: str
    relationship_id: UUID
    starts_at: datetime
    ends_at: datetime | None
    legal_entity_id: UUID | None = None
    legal_name: str = ""


@dataclass
class OfficeAccess:
    office: Office
    available: bool
    reasons: list[AccessReason] = field(default_factory=list)


def resolve_offices(
    context: AccessContext, *, power: str = "VIEW_REPRESENTED_OFFICES"
) -> list[OfficeAccess]:
    """Read snapshot only; mutations/exports use protected_office for the whole operation."""
    if power not in {"VIEW_REPRESENTED_OFFICES", "VIEW_OWNERSHIP_RELATIONSHIPS", "DOCUMENT_VIEW"}:
        raise PermissionDenied("La facultad solicitada no está definida.")
    scope = require_permission(context, "office_relationship.view_self", collection=True)
    people = list(
        PersonRecord.objects.filter(
            institution_id=context.institution_id, profile__user_id=context.actor_id, is_active=True
        ).values_list("id", flat=True)
    )
    return [
        access
        for access in relationship_offices(context.institution_id, people, power=power)
        if scope.unrestricted or access.office.building_id in scope.buildings
    ]


def relationship_offices(
    institution_id: UUID, people: list[UUID], *, power: str
) -> list[OfficeAccess]:
    """Internal fresh selector. Callers must authorize before exposing any result."""
    if power not in {
        "VIEW_REPRESENTED_OFFICES",
        "VIEW_OWNERSHIP_RELATIONSHIPS",
        "DOCUMENT_VIEW",
        "ALL_ACTIVE",
    }:
        raise PermissionDenied("La facultad solicitada no está definida.")
    now = timezone.now()
    reasons: dict[UUID, list[AccessReason]] = {}
    ownerships = OfficeOwnership.objects.filter(
        current_period(at=now), institution_id=institution_id, person_id__in=people
    )
    for item in ownerships:
        reasons.setdefault(item.office_id, []).append(
            AccessReason("OWNER", item.id, item.starts_at, item.ends_at)
        )
    if power in {"VIEW_REPRESENTED_OFFICES", "DOCUMENT_VIEW", "ALL_ACTIVE"}:
        for occupancy in OfficeAssignment.objects.filter(
            current_period(at=now), institution_id=institution_id, person_id__in=people
        ):
            reasons.setdefault(occupancy.office_id, []).append(
                AccessReason(
                    occupancy.occupancy_type, occupancy.id, occupancy.starts_at, occupancy.ends_at
                )
            )
    representations = list(
        LegalRepresentation.objects.filter(
            current_period(at=now),
            institution_id=institution_id,
            person_id__in=people,
            legal_entity__is_active=True,
        )
        .select_related("legal_entity")
        .prefetch_related(
            Prefetch(
                "powers",
                queryset=RepresentationPower.objects.filter(is_active=True),
                to_attr="current_powers",
            ),
            Prefetch(
                "selected_offices",
                queryset=RepresentationOffice.objects.filter(is_active=True),
                to_attr="current_offices",
            ),
        )
    )
    entity_ownerships: dict[UUID, list[OfficeOwnership]] = {}
    for owner in OfficeOwnership.objects.filter(
        current_period(at=now),
        institution_id=institution_id,
        legal_entity_id__in=[r.legal_entity_id for r in representations],
    ):
        if owner.legal_entity_id:
            entity_ownerships.setdefault(owner.legal_entity_id, []).append(owner)
    for representation in representations:
        if power != "ALL_ACTIVE" and power not in {
            item.code for item in cast(list[RepresentationPower], representation.current_powers)
        }:
            continue
        selected = {
            item.office_id
            for item in cast(list[RepresentationOffice], representation.current_offices)
        }
        for owner in entity_ownerships.get(representation.legal_entity_id, []):
            if representation.scope_kind == "SELECTED" and owner.office_id not in selected:
                continue
            ends = [date for date in (owner.ends_at, representation.ends_at) if date]
            reasons.setdefault(owner.office_id, []).append(
                AccessReason(
                    "REPRESENTATIVE",
                    representation.id,
                    max(owner.starts_at, representation.starts_at),
                    min(ends) if ends else None,
                    representation.legal_entity_id,
                    representation.legal_entity.legal_name,
                )
            )
    query = office_query().filter(id__in=reasons, building__campus__institution_id=institution_id)
    return [
        OfficeAccess(office, bool(cast(Any, office).is_effectively_active), reasons[office.id])
        for office in query
    ]


@contextmanager
def protected_office(
    context: AccessContext,
    office_id: UUID,
    *,
    power: str = "VIEW_REPRESENTED_OFFICES",
    operational: bool = False,
) -> Iterator[OfficeAccess]:
    with authorized(context, "office_relationship.view_self", collection=True):
        for access in resolve_offices(context, power=power):
            if access.office.id == office_id:
                if operational and not access.available:
                    raise PermissionDenied("El consultorio no está disponible para operaciones.")
                yield access
                return
        raise PermissionDenied("No tiene una relación vigente con este consultorio y facultad.")
