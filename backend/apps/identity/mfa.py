"""Encrypted TOTP enrollment, monotonic replay protection and single-use recovery."""

import json
import secrets
from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID

import pyotp
from cryptography.fernet import InvalidToken
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import connection
from django.db.models import Q
from django.utils import timezone
from pyotp.exceptions import OTPVerificationError

from apps.core.models import User

from .accounts import INVALID_LOGIN, invalidate_sessions
from .audit import identity_event, security_event
from .authorization import (
    AccessContext,
    active_assignments,
    administrator_now,
    authorized,
    identity_transaction,
)
from .crypto import decrypt, encrypt, token_digest
from .models import (
    InstitutionMembership,
    InstitutionPolicy,
    MfaCredential,
    RecoveryCode,
    RoleAssignment,
)
from .rate_limit import allow_attempt


def consume_totp(user_id: UUID, value: str) -> None:
    """Internal primitive: caller holds the identity transaction and rate limit."""
    if not connection.in_atomic_block:
        raise RuntimeError("Factor verification requires an identity transaction")
    credential = (
        MfaCredential.objects.select_for_update()
        .filter(user_id=user_id, enabled_at__isnull=False, recovery_required=False)
        .first()
    )
    if not credential:
        raise ValidationError(INVALID_LOGIN)
    try:
        counter = pyotp.TOTP(decrypt(credential.encrypted_secret)).verify_and_get_timecode(
            value,
            for_time=timezone.now(),
            valid_window=settings.IDENTITY_TOTP_WINDOW,
        )
    except OTPVerificationError as exc:
        raise ValidationError(INVALID_LOGIN) from exc
    if counter <= credential.last_counter:
        raise ValidationError(INVALID_LOGIN)
    credential.last_counter = counter
    credential.save(update_fields=["last_counter", "updated_at"])


def consume_recovery(user_id: UUID, value: str) -> None:
    if not connection.in_atomic_block:
        raise RuntimeError("Recovery requires an identity transaction")
    code = (
        RecoveryCode.objects.select_for_update()
        .filter(Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now()))
        .filter(
            credential__user_id=user_id,
            credential__enabled_at__isnull=False,
            digest=token_digest(value.strip()),
            consumed_at__isnull=True,
            revoked_at__isnull=True,
        )
        .first()
    )
    if code is None:
        raise ValidationError(INVALID_LOGIN)
    code.consumed_at = timezone.now()
    code.save(update_fields=["consumed_at", "updated_at"])
    invalidate_sessions(user_id)
    # Recovery authorizes only enrollment. It never disables the currently registered factor.
    # Losing a factor does not silently remove the institution's last administrative coverage.
    user = User.objects.get(id=user_id)
    for membership in InstitutionMembership.objects.filter(user_id=user_id):
        identity_event("mfa.recovered", user, membership.institution_id, actor_id=user_id)


def verify_factor(
    user_id: UUID,
    value: str,
    *,
    recovery: bool = False,
    origin: str = "",
    expected_version: int | None = None,
) -> int:
    if not allow_attempt("mfa", str(user_id), origin):
        security_event("mfa.failed")
        raise ValidationError(INVALID_LOGIN)
    try:
        with identity_transaction(user_ids=[user_id]):
            user = User.objects.get(id=user_id)
            if (
                not user.is_active
                or not user.email_verified_at
                or (expected_version is not None and user.auth_version != expected_version)
            ):
                raise ValidationError(INVALID_LOGIN)
            if recovery:
                consume_recovery(user_id, value)
            else:
                consume_totp(user_id, value)
            user.refresh_from_db()
            return user.auth_version
    except ValidationError:
        security_event("mfa.failed")
        raise


def prepare_enrollment(user: User) -> str:
    """Return an encrypted, expiring envelope; store only in the server session."""
    return encrypt(
        json.dumps(
            {
                "user": str(user.id),
                "version": user.auth_version,
                "expires": (timezone.now() + timedelta(minutes=10)).timestamp(),
                "secret": pyotp.random_base32(),
            }
        )
    )


