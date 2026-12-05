"""Server-side session binding and short-lived authentication steps."""

from datetime import timedelta
from uuid import UUID

from django.contrib.auth import login, logout
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpRequest
from django.utils import timezone

from apps.core.models import User

from .accounts import INVALID_LOGIN, active_membership, password_login
from .audit import identity_event, security_event
from .authorization import (
    AccessContext,
    active_assignments,
    administrator_now,
    identity_transaction,
    session_valid,
)
from .crypto import token_digest
from .mfa import verify_factor
from .models import MfaCredential, PortalSession


def begin_authentication(request: HttpRequest, user: User, *, recovery: bool = False) -> None:
    request.session.flush()
    request.session["authentication_step"] = {
        "user": str(user.id),
        "version": user.auth_version,
        "expires": (timezone.now() + timedelta(minutes=10)).timestamp(),
        "recovery": recovery,
    }
    request.session.set_expiry(600)


def pending_user(request: HttpRequest) -> User:
    step = request.session.get("authentication_step", {})
    try:
        user = User.objects.get(
            id=UUID(step["user"]), is_active=True, email_verified_at__isnull=False
        )
        if step["version"] != user.auth_version or timezone.now().timestamp() >= step["expires"]:
            raise ValidationError(INVALID_LOGIN)
    except (KeyError, ValueError, User.DoesNotExist) as exc:
        raise ValidationError(INVALID_LOGIN) from exc
    return user


def requires_mfa_setup(user: User, institution_id: UUID | None = None) -> bool:
    membership = active_membership(user, institution_id)
    return (
        active_assignments(user.id, membership.institution_id)
        .filter(role__code="SYSTEM_ADMIN")
        .exists()
        and not MfaCredential.objects.filter(user=user, enabled_at__isnull=False).exists()
    )


def establish_session(
    request: HttpRequest,
    user_id: UUID,
    *,
    mfa: bool,
    expected_version: int,
    recovery_only: bool = False,
    institution_id: UUID | None = None,
) -> PortalSession:
    with identity_transaction(user_ids=[user_id]):
        user = User.objects.get(id=user_id, is_active=True, email_verified_at__isnull=False)
        if user.auth_version != expected_version:
            raise PermissionDenied(INVALID_LOGIN)
        membership = active_membership(user, institution_id)
        credential = MfaCredential.objects.filter(user=user, enabled_at__isnull=False).first()
        if (credential and not mfa and not recovery_only) or requires_mfa_setup(
            user, membership.institution_id
        ):
            raise PermissionDenied("Complete la verificación MFA.")
        now = timezone.now()
        admin = administrator_now(user.id, membership.institution_id)
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        request.session.cycle_key()
        session = PortalSession.objects.create(
            user=user,
            institution_id=membership.institution_id,
            key_digest=token_digest(request.session.session_key or ""),
            authenticated_at=now,
            last_activity_at=now,
            absolute_expires_at=now + timedelta(hours=8 if admin else 24),
            mfa_at=now if mfa else None,
            reauthenticated_at=now,
            auth_version=user.auth_version,
            recovery_only=recovery_only,
            administrative=admin,
        )
        request.session.pop("authentication_step", None)
        request.session.pop("mfa_enrollment", None)
        request.session["portal_session"] = str(session.id)
        request.session.set_expiry(8 * 3600 if admin else 24 * 3600)
        security_event(
            "login.succeeded",
            successful=True,
            actor_id=user.id,
            institution_id=membership.institution_id,
        )
        return session


def reauthenticate(
    request: HttpRequest, context: AccessContext, password: str, factor: str
) -> None:
    user = User.objects.get(id=context.actor_id)
    password_login(user.email, password, origin=request.META.get("REMOTE_ADDR", ""))
    version = user.auth_version
    if MfaCredential.objects.filter(user=user, enabled_at__isnull=False).exists():
        verify_factor(user.id, factor, origin=request.META.get("REMOTE_ADDR", ""))
    with identity_transaction(user_ids=[user.id]):
        session = PortalSession.objects.select_related("user").get(id=context.session_id)
        if (
            not session_valid(session)
            or session.user.auth_version != version
            or session.recovery_only
        ):
            raise PermissionDenied(INVALID_LOGIN)
        request.session.cycle_key()
        session.key_digest = token_digest(request.session.session_key or "")
        session.reauthenticated_at = timezone.now()
        session.save(update_fields=["key_digest", "reauthenticated_at", "updated_at"])


def end_session(request: HttpRequest) -> None:
    identifier = request.session.get("portal_session")
    if identifier and request.user.is_authenticated and request.user.pk is not None:
        with identity_transaction(user_ids=[request.user.pk]):
            session = PortalSession.objects.filter(
                id=identifier, user_id=request.user.pk, revoked_at__isnull=True
            ).first()
            if session:
                session.revoked_at = timezone.now()
                session.save(update_fields=["revoked_at", "updated_at"])
                identity_event(
                    "session.revoked", session, session.institution_id, actor_id=request.user.pk
                )
    logout(request)


def touch_session(context: AccessContext) -> None:
    with identity_transaction(
        user_ids=[context.actor_id], institution_ids=[context.institution_id]
    ):
        session = PortalSession.objects.select_related("user").get(id=context.session_id)
        if not session_valid(session):
            raise PermissionDenied("La sesión ya no es válida.")
        session.last_activity_at = timezone.now()
        session.save(update_fields=["last_activity_at", "updated_at"])
