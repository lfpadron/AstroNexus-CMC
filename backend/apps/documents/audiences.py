"""Current institutional audiences, evaluated before returning metadata or counts."""

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from django.core.exceptions import PermissionDenied, ValidationError

from apps.core.models import User
from apps.identity.authorization import (
    AccessContext,
    Scope,
    active_assignments,
    administrator_now,
    current_period,
    require_permission,
)
from apps.identity.models import InstitutionMembership, RoleAssignment
from apps.real_estate.models import Building, Campus, Floor, Office
from apps.real_estate_relationships.authorization import OfficeAccess, relationship_offices
from apps.real_estate_relationships.models import CommitteeAppointment, PersonRecord


@dataclass(frozen=True)
class AudienceMatch:
    allowed: bool
    relationships: frozenset[UUID] = frozenset()


@dataclass(frozen=True)
class AudienceSubject:
    scope: Scope
    offices: list[OfficeAccess]
    roles: set[str]
    administrative: bool

    def match(self, groups: list[dict[str, Any]]) -> AudienceMatch:
        return match_groups(
            groups,
            self.offices,
            self.roles,
            self.scope,
            committee="COMMITTEE_MEMBER" in self.roles,
            administrative=self.administrative,
        )


def live_scope(
    user_id: UUID, institution_id: UUID, permission: str, *, roles: list[str] | None = None
) -> Scope:
    """Authorization for persisted approvers/recipients; never substitutes an HTTP session."""
    if not User.objects.filter(
        id=user_id, is_active=True, account_state="ACTIVE", email_verified_at__isnull=False
    ).exists():
        raise PermissionDenied("La cuenta ya no está habilitada.")
    assignments = []
    for item in active_assignments(user_id, institution_id).filter(
        role__rolepermission__permission__code=permission, role__rolepermission__is_active=True
    ):
        if item.role.code == "SYSTEM_ADMIN" or roles is not None and item.role.code not in roles:
            continue
        if (
            item.role.code == "COMMITTEE_MEMBER"
            and not CommitteeAppointment.objects.filter(
                current_period(), membership_id=item.membership_id, institution_id=institution_id
            ).exists()
        ):
            continue
        assignments.append(item)
    if not assignments:
        raise PermissionDenied("La facultad documental ya no está vigente.")
    return Scope(
        institution_id,
        any(item.scope_type == "institution" for item in assignments),
        frozenset(
            item.scope_id for item in assignments if item.scope_type == "building" and item.scope_id
        ),
        frozenset(),
    )


def active_roles(user_id: UUID, institution_id: UUID) -> set[str]:
    roles = set(
        active_assignments(user_id, institution_id).values_list("role__code", flat=True)
    ) - {"SYSTEM_ADMIN"}
    if (
        "COMMITTEE_MEMBER" in roles
        and not CommitteeAppointment.objects.filter(
            current_period(), membership__user_id=user_id, institution_id=institution_id
        ).exists()
    ):
        roles.remove("COMMITTEE_MEMBER")
    return roles


def people_for(user_id: UUID, institution_id: UUID) -> list[UUID]:
    return list(
        PersonRecord.objects.filter(
            institution_id=institution_id, profile__user_id=user_id, is_active=True
        ).values_list("id", flat=True)
    )


def associations(
    user_id: UUID, institution_id: UUID, *, snapshots: bool = False
) -> list[OfficeAccess]:
    return [
        item
        for item in relationship_offices(
            institution_id,
            people_for(user_id, institution_id),
            power="ALL_ACTIVE" if snapshots else "DOCUMENT_VIEW",
        )
        if item.available
    ]


def validate_references(groups: list[dict[str, Any]], institution_id: UUID, scope: Scope) -> None:
    mapping: dict[str, tuple[type[Campus] | type[Building] | type[Floor] | type[Office], str]] = {
        "campuses": (Campus, "institution_id"),
        "buildings": (Building, "campus__institution_id"),
        "floors": (Floor, "building__campus__institution_id"),
        "offices": (Office, "building__campus__institution_id"),
    }
    for group in groups:
        for key, (model, field) in mapping.items():
            if key in group and model.objects.filter(
                id__in=group[key], **{field: institution_id}
            ).count() != len(group[key]):
                raise ValidationError("La audiencia contiene ubicaciones fuera de la institución.")
        if not scope.unrestricted:
            # A scoped publisher cannot turn a building grant into a whole-institution audience.
            if (
                "campuses" in group
                or "institution" in group
                or not any(key in group for key in ("buildings", "floors", "offices"))
            ):
                raise PermissionDenied("La audiencia excede el ámbito de publicación.")
            buildings = set(UUID(value) for value in group.get("buildings", []))
            buildings.update(
                Floor.objects.filter(id__in=group.get("floors", [])).values_list(
                    "building_id", flat=True
                )
            )
            buildings.update(
                Office.objects.filter(id__in=group.get("offices", [])).values_list(
                    "building_id", flat=True
                )
            )
            if not buildings <= scope.buildings:
                raise PermissionDenied("La audiencia excede el ámbito de publicación.")


