"""Explicit technical recovery for an existing, currently appointed synthetic administrator."""

import os
import secrets
from datetime import timedelta
from uuid import UUID, uuid4

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection
from django.utils import timezone

from apps.core.models import User

from .accounts import _account_link, invalidate_sessions
from .administrators import reason_text
from .audit import identity_event
from .authorization import active_assignments, current_period, identity_transaction
from .crypto import token_digest
from .mail import capture_after_commit, development_recipient
from .models import AdministratorDutyPeriod, EmergencyRecovery, MfaCredential, RecoveryCode


def recover_administrator(
    institution_id: UUID, user_id: UUID, *, reason: str, confirmed: bool
) -> EmergencyRecovery:
    if not confirmed:
        raise ValidationError("La recuperación técnica requiere confirmación explícita.")
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_user")
        row = cursor.fetchone()
    if not row or row[0] != os.environ.get("DATABASE_MIGRATION_USER"):
        raise PermissionDenied(
            "Use el rol técnico local autorizado; esta operación no está disponible en el portal."
        )
    with identity_transaction(user_ids=[user_id], institution_ids=[institution_id]):
        user = User.objects.get(id=user_id, is_active=True, email_verified_at__isnull=False)
        development_recipient(user.email)
        eligible = AdministratorDutyPeriod.objects.filter(
            current_period(),
            current_period("appointment__"),
            current_period("appointment__membership__"),
            appointment__membership__user=user,
            appointment__membership__institution_id=institution_id,
            appointment__membership__institution__is_active=True,
        ).exists()
        if (
            not eligible
            or not active_assignments(user_id, institution_id)
            .filter(role__code="SYSTEM_ADMIN")
            .exists()
        ):
            raise ValidationError(
                "La recuperación no crea ni prolonga privilegios vencidos. Se requiere una "
                "habilitación vigente."
            )
        credential = MfaCredential.objects.get(user=user, enabled_at__isnull=False)
        record = EmergencyRecovery.objects.create(
            user=user,
            institution_id=institution_id,
            reason=reason_text(reason),
            correlation_id=uuid4(),
        )
        invalidate_sessions(user.id)
        _account_link(user, "password_reset")
        RecoveryCode.objects.filter(credential=credential, revoked_at__isnull=True).update(
            revoked_at=timezone.now()
        )
        raw = secrets.token_urlsafe(32)
        RecoveryCode.objects.create(
            credential=credential,
            digest=token_digest(raw),
            expires_at=timezone.now() + timedelta(minutes=30),
        )
        capture_after_commit(
            "emergency_mfa_recovery",
            user.email,
            link=f"{settings.PORTAL_ORIGIN}/portal/mfa/#recovery={raw}",
        )
        identity_event(
            "admin.emergency_recovery",
            user,
            institution_id,
            correlation_id=record.correlation_id,
            metadata={"reason_code": "policy", "after_hash": token_digest(record.reason)},
        )
        return record
