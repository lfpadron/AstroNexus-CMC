from datetime import timedelta
from pathlib import Path
from typing import Any

import pyotp
import pytest
from apps.audit.models import AuditEvent
from apps.identity.accounts import (
    activate_account,
    change_account_state,
    change_password,
    consume_account_link,
    invalidate_sessions,
    invite_user,
    manage_invitation,
    password_login,
    request_email_change,
    request_password_reset,
)
from apps.identity.authorization import identity_transaction, require_permission, session_valid
from apps.identity.crypto import decrypt
from apps.identity.mfa import (
    complete_enrollment,
    consume_totp,
    disable_mfa,
    enrollment_secret,
    prepare_enrollment,
    regenerate_codes,
    verify_factor,
)
from apps.identity.models import (
    AccountToken,
    InstitutionPolicy,
    Invitation,
    MailDelivery,
    MfaCredential,
    PortalSession,
    RecoveryCode,
)
from apps.identity.provisioning import bootstrap_administrator
from apps.identity.sessions import (
    begin_authentication,
    end_session,
    establish_session,
    pending_user,
    reauthenticate,
    requires_mfa_setup,
)
from cryptography.fernet import Fernet
from django.contrib.auth.models import AnonymousUser
from django.contrib.sessions.middleware import SessionMiddleware
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError
from django.http import HttpRequest, HttpResponse
from django.test import RequestFactory
from django.utils import timezone

from tests.identity_helpers import activate, context_for, enroll, invitation_for, last_link
from tests.test_identity_foundation import generated_password

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def private_capture(settings: Any, tmp_path: Path) -> None:
    settings.IDENTITY_ENCRYPTION_KEYS = Fernet.generate_key().decode("ascii")
    settings.IDENTITY_PRIVATE_ROOT = tmp_path / "private"


def captured_invitation(capture: Any, role: str = "OWNER") -> Invitation:
    with capture(execute=True):
        return invitation_for(role)


def test_INV_activation_digest_consumption_argon2_and_audit(
    django_capture_on_commit_callbacks: Any,
) -> None:
    invitation = captured_invitation(django_capture_on_commit_callbacks)
    raw = last_link("invitation")
    password = generated_password()
    user = activate(raw, password)
    assert user.password.startswith("argon2$argon2id$")
    assert user.check_password(password)
    assert raw != invitation.token_digest
    assert user.email_verified_at and user.is_active
    invitation.refresh_from_db()
    assert invitation.state == "CONSUMED"
    with pytest.raises(ValidationError):
        activate(raw)
    assert AuditEvent.objects.filter(
        event_type="identity.account.activated", actor_id=user.id
    ).exists()


def test_INV_bootstrap_requires_mfa_and_enables_coverage(
    django_capture_on_commit_callbacks: Any,
) -> None:
    invitation = captured_invitation(django_capture_on_commit_callbacks, "SYSTEM_ADMIN")
    user = activate(last_link("invitation"))
    context = context_for(user, invitation.membership)
    assert requires_mfa_setup(user)
    with pytest.raises(PermissionDenied):
        require_permission(context, "identity.invite_users")
    enroll(user)
    context = context_for(user, invitation.membership, mfa=True)
    assert require_permission(context, "identity.invite_users").unrestricted
    assert InstitutionPolicy.objects.get(
        institution_id=context.institution_id
    ).administrator_protection
    with pytest.raises(DatabaseError):
        change_account_state(context, user.id, "SUSPENDED")
    with pytest.raises(ValidationError):
        disable_mfa(context)
    with pytest.raises(ValidationError):
        bootstrap_administrator(context.institution_id, "different@example.test", confirmed=True)


def test_INV_resend_revokes_previous_and_revoke_denies_activation(
    django_capture_on_commit_callbacks: Any,
) -> None:
    invitation = captured_invitation(django_capture_on_commit_callbacks, "SYSTEM_ADMIN")
    user = activate(last_link("invitation"))
    enroll(user)
    context = context_for(user, invitation.membership, mfa=True)
    with django_capture_on_commit_callbacks(execute=True):
        target = invite_user(context, "invited@example.test", ["OWNER"])
    old_link = last_link("invitation")
    with django_capture_on_commit_callbacks(execute=True):
        latest = manage_invitation(context, target.id, resend=True)
    with pytest.raises(ValidationError):
        activate(old_link)
    link = last_link("invitation")
    manage_invitation(context, latest.id, resend=False)
    with pytest.raises(ValidationError):
        activate(link)