def match_groups(
    groups: list[dict[str, Any]],
    offices: list[OfficeAccess],
    roles: set[str],
    scope: Scope,
    *,
    committee: bool = False,
    administrative: bool = False,
) -> AudienceMatch:
    matched = False
    qualifying: set[UUID] = set()
    for group in groups:
        if (
            "roles" in group
            and not roles.intersection(group["roles"])
            or group.get("committee")
            and not committee
            or group.get("administrative")
            and not administrative
        ):
            continue
        needs_office = any(
            key in group for key in ("campuses", "buildings", "floors", "offices", "relationships")
        )
        if not needs_office and scope.unrestricted:
            matched = True
            continue
        for item in offices:
            office = item.office
            if not scope.permits(building_id=office.building_id):
                continue
            values = {
                "campuses": office.building.campus_id,
                "buildings": office.building_id,
                "floors": office.floor_id,
                "offices": office.id,
            }
            if any(
                key in group and str(identifier) not in group[key]
                for key, identifier in values.items()
            ):
                continue
            for reason in item.reasons:
                kind = (
                    "OCCUPANT"
                    if reason.kind in {"OWNER_OCCUPANT", "TENANT", "AUTHORIZED_OCCUPANT"}
                    else reason.kind
                )
                if "relationships" in group and kind not in group["relationships"]:
                    continue
                matched = True
                qualifying.add(reason.relationship_id)
    return AudienceMatch(matched, frozenset(qualifying))


def match_user(
    user_id: UUID,
    institution_id: UUID,
    groups: list[dict[str, Any]],
    *,
    permission: str = "document.view",
) -> AudienceMatch:
    subject = subject_for(user_id, institution_id, permission=permission)
    return subject.match(groups) if subject else AudienceMatch(False)


def subject_for(
    user_id: UUID, institution_id: UUID, *, permission: str = "document.view"
) -> AudienceSubject | None:
    """A request-local snapshot; callers serialize sensitive reads with institution changes."""
    try:
        scope = live_scope(user_id, institution_id, permission)
    except PermissionDenied:
        return None
    roles = active_roles(user_id, institution_id)
    return AudienceSubject(
        scope,
        associations(user_id, institution_id),
        roles,
        administrative=administrator_now(user_id, institution_id),
    )


def match_context(
    context: AccessContext, groups: list[dict[str, Any]], *, permission: str = "document.view"
) -> AudienceMatch:
    require_permission(context, permission, collection=True, recent=False)
    result = match_user(context.actor_id, context.institution_id, groups, permission=permission)
    if not result.allowed:
        raise PermissionDenied("El documento no está disponible en su audiencia vigente.")
    return result


def current_recipients(institution_id: UUID, groups: list[dict[str, Any]]) -> list[UUID]:
    users = (
        InstitutionMembership.objects.filter(
            current_period(),
            institution_id=institution_id,
            user__is_active=True,
            user__account_state="ACTIVE",
        )
        .values_list("user_id", flat=True)
        .distinct()
    )
    # The common institutional audience needs no per-person real-estate lookup for
    # unrestricted non-committee grants. Every account, period and permission is still live.
    unrestricted: set[UUID] = set()
    if groups == [{"institution": True}]:
        unrestricted = set(
            RoleAssignment.objects.filter(
                current_period(),
                current_period("membership__"),
                membership__institution_id=institution_id,
                membership__institution__is_active=True,
                membership__user__is_active=True,
                membership__user__account_state="ACTIVE",
                membership__user__email_verified_at__isnull=False,
                role__rolepermission__permission__code="document.view",
                role__rolepermission__is_active=True,
                scope_type="institution",
            )
            .exclude(role__code__in=["SYSTEM_ADMIN", "COMMITTEE_MEMBER"])
            .values_list("membership__user_id", flat=True)
        )
    return [
        identifier
        for identifier in users
        if identifier in unrestricted or match_user(identifier, institution_id, groups).allowed
    ]


def people_without_accounts(institution_id: UUID, groups: list[dict[str, Any]]) -> list[UUID]:
    result = []
    scope = Scope(institution_id, True, frozenset(), frozenset())
    people = PersonRecord.objects.filter(
        institution_id=institution_id, is_active=True, profile__user__isnull=True
    )
    if {"institution": True} in groups:
        return list(people.values_list("id", flat=True))
    for person in people:
        offices = [
            item
            for item in relationship_offices(institution_id, [person.id], power="DOCUMENT_VIEW")
            if item.available
        ]
        if match_groups(groups, offices, set(), scope).allowed:
            result.append(person.id)
    return result