def enrollment_secret(envelope: str, user: User) -> str:
    try:
        data = json.loads(decrypt(envelope))
    except (ValueError, InvalidToken) as exc:
        raise ValidationError("La configuración MFA no es válida; vuelva a iniciarla.") from exc
    if (
        data["user"] != str(user.id)
        or data["version"] != user.auth_version
        or timezone.now().timestamp() >= data["expires"]
    ):
        raise ValidationError("La configuración MFA venció; vuelva a iniciarla.")
    return str(data["secret"])


def replace_recovery_codes(credential: MfaCredential) -> list[str]:
    RecoveryCode.objects.filter(credential=credential, revoked_at__isnull=True).update(
        revoked_at=timezone.now()
    )
    codes = [secrets.token_urlsafe(18) for _ in range(10)]
    RecoveryCode.objects.bulk_create(
        [RecoveryCode(credential=credential, digest=token_digest(value)) for value in codes]
    )
    return codes


@dataclass(frozen=True)
class EnrollmentResult:
    codes: list[str]
    auth_version: int


def complete_enrollment(
    user_id: UUID, envelope: str, value: str, *, origin: str = ""
) -> EnrollmentResult:
    """Authentication/reauthentication is checked by the portal before calling this primitive."""
    if not allow_attempt("mfa", str(user_id), origin):
        raise ValidationError(INVALID_LOGIN)
    with identity_transaction(user_ids=[user_id]):
        user = User.objects.get(id=user_id)
        if not user.is_active or not user.email_verified_at:
            raise ValidationError(INVALID_LOGIN)
        secret = enrollment_secret(envelope, user)
        try:
            counter = pyotp.TOTP(secret).verify_and_get_timecode(
                value,
                for_time=timezone.now(),
                valid_window=settings.IDENTITY_TOTP_WINDOW,
            )
        except OTPVerificationError as exc:
            raise ValidationError(INVALID_LOGIN) from exc
        credential, _ = MfaCredential.objects.update_or_create(
            user=user,
            defaults={
                "encrypted_secret": encrypt(secret),
                "enabled_at": timezone.now(),
                "last_counter": counter,
                "recovery_required": False,
            },
        )
        codes = replace_recovery_codes(credential)
        invalidate_sessions(user.id)
        for membership in InstitutionMembership.objects.filter(user=user):
            if (
                administrator_now(user.id, membership.institution_id)
                and active_assignments(user.id, membership.institution_id)
                .filter(role__code="SYSTEM_ADMIN")
                .exists()
            ):
                InstitutionPolicy.objects.update_or_create(
                    institution_id=membership.institution_id,
                    defaults={"administrator_protection": True},
                )
            identity_event("mfa.enabled", user, membership.institution_id, actor_id=user.id)
        user.refresh_from_db()
        return EnrollmentResult(codes, user.auth_version)


def regenerate_codes(context: AccessContext) -> list[str]:
    with authorized(context, "profile.update_self", recent=True):
        credential = MfaCredential.objects.select_for_update().get(
            user_id=context.actor_id, enabled_at__isnull=False
        )
        codes = replace_recovery_codes(credential)
        invalidate_sessions(context.actor_id)
        identity_event(
            "mfa.codes_regenerated", credential.user, context.institution_id, context=context
        )
        return codes


def disable_mfa(context: AccessContext) -> None:
    with authorized(context, "profile.update_self", recent=True):
        if (
            RoleAssignment.objects.filter(
                membership__user_id=context.actor_id, role__code="SYSTEM_ADMIN", is_active=True
            )
            .filter(Q(ends_at__isnull=True) | Q(ends_at__gt=timezone.now()))
            .exists()
        ):
            raise ValidationError("El MFA es obligatorio para administradores de sistemas.")
        credential = MfaCredential.objects.get(user_id=context.actor_id, enabled_at__isnull=False)
        credential.enabled_at = None
        credential.save(update_fields=["enabled_at", "updated_at"])
        RecoveryCode.objects.filter(credential=credential, revoked_at__isnull=True).update(
            revoked_at=timezone.now()
        )
        invalidate_sessions(context.actor_id)
        identity_event("mfa.disabled", credential.user, context.institution_id, context=context)
