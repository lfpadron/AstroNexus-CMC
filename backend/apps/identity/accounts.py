"""Account lifecycle and single-use links. Tokens never enter an audit record."""

import secrets
from datetime import timedelta
from uuid import UUID

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import F
from django.utils import timezone

from apps.core.models import User

from .audit import identity_event, security_event
from .authorization import (
    AccessContext,
    authorized,
    current_period,
    identity_transaction,
    member_user,
)
from .crypto import token_digest
from .mail import capture_after_commit, development_recipient
from .models import (
    AccountToken,
    InstitutionMembership,
    Invitation,
    MfaCredential,
    PersonProfile,
    PortalSession,
)
from .policy import ROLE_GRANTS
from .provisioning import assign_initial_roles
from .rate_limit import allow_attempt

INVALID_LINK = "El enlace no es válido, ya fue utilizado o venció. Solicite uno nuevo."
INVALID_LOGIN = "No fue posible verificar los datos de acceso."


def invalidate_sessions(user_id: UUID) -> None:
    User.objects.filter(id=user_id).update(auth_version=F("auth_version") + 1)
    PortalSession.objects.filter(user_id=user_id, revoked_at__isnull=True).update(
        revoked_at=timezone.now()
    )


def issue_invitation(
    membership: InstitutionMembership,
    roles: list[str],
    *,
    context: AccessContext | None = None,
) -> Invitation:
    """Internal primitive; caller must hold the membership/institution transaction."""
    if not roles or set(roles) - ROLE_GRANTS.keys():
        raise ValidationError("Seleccione al menos un rol válido.")
    email = development_recipient(membership.user.email)
    for previous in Invitation.objects.filter(membership=membership, state="ISSUED"):
        previous.state = "REVOKED"
        previous.revoked_at = timezone.now()
        previous.save(update_fields=["state", "revoked_at", "updated_at"])
        identity_event("invitation.revoked", previous, membership.institution_id, context=context)
    raw = secrets.token_urlsafe(32)
    invitation = Invitation.objects.create(
        membership=membership,
        recipient_email=email,
        token_digest=token_digest(raw),
        role_codes=sorted(set(roles)),
        issued_by_id=context.actor_id if context else None,
        expires_at=timezone.now() + timedelta(hours=72),
    )
    capture_after_commit(
        "invitation", email, link=f"{settings.PORTAL_ORIGIN}/portal/activate/#token={raw}"
    )
    identity_event("invitation.issued", invitation, membership.institution_id, context=context)
    return invitation


def invite_user(context: AccessContext, email: str, roles: list[str]) -> Invitation:
    email = development_recipient(email)
    existing = User.objects.filter(email=email).first()
    with authorized(
        context, "identity.invite_users", target_users=[existing.id] if existing else []
    ):
        user = User.objects.filter(email=email).first()
        if user is None:
            user = User.objects.create_user(
                email, is_active=False, account_state="PENDING_ACTIVATION"
            )
        elif user.account_state not in {"ACTIVE", "PENDING_ACTIVATION"}:
            raise ValidationError("La cuenta requiere una revisión de su estado antes de invitar.")
        membership, _ = InstitutionMembership.objects.get_or_create(
            user=user, institution_id=context.institution_id
        )
        if not membership.is_active:
            raise ValidationError("La relación institucional está inactiva.")
        return issue_invitation(membership, roles, context=context)


def manage_invitation(context: AccessContext, identifier: UUID, *, resend: bool) -> Invitation:
    permission = "identity.resend_invitation" if resend else "identity.revoke_invitation"
    with authorized(context, permission):
        invitation = Invitation.objects.select_related("membership__user").get(
            id=identifier, membership__institution_id=context.institution_id
        )
        if invitation.state != "ISSUED":
            raise ValidationError("La invitación ya fue consumida o revocada.")
        if resend:
            return issue_invitation(invitation.membership, invitation.role_codes, context=context)
        invitation.state = "REVOKED"
        invitation.revoked_at = timezone.now()
        invitation.save(update_fields=["state", "revoked_at", "updated_at"])
        identity_event("invitation.revoked", invitation, context.institution_id, context=context)
        return invitation