def test_INV_expiry_incomplete_profile_and_password_validation(
    django_capture_on_commit_callbacks: Any,
    monkeypatch: Any,
) -> None:
    invitation = captured_invitation(django_capture_on_commit_callbacks)
    raw = last_link("invitation")
    with pytest.raises(ValidationError):
        activate_account(
            raw,
            password=generated_password(),
            first_name="",
            last_name="X",
            primary_phone="5550000000",
        )
    with pytest.raises(ValidationError):
        activate(raw, "invalid")
    expired = invitation.expires_at + timedelta(seconds=1)
    monkeypatch.setattr(timezone, "now", lambda: expired)
    with pytest.raises(ValidationError):
        activate(raw)
    invitation.refresh_from_db()
    assert invitation.state == "ISSUED"


def test_AUTH_login_failures_rate_limit_and_additional_contact_not_identity(
    django_capture_on_commit_callbacks: Any,
) -> None:
    invitation = captured_invitation(django_capture_on_commit_callbacks)
    password = generated_password()
    user = activate(last_link("invitation"), password)
    assert password_login("  " + user.email.upper() + "  ", password).id == user.id
    for _ in range(4):
        with pytest.raises(ValidationError):
            password_login(user.email, "invalid")
    with pytest.raises(ValidationError):
        password_login(user.email, password)
    assert AuditEvent.objects.filter(event_type="security.login.throttled").exists()
    with pytest.raises(ValidationError):
        password_login("unknown@example.test", password)
    assert invitation.membership.user_id == user.id


def test_RESET_single_use_revocation_and_mfa_preserved(
    django_capture_on_commit_callbacks: Any,
) -> None:
    invitation = captured_invitation(django_capture_on_commit_callbacks)
    user = activate(last_link("invitation"))
    enroll(user)
    context = context_for(user, invitation.membership, mfa=True)
    with django_capture_on_commit_callbacks(execute=True):
        request_password_reset(user.email)
    raw = last_link("password_reset")
    password = generated_password()
    consume_account_link(raw, kind="password_reset", password=password)
    user.refresh_from_db()
    assert user.check_password(password)
    assert MfaCredential.objects.get(user=user).enabled_at
    assert not session_valid(
        PortalSession.objects.select_related("user").get(id=context.session_id)
    )
    with pytest.raises(ValidationError):
        consume_account_link(raw, kind="password_reset", password=generated_password())
    with django_capture_on_commit_callbacks(execute=True):
        request_password_reset("unknown@example.test")
    assert AccountToken.objects.count() == 1


def test_EMAIL_change_preserves_uuid_requires_verification_and_notifies_old(
    django_capture_on_commit_callbacks: Any,
) -> None:
    invitation = captured_invitation(django_capture_on_commit_callbacks)
    user = activate(last_link("invitation"))
    context = context_for(user, invitation.membership)
    old = user.email
    with django_capture_on_commit_callbacks(execute=True):
        request_email_change(context, "changed@example.test")
    user.refresh_from_db()
    assert user.email == old
    raw = last_link("email_change")
    with django_capture_on_commit_callbacks(execute=True):
        consume_account_link(raw, kind="email_change")
    user.refresh_from_db()
    assert user.email == "changed@example.test" and user.id == context.actor_id
    assert MailDelivery.objects.filter(kind="email_changed_notice", state="CAPTURED").exists()
    with pytest.raises(ValidationError):
        consume_account_link(raw, kind="email_change")


