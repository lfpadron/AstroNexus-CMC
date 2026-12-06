import io
from datetime import timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from apps.audit.models import AuditEvent
from apps.identity.accounts import consume_account_link, password_login
from apps.identity.crypto import cipher, decrypt, encrypt
from apps.identity.emergency import recover_administrator
from apps.identity.mail import capture_after_commit, development_recipient, read_captured_mail
from apps.identity.mfa import verify_factor
from apps.identity.models import EmergencyRecovery, Invitation, MailDelivery, RecoveryCode
from cryptography.fernet import Fernet
from django.core.exceptions import ImproperlyConfigured, PermissionDenied, ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import DatabaseError, transaction
from django.utils import timezone

from tests.identity_helpers import activate, context_for, enroll, last_link
from tests.test_identity_authentication import captured_invitation
from tests.test_identity_directory import administrator
from tests.test_identity_foundation import generated_password, institution

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def private_capture(settings: Any, tmp_path: Path) -> None:
    settings.IDENTITY_ENCRYPTION_KEYS = Fernet.generate_key().decode("ascii")
    settings.IDENTITY_PRIVATE_ROOT = tmp_path / "private"
    settings.IDENTITY_KEY_FILE = tmp_path / "keys" / "primary.key"


def test_CMD_key_generation_preservation_and_missing_or_invalid_configuration(
    settings: Any,
) -> None:
    output = io.StringIO()
    with pytest.raises(CommandError):
        call_command("init_identity_key", stdout=output)
    call_command("init_identity_key", "--confirm", stdout=output)
    path = Path(settings.IDENTITY_KEY_FILE)
    before = path.read_bytes()
    call_command("init_identity_key", "--confirm", stdout=output)
    assert before == path.read_bytes()
    leaked = before.decode() in output.getvalue()
    assert leaked is False
    settings.IDENTITY_ENCRYPTION_KEYS = ""
    assert decrypt(encrypt("dato sintético")) == "dato sintético"
    settings.IDENTITY_KEY_FILE = path.with_name("absent.key")
    with pytest.raises(ImproperlyConfigured):
        cipher()
    settings.IDENTITY_ENCRYPTION_KEYS = "invalid"
    with pytest.raises(ImproperlyConfigured):
        cipher()
    settings.IDENTITY_LOCAL_MAIL = False
    with pytest.raises(CommandError):
        call_command("init_identity_key", "--confirm", stdout=output)


def test_CMD_bootstrap_resend_and_mailbox_never_print_tokens(
    django_capture_on_commit_callbacks: Any, monkeypatch: Any, settings: Any
) -> None:
    owner = institution()
    email = f"{uuid4().hex}@example.test"
    output = io.StringIO()
    with pytest.raises(ValidationError):
        call_command(
            "bootstrap_administrator",
            "--institution",
            str(owner.id),
            "--email",
            email,
            stdout=output,
        )
    with django_capture_on_commit_callbacks(execute=True):
        call_command(
            "bootstrap_administrator",
            "--institution",
            str(owner.id),
            "--email",
            email,
            "--confirm",
            stdout=output,
        )
    old_link = last_link("invitation")
    with django_capture_on_commit_callbacks(execute=True):
        call_command(
            "bootstrap_administrator",
            "--institution",
            str(owner.id),
            "--email",
            email,
            "--resend",
            "--confirm",
            stdout=output,
        )
    assert Invitation.objects.filter(state="REVOKED").count() == 1
    with pytest.raises(ValidationError):
        activate(old_link)
    delivery = MailDelivery.objects.latest("created_at")
    opened = []
    monkeypatch.setattr(
        "apps.identity.management.commands.local_mailbox.webbrowser.open",
        lambda path: opened.append(path),
    )
    call_command("local_mailbox", stdout=output)
    call_command("local_mailbox", "--open", str(delivery.id), stdout=output)
    leaked = old_link in output.getvalue() or last_link("invitation") in output.getvalue()
    assert leaked is False and len(opened) == 1
    settings.IDENTITY_LOCAL_MAIL = False
    with pytest.raises(CommandError):
        call_command("local_mailbox", stdout=output)
    with pytest.raises(ValidationError):
        read_captured_mail(delivery.id)