def activate_account(
    raw: str,
    *,
    password: str,
    first_name: str,
    last_name: str,
    primary_phone: str,
    factor: str = "",
    origin: str = "",
) -> User:
    digest = token_digest(raw)
    if not allow_attempt("activation", digest, origin):
        raise ValidationError(INVALID_LINK)
    candidate = Invitation.objects.select_related("membership").filter(token_digest=digest).first()
    if candidate is None:
        raise ValidationError(INVALID_LINK)
    membership = candidate.membership
    with identity_transaction(
        user_ids=[membership.user_id], institution_ids=[membership.institution_id]
    ):
        invitation = Invitation.objects.select_for_update().get(id=candidate.id)
        membership = InstitutionMembership.objects.select_related("institution").get(
            id=membership.id
        )
        user = User.objects.get(id=membership.user_id)
        now = timezone.now()
        if (
            invitation.state != "ISSUED"
            or invitation.expires_at <= now
            or invitation.recipient_email != user.email
            or not membership.is_active
            or not membership.institution.is_active
            or user.account_state not in {"ACTIVE", "PENDING_ACTIVATION"}
        ):
            raise ValidationError(INVALID_LINK)
        if user.account_state == "ACTIVE":
            # An invitation to another institution never replaces an existing credential/profile.
            if not user.check_password(password):
                raise ValidationError(INVALID_LOGIN)
            if MfaCredential.objects.filter(user=user, enabled_at__isnull=False).exists():
                from .mfa import consume_totp

                consume_totp(user.id, factor)
        else:
            if not all(value.strip() for value in [first_name, last_name, primary_phone]):
                raise ValidationError("Nombre, apellidos y teléfono principal son obligatorios.")
            profile, _ = PersonProfile.objects.update_or_create(
                user=user,
                defaults={
                    "first_name": first_name.strip(),
                    "last_name": last_name.strip(),
                    "primary_phone": primary_phone.strip(),
                },
            )
            profile.full_clean()
            user.profile = profile
            validate_password(password, user)
            user.set_password(password)
            user.email_verified_at = now
            user.account_state, user.is_active = "ACTIVE", True
            user.save(update_fields=["password", "email_verified_at", "account_state", "is_active"])
            identity_event("account.activated", user, membership.institution_id, actor_id=user.id)
        assign_initial_roles(membership, invitation.role_codes, actor_id=user.id)
        invitation.state, invitation.consumed_at = "CONSUMED", now
        invitation.save(update_fields=["state", "consumed_at", "updated_at"])
        identity_event(
            "invitation.consumed", invitation, membership.institution_id, actor_id=user.id
        )
        user.refresh_from_db()
        return user


def password_login(email: str, password: str, *, origin: str = "") -> User:
    canonical = email.strip().lower()
    if not allow_attempt("login", canonical, origin):
        security_event("login.throttled")
        raise ValidationError(INVALID_LOGIN)
    user = User.objects.filter(email=canonical).first()
    if user is None:
        make_password(password)  # Same password hasher cost for an unknown identity.
        valid = False
    else:
        valid = user.check_password(password)
    if not user or not valid or not user.is_active or not user.email_verified_at:
        security_event("login.failed")
        raise ValidationError(INVALID_LOGIN)
    return user


def request_password_reset(email: str, *, origin: str = "") -> None:
    canonical = email.strip().lower()
    if not allow_attempt("recovery", canonical, origin):
        return
    user = User.objects.filter(
        email=canonical, is_active=True, email_verified_at__isnull=False
    ).first()
    if user:
        with identity_transaction(user_ids=[user.id]):
            user.refresh_from_db()
            if user.is_active:
                _account_link(user, "password_reset")
    security_event("recovery.requested", successful=True)


def _account_link(user: User, kind: str, *, new_email: str = "") -> AccountToken:
    AccountToken.objects.filter(
        user=user, kind=kind, consumed_at__isnull=True, revoked_at__isnull=True
    ).update(revoked_at=timezone.now())
    raw = secrets.token_urlsafe(32)
    token = AccountToken.objects.create(
        user=user,
        kind=kind,
        token_digest=token_digest(raw),
        new_email=new_email,
        expires_at=timezone.now() + timedelta(minutes=30),
    )
    route = "password/reset/confirm" if kind == "password_reset" else "profile/email/confirm"
    capture_after_commit(
        kind, new_email or user.email, link=f"{settings.PORTAL_ORIGIN}/portal/{route}/#token={raw}"
    )
    return token


