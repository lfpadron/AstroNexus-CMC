"""Single authorization authority, rechecked inside sensitive transactions."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from uuid import UUID, uuid4

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import connection, transaction
from django.db.models import Q, QuerySet
from django.http import HttpRequest
from django.utils import timezone

from apps.core.middleware import correlation_id
from apps.core.models import User

from .crypto import token_digest
from .models import (
    AdministratorDutyPeriod,
    InstitutionMembership,
    MfaCredential,
    PortalSession,
    RoleAssignment,
)
from .policy import SELF_PERMISSIONS, SENSITIVE_PERMISSIONS


@dataclass(frozen=True)
class AccessContext:
    actor_id: UUID
    institution_id: UUID
    session_id: UUID
    correlation_id: UUID = field(default_factory=uuid4)
    channel: str = "web"


@dataclass(frozen=True)
class Scope:
    institution_id: UUID
    unrestricted: bool
    buildings: frozenset[UUID]
    service_areas: frozenset[UUID]

    def permits(self, *, building_id: UUID | None = None, area_id: UUID | None = None) -> bool:
        return self.unrestricted or bool(
            (building_id and building_id in self.buildings)
            or (area_id and area_id in self.service_areas)
        )


def current_period(prefix: str = "", *, at: datetime | None = None) -> Q:
    instant = at or timezone.now()
    return Q(**{prefix + "is_active": True, prefix + "starts_at__lte": instant}) & (
        Q(**{prefix + "ends_at__isnull": True}) | Q(**{prefix + "ends_at__gt": instant})
    )


def administrator_now(user_id: UUID, institution_id: UUID, *, at: datetime | None = None) -> bool:
    return AdministratorDutyPeriod.objects.filter(
        current_period(at=at),
        current_period("appointment__", at=at),
        current_period("appointment__membership__", at=at),
        appointment__membership__user_id=user_id,
        appointment__membership__institution_id=institution_id,
        appointment__membership__user__is_active=True,
        appointment__membership__user__account_state="ACTIVE",
        appointment__membership__user__mfa_credential__enabled_at__isnull=False,
        appointment__membership__user__mfa_credential__recovery_required=False,
    ).exists()


def active_assignments(user_id: UUID, institution_id: UUID) -> QuerySet[RoleAssignment]:
    return RoleAssignment.objects.filter(
        current_period(),
        current_period("membership__"),
        membership__user_id=user_id,
        membership__institution_id=institution_id,
        membership__institution__is_active=True,
    ).select_related("role", "membership")


def session_valid(session: PortalSession, *, at: datetime | None = None) -> bool:
    instant = at or timezone.now()
    user = session.user
    if (
        session.revoked_at
        or session.auth_version != user.auth_version
        or not user.is_active
        or user.account_state != "ACTIVE"
        or user.email_verified_at is None
        or instant >= session.absolute_expires_at
    ):
        return False
    admin = session.administrative or bool(
        session.institution_id and administrator_now(user.id, session.institution_id, at=instant)
    )
    idle, absolute = (1800, 28800) if admin else (7200, 86400)
    if instant >= session.last_activity_at + timedelta(seconds=idle):
        return False
    if instant >= session.authenticated_at + timedelta(seconds=absolute):
        return False
    credential = MfaCredential.objects.filter(user=user, enabled_at__isnull=False).first()
    return not credential or session.mfa_at is not None or session.recovery_only


def request_context(request: HttpRequest) -> AccessContext:
    actor_id = request.user.pk
    if not request.user.is_authenticated or actor_id is None:
        raise PermissionDenied("Se requiere una sesión válida.")
    try:
        session_id = UUID(str(request.session.get("portal_session", "")))
        session = PortalSession.objects.select_related("user").get(
            id=session_id,
            user_id=actor_id,
            key_digest=token_digest(request.session.session_key or ""),
        )
    except (ValueError, PortalSession.DoesNotExist) as exc:
        raise PermissionDenied("Se requiere una sesión válida.") from exc
    if not session_valid(session) or session.institution_id is None:
        raise PermissionDenied("Se requiere una sesión válida.")
    return AccessContext(
        actor_id=session.user_id,
        institution_id=session.institution_id,
        session_id=session.id,
        correlation_id=UUID(correlation_id.get()) if correlation_id.get() else uuid4(),
        channel="api" if request.path.startswith("/api/") else "web",
    )


def require_permission(
    context: AccessContext,
    permission: str,
    *,
    building_id: UUID | None = None,
    area_id: UUID | None = None,
    collection: bool = False,
    recent: bool | None = None,
) -> Scope:
    try:
        session = PortalSession.objects.select_related("user").get(
            id=context.session_id, user_id=context.actor_id, institution_id=context.institution_id
        )
    except PortalSession.DoesNotExist as exc:
        raise PermissionDenied("Sesión no autorizada.") from exc
    if not session_valid(session) or session.recovery_only:
        raise PermissionDenied("Sesión no autorizada.")
    assignments = active_assignments(context.actor_id, context.institution_id).filter(
        role__rolepermission__permission__code=permission,
        role__rolepermission__is_active=True,
    )
    valid = []
    for assignment in assignments:
        if assignment.role.code == "COMMITTEE_MEMBER" and permission not in SELF_PERMISSIONS:
            from apps.real_estate_relationships.models import CommitteeAppointment

            if not CommitteeAppointment.objects.filter(
                current_period(),
                membership_id=assignment.membership_id,
                institution_id=context.institution_id,
            ).exists():
                continue
        if assignment.role.code == "SYSTEM_ADMIN" and permission not in SELF_PERMISSIONS:
            if not session.mfa_at or not administrator_now(
                context.actor_id, context.institution_id
            ):
                continue
            if not session.administrative:
                # Acquire institution/user locks before touching the session row. A direct
                # UPDATE here could deadlock with a simultaneous account/session revocation.
                with identity_transaction(
                    user_ids=[context.actor_id], institution_ids=[context.institution_id]
                ):
                    session = PortalSession.objects.select_related("user").get(id=session.id)
                    if not session_valid(session):
                        raise PermissionDenied("Sesión revocada durante la comprobación.")
                    session.administrative = True
                    session.absolute_expires_at = min(
                        session.absolute_expires_at, session.authenticated_at + timedelta(hours=8)
                    )
                    session.save(
                        update_fields=["administrative", "absolute_expires_at", "updated_at"]
                    )
                return require_permission(
                    context,
                    permission,
                    building_id=building_id,
                    area_id=area_id,
                    collection=collection,
                    recent=recent,
                )
        valid.append(assignment)
    scope = Scope(
        context.institution_id,
        any(item.scope_type == "institution" for item in valid),
        frozenset(
            item.scope_id for item in valid if item.scope_type == "building" and item.scope_id
        ),
        frozenset(
            item.scope_id for item in valid if item.scope_type == "service_area" and item.scope_id
        ),
    )
    if not valid or (
        not collection and not scope.permits(building_id=building_id, area_id=area_id)
    ):
        raise PermissionDenied("No cuenta con permiso para esta operación y ámbito.")
    needs_recent = permission in SENSITIVE_PERMISSIONS if recent is None else recent
    if needs_recent and (
        session.reauthenticated_at is None
        or timezone.now()
        >= session.reauthenticated_at + timedelta(seconds=settings.IDENTITY_REAUTH_SECONDS)
    ):
        raise PermissionDenied("Confirme su identidad nuevamente antes de esta operación.")
    return scope


@contextmanager
def identity_transaction(
    *, user_ids: list[UUID] | None = None, institution_ids: list[UUID] | None = None
) -> Iterator[None]:
    """Institution locks precede user locks; acquisition order is deterministic."""
    users = sorted(set(user_ids or []))
    institutions = set(institution_ids or [])
    institutions.update(
        InstitutionMembership.objects.filter(user_id__in=users).values_list(
            "institution_id", flat=True
        )
    )
    with transaction.atomic():
        with connection.cursor() as cursor:
            for identifier in sorted(institutions):
                cursor.execute("SELECT identity_lock_institution(%s)", [identifier])
            for identifier in users:
                cursor.execute("SELECT identity_lock_user(%s)", [identifier])
        yield
        # Force constraints here so errors are reported inside the service boundary.
        with connection.cursor() as cursor:
            cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
            cursor.execute("SET CONSTRAINTS ALL DEFERRED")


@contextmanager
def authorized(
    context: AccessContext,
    permission: str,
    *,
    target_users: list[UUID] | None = None,
    building_id: UUID | None = None,
    area_id: UUID | None = None,
    collection: bool = False,
    recent: bool | None = None,
) -> Iterator[Scope]:
    with identity_transaction(
        user_ids=[context.actor_id, *(target_users or [])], institution_ids=[context.institution_id]
    ):
        yield require_permission(
            context,
            permission,
            building_id=building_id,
            area_id=area_id,
            collection=collection,
            recent=recent,
        )


def member_user(context: AccessContext, user_id: UUID) -> User:
    if not InstitutionMembership.objects.filter(
        user_id=user_id, institution_id=context.institution_id
    ).exists():
        raise PermissionDenied("Usuario fuera del ámbito autorizado.")
    return User.objects.get(id=user_id)
