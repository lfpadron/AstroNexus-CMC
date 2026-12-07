"""Private structured revisions retain prior periods and representative powers."""

from typing import Any

from apps.identity.authorization import AccessContext

from .models import (
    CommitteeAppointment,
    LegalRepresentation,
    OfficeAssignment,
    OfficeOwnership,
    Relationship,
    RelationshipRevision,
)


def snapshot(item: Relationship) -> dict[str, Any]:
    value: dict[str, Any] = {
        "starts_at": item.starts_at.isoformat(),
        "ends_at": item.ends_at.isoformat() if item.ends_at else None,
        "is_active": item.is_active,
        "administrative_reference": item.administrative_reference,
    }
    if isinstance(item, OfficeOwnership):
        value["percentage"] = str(item.percentage) if item.percentage is not None else None
    if isinstance(item, LegalRepresentation):
        value["scope_kind"] = item.scope_kind
        value["powers"] = sorted(item.powers.filter(is_active=True).values_list("code", flat=True))
        value["offices"] = sorted(
            str(identifier)
            for identifier in item.selected_offices.filter(is_active=True).values_list(
                "office_id", flat=True
            )
        )
    return value


def record_revision(
    context: AccessContext, item: Relationship, before: dict[str, Any] | None = None
) -> None:
    field = (
        "ownership"
        if isinstance(item, OfficeOwnership)
        else "representation"
        if isinstance(item, LegalRepresentation)
        else "occupancy"
        if isinstance(item, OfficeAssignment)
        else "committee"
        if isinstance(item, CommitteeAppointment)
        else ""
    )
    if not field:
        raise ValueError("Unsupported relationship history")
    RelationshipRevision.objects.create(
        institution_id=context.institution_id,
        recorded_by_id=context.actor_id,
        reason=item.reason,
        before=before or {},
        after=snapshot(item),
        **{field: item},
    )