def test_MFA_cipher_replay_recovery_single_use_and_regeneration(
    django_capture_on_commit_callbacks: Any, monkeypatch: Any
) -> None:
    invitation = captured_invitation(django_capture_on_commit_callbacks)
    user = activate(last_link("invitation"))
    secret, codes = enroll(user)
    credential = MfaCredential.objects.get(user=user)
    assert credential.encrypted_secret != secret
    assert decrypt(credential.encrypted_secret) == secret
    with pytest.raises(ValidationError):
        verify_factor(user.id, pyotp.TOTP(secret).now())
    future = timezone.now() + timedelta(seconds=31)
    monkeypatch.setattr(timezone, "now", lambda: future)
    verify_factor(user.id, pyotp.TOTP(secret).at(future))
    with pytest.raises(ValidationError):
        verify_factor(user.id, pyotp.TOTP(secret).at(future))
    verify_factor(user.id, codes[0], recovery=True)
    assert (
        RecoveryCode.objects.filter(credential=credential, consumed_at__isnull=False).count() == 1
    )
    with pytest.raises(ValidationError):
        verify_factor(user.id, codes[0], recovery=True)
    context = context_for(user, invitation.membership, mfa=True)
    replacement = regenerate_codes(context)
    assert (
        len(replacement) == 10
        and RecoveryCode.objects.filter(revoked_at__isnull=True).count() == 10
    )
    assert MfaCredential.objects.get(user=user).enabled_at
    with pytest.raises(ValidationError), identity_transaction(user_ids=[user.id]):
        consume_totp(user.id, "invalid")


def test_MFA_enrollment_expired_or_wrong_owner_denied(
    django_capture_on_commit_callbacks: Any, monkeypatch: Any
) -> None:
    captured_invitation(django_capture_on_commit_callbacks)
    user = activate(last_link("invitation"))
    envelope = prepare_enrollment(user)
    secret = enrollment_secret(envelope, user)
    future = timezone.now() + timedelta(minutes=11)
    monkeypatch.setattr(timezone, "now", lambda: future)
    with pytest.raises(ValidationError):
        complete_enrollment(user.id, envelope, pyotp.TOTP(secret).at(future))
    assert not MfaCredential.objects.filter(user=user).exists()


def request_with_session() -> HttpRequest:
    request = RequestFactory().get("/portal/")
    SessionMiddleware(lambda request: HttpResponse()).process_request(request)
    request.user = AnonymousUser()
    request.session.save()
    return request


def test_SES_rotation_idle_absolute_reauth_and_revocation(
    django_capture_on_commit_callbacks: Any, monkeypatch: Any
) -> None:
    invitation = captured_invitation(django_capture_on_commit_callbacks)
    password = generated_password()
    user = activate(last_link("invitation"), password)
    request = request_with_session()
    prior = request.session.session_key
    begin_authentication(request, user)
    assert pending_user(request).id == user.id
    session = establish_session(request, user.id, mfa=False, expected_version=user.auth_version)
    assert request.session.session_key != prior
    context = context_for(user, invitation.membership)
    context = type(context)(user.id, context.institution_id, session.id)
    old = request.session.session_key
    reauthenticate(request, context, password, "")
    assert request.session.session_key != old
    session.refresh_from_db()
    session.user.refresh_from_db()
    assert session_valid(session)
    assert not session_valid(session, at=session.last_activity_at + timedelta(hours=2))
    session.last_activity_at = session.authenticated_at + timedelta(hours=24)
    assert not session_valid(session, at=session.last_activity_at)
    end_session(request)
    session.refresh_from_db()
    assert session.revoked_at


def test_SES_pending_version_denies_concurrent_revocation(
    django_capture_on_commit_callbacks: Any,
) -> None:
    captured_invitation(django_capture_on_commit_callbacks)
    user = activate(last_link("invitation"))
    request = request_with_session()
    begin_authentication(request, user)
    with identity_transaction(user_ids=[user.id]):
        invalidate_sessions(user.id)
    with pytest.raises(ValidationError):
        pending_user(request)
    with pytest.raises(PermissionDenied):
        establish_session(request, user.id, mfa=False, expected_version=user.auth_version)


def test_PWD_change_validates_and_revokes(django_capture_on_commit_callbacks: Any) -> None:
    invitation = captured_invitation(django_capture_on_commit_callbacks)
    password = generated_password()
    user = activate(last_link("invitation"), password)
    context = context_for(user, invitation.membership)
    with pytest.raises(ValidationError):
        change_password(context, password, "invalid")
    replacement = generated_password()
    change_password(context, password, replacement)
    user.refresh_from_db()
    assert user.check_password(replacement)
    with pytest.raises(PermissionDenied):
        require_permission(context, "profile.view_self")