def test_MAIL_real_recipient_blocked_capture_after_commit_failure_and_rollback(
    django_capture_on_commit_callbacks: Any, monkeypatch: Any
) -> None:
    with pytest.raises(ValidationError):
        development_recipient("synthetic@unauthorized-domain.com")
    with (
        django_capture_on_commit_callbacks(execute=True),
        pytest.raises(ValidationError),
        transaction.atomic(),
    ):
        capture_after_commit("rollback_test", "synthetic@example.test")
        raise ValidationError("Reversión de prueba")
    assert not MailDelivery.objects.filter(kind="rollback_test").exists()

    def failure(*args: Any, **kwargs: Any) -> None:
        raise OSError("Synthetic capture failure")

    monkeypatch.setattr("apps.identity.mail.private_write", failure)
    with django_capture_on_commit_callbacks(execute=True):
        delivery = capture_after_commit("failure_test", "synthetic@example.test")
    delivery.refresh_from_db()
    assert delivery.state == "FAILED"


def test_EMG_synthetic_recovery_requires_new_factor_and_preserves_limits(
    django_capture_on_commit_callbacks: Any, monkeypatch: Any
) -> None:
    context = administrator(django_capture_on_commit_callbacks)
    output = io.StringIO()
    reason = "Recuperación técnica exclusivamente sintética"
    with pytest.raises(ValidationError):
        recover_administrator(
            context.institution_id, context.actor_id, reason=reason, confirmed=False
        )
    with django_capture_on_commit_callbacks(execute=True):
        call_command(
            "recover_administrator",
            "--institution",
            str(context.institution_id),
            "--user",
            str(context.actor_id),
            "--reason",
            reason,
            "--confirm",
            stdout=output,
        )
    record = EmergencyRecovery.objects.get()
    assert AuditEvent.objects.filter(
        event_type="identity.admin.emergency_recovery",
        correlation_id=record.correlation_id,
        actor_id__isnull=True,
    ).exists()
    password = generated_password()
    consume_account_link(last_link("password_reset"), kind="password_reset", password=password)
    credential = RecoveryCode.objects.get(revoked_at__isnull=True)
    assert credential.expires_at
    delivery = MailDelivery.objects.filter(kind="emergency_mfa_recovery").latest("created_at")
    recovery = read_captured_mail(delivery.id)["link"].split("#recovery=", 1)[1]
    user = password_login(record.user.email, password)
    verify_factor(user.id, recovery, recovery=True)
    with pytest.raises(ValidationError):
        verify_factor(user.id, recovery, recovery=True)
    _, codes = enroll(user)
    assert len(codes) == 10
    with pytest.raises(DatabaseError), transaction.atomic():
        EmergencyRecovery.objects.filter(id=record.id).update(reason="No se cambia el historial")
    leaked = recovery in output.getvalue() or password in output.getvalue()
    assert leaked is False
    monkeypatch.setenv("DATABASE_MIGRATION_USER", "not_the_current_role")
    with pytest.raises(PermissionDenied):
        recover_administrator(
            context.institution_id, context.actor_id, reason=reason, confirmed=True
        )


def test_EMG_recovery_cannot_restore_expired_privileges(
    django_capture_on_commit_callbacks: Any, monkeypatch: Any
) -> None:
    invitation = captured_invitation(django_capture_on_commit_callbacks)
    user = activate(last_link("invitation"))
    enroll(user)
    ordinary = context_for(user, invitation.membership, mfa=True)
    with pytest.raises(ValidationError):
        recover_administrator(
            ordinary.institution_id,
            user.id,
            reason="Sin habilitación administrativa",
            confirmed=True,
        )
    admin = administrator(django_capture_on_commit_callbacks)
    with django_capture_on_commit_callbacks(execute=True):
        record = recover_administrator(
            admin.institution_id,
            admin.actor_id,
            reason="Caducidad sintética de recuperación",
            confirmed=True,
        )
    delivery = MailDelivery.objects.filter(kind="emergency_mfa_recovery").latest("created_at")
    recovery = read_captured_mail(delivery.id)["link"].split("#recovery=", 1)[1]
    future = timezone.now() + timedelta(minutes=31)
    monkeypatch.setattr(timezone, "now", lambda: future)
    with pytest.raises(ValidationError):
        verify_factor(record.user_id, recovery, recovery=True)