def consume_account_link(raw: str, *, kind: str, password: str = "", origin: str = "") -> None:
    digest = token_digest(raw)
    if kind not in {"password_reset", "email_change"} or not allow_attempt(
        "activation", digest, origin
    ):
        raise ValidationError(INVALID_LINK)
    candidate = AccountToken.objects.filter(token_digest=digest, kind=kind).first()
    if not candidate:
        raise ValidationError(INVALID_LINK)
    with identity_transaction(user_ids=[candidate.user_id]):
        token = AccountToken.objects.select_for_update().get(id=candidate.id)
        user = User.objects.get(id=token.user_id)
        if (
            token.consumed_at
            or token.revoked_at
            or token.expires_at <= timezone.now()
            or not user.is_active
        ):
            raise ValidationError(INVALID_LINK)
        if kind == "password_reset":
            validate_password(password, user)
            user.set_password(password)
            user.save(update_fields=["password"])
            event = "password.recovered"
        else:
            old_email = user.email
            if User.objects.exclude(id=user.id).filter(email=token.new_email).exists():
                raise ValidationError(INVALID_LINK)
            user.email = token.new_email
            user.email_verified_at = timezone.now()
            user.save(update_fields=["email", "email_verified_at"])
            capture_after_commit("email_changed_notice", old_email)
            event = "email.changed"
        token.consumed_at = timezone.now()
        token.save(update_fields=["consumed_at", "updated_at"])
        invalidate_sessions(user.id)
        for membership in InstitutionMembership.objects.filter(user=user):
            identity_event(event, user, membership.institution_id, actor_id=user.id)


def change_password(context: AccessContext, old_password: str, new_password: str) -> None:
    with authorized(context, "profile.update_self", recent=True):
        user = User.objects.get(id=context.actor_id)
        if not user.check_password(old_password):
            raise ValidationError(INVALID_LOGIN)
        validate_password(new_password, user)
        user.set_password(new_password)
        user.save(update_fields=["password"])
        invalidate_sessions(user.id)
        identity_event("password.changed", user, context.institution_id, context=context)


def request_email_change(context: AccessContext, email: str) -> None:
    email = development_recipient(email)
    with authorized(context, "profile.update_self", recent=True):
        user = User.objects.get(id=context.actor_id)
        if email == user.email or User.objects.filter(email=email).exists():
            raise ValidationError("No es posible utilizar ese correo principal.")
        _account_link(user, "email_change", new_email=email)
        capture_after_commit("email_change_requested_notice", user.email)
        identity_event("email.change_requested", user, context.institution_id, context=context)


def change_account_state(context: AccessContext, user_id: UUID, state: str) -> None:
    events = {"SUSPENDED": "suspended", "DEACTIVATED": "deactivated", "ACTIVE": "reactivated"}
    permissions = {
        "SUSPENDED": "suspend_user",
        "DEACTIVATED": "deactivate_user",
        "ACTIVE": "reactivate_user",
    }
    if state not in events:
        raise ValidationError("Estado de cuenta inválido.")
    with authorized(context, "identity." + permissions[state], target_users=[user_id]):
        user = member_user(context, user_id)
        if user.account_state == "PENDING_ACTIVATION" or not user.email_verified_at:
            raise ValidationError("La cuenta debe completar primero su activación.")
        user.account_state, user.is_active = state, state == "ACTIVE"
        user.save(update_fields=["account_state", "is_active"])
        invalidate_sessions(user.id)
        identity_event("account." + events[state], user, context.institution_id, context=context)


def revoke_sessions(context: AccessContext, user_id: UUID, session_id: UUID | None = None) -> None:
    permission = (
        "profile.update_self" if user_id == context.actor_id else "identity.revoke_sessions"
    )
    with authorized(context, permission, target_users=[user_id], recent=True):
        user = member_user(context, user_id)
        if session_id:
            session = PortalSession.objects.get(
                id=session_id, user=user, institution_id=context.institution_id
            )
            if session.revoked_at:
                return
            session.revoked_at = timezone.now()
            session.save(update_fields=["revoked_at", "updated_at"])
            identity_event("session.revoked", session, context.institution_id, context=context)
        else:
            invalidate_sessions(user.id)
            identity_event("session.revoked", user, context.institution_id, context=context)


def active_membership(user: User, institution_id: UUID | None = None) -> InstitutionMembership:
    memberships = InstitutionMembership.objects.filter(
        current_period(), user=user, institution__is_active=True
    ).order_by("created_at", "id")
    membership = (
        memberships.filter(institution_id=institution_id).first()
        if institution_id
        else memberships.first()
    )
    if membership is None:
        raise PermissionDenied("No hay una relación institucional vigente.")
    return membership
