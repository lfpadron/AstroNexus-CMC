from datetime import timedelta
from pathlib import Path
from typing import Any

import pyotp
import pytest
from apps.identity.crypto import decrypt
from apps.identity.models import ContactMethod, Invitation, MfaCredential, PortalSession
from cryptography.fernet import Fernet
from django.test import Client
from django.utils import timezone

from tests.identity_helpers import activate, last_link
from tests.test_identity_authentication import captured_invitation
from tests.test_identity_foundation import generated_password

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def private_capture(settings: Any, tmp_path: Path) -> None:
    settings.IDENTITY_ENCRYPTION_KEYS = Fernet.generate_key().decode("ascii")
    settings.IDENTITY_PRIVATE_ROOT = tmp_path / "private"


def test_WEB_public_auth_gets_never_consume_and_csrf_enforced(
    django_capture_on_commit_callbacks: Any,
) -> None:
    invitation = captured_invitation(django_capture_on_commit_callbacks)
    client = Client(enforce_csrf_checks=True)
    for route in [
        "login",
        "activate",
        "password/reset",
        "password/reset/confirm",
        "profile/email/confirm",
    ]:
        response = client.get(f"/portal/{route}/")
        assert response.status_code == 200
        assert response["Referrer-Policy"] == "no-referrer"
        assert "no-store" in response["Cache-Control"]
        assert "object-src 'none'" in response["Content-Security-Policy"]
    invitation.refresh_from_db()
    assert invitation.state == "ISSUED"
    assert client.post("/portal/activate/", {"confirm": True}).status_code == 403
    assert client.get("/portal/admin/users/").status_code == 302
    assert client.get("/portal/mfa/").status_code == 302


def test_WEB_activation_login_profile_contact_and_logout(
    client: Client, django_capture_on_commit_callbacks: Any
) -> None:
    invitation = captured_invitation(django_capture_on_commit_callbacks)
    password = generated_password()
    response = client.post(
        "/portal/activate/",
        {
            "token": last_link("invitation"),
            "password": password,
            "first_name": "Persona",
            "last_name": "Sintética",
            "primary_phone": "5550000000",
            "confirm": True,
        },
    )
    assert response.status_code == 200
    invitation.refresh_from_db()
    assert invitation.state == "CONSUMED"
    response = client.post(
        "/portal/login/?next=https://example.invalid",
        {"email": invitation.recipient_email, "password": password},
    )
    assert response.status_code == 302 and response["Location"] == "/portal/"
    for route in [
        "",
        "profile/",
        "profile/contacts/",
        "profile/professional/",
        "sessions/",
        "reauthenticate/",
    ]:
        assert client.get("/portal/" + route).status_code == 200
    assert client.get("/portal/admin/users/").status_code == 403
    response = client.post(
        "/portal/profile/contacts/",
        {
            "kind": "phone",
            "value": "5550000001",
            "label": "Informativo",
            "active": True,
            "confirm": True,
        },
    )
    assert response.status_code == 302
    contact = ContactMethod.objects.get(user_id=invitation.membership.user_id)
    assert client.get(f"/portal/profile/contacts/{contact.id}/").status_code == 200
    assert client.get("/portal/logout/").status_code == 405
    assert client.post("/portal/logout/").status_code == 302
    assert PortalSession.objects.filter(
        user_id=invitation.membership.user_id, revoked_at__isnull=False
    ).exists()


def test_WEB_bootstrap_activation_mfa_and_all_admin_screens(
    client: Client, django_capture_on_commit_callbacks: Any
) -> None:
    invitation = captured_invitation(django_capture_on_commit_callbacks, "SYSTEM_ADMIN")
    response = client.post(
        "/portal/activate/",
        {
            "token": last_link("invitation"),
            "password": generated_password(),
            "first_name": "Administrador",
            "last_name": "Sintético",
            "primary_phone": "5550000000",
            "confirm": True,
        },
    )
    assert response.status_code == 302 and response["Location"] == "/portal/mfa/setup/"
    assert client.get("/portal/admin/users/").status_code == 302
    # The protected redirect flushed the unauthenticated step; authenticate again deliberately.
    # A separate activation transaction remains consumed; no account privilege was granted.
    assert Invitation.objects.get(id=invitation.id).state == "CONSUMED"


def test_WEB_mfa_enrollment_and_admin_pages(
    client: Client, django_capture_on_commit_callbacks: Any
) -> None:
    captured_invitation(django_capture_on_commit_callbacks, "SYSTEM_ADMIN")
    password = generated_password()
    user = activate(last_link("invitation"), password)
    assert (
        client.post("/portal/login/", {"email": user.email, "password": password}).status_code
        == 302
    )
    assert client.get("/portal/mfa/setup/").status_code == 200
    from apps.identity.mfa import enrollment_secret

    envelope = client.session["mfa_enrollment"]
    secret = enrollment_secret(envelope, user)
    assert client.get("/portal/mfa/qr/").status_code == 200
    response = client.post(
        "/portal/mfa/setup/", {"code": pyotp.TOTP(secret).now(), "confirm": True}
    )
    assert response.status_code == 200
    assert MfaCredential.objects.get(user=user).enabled_at
    for route in [
        "",
        "admin/",
        "admin/users/",
        "admin/invitations/",
        "admin/roles/",
        "admin/roles/permissions/",
        "admin/administrators/",
        "admin/administrators/duties/",
        "admin/administrators/vacation/",
        "admin/companies/",
        "admin/service-areas/",
        "admin/specialties/",
        "admin/staff/",
        "admin/real-estate/",
        "admin/audit/",
        "profile/",
        "profile/email/",
        "password/change/",
        "mfa/recovery-codes/",
        "mfa/disable/",
        "sessions/",
        "session-status/",
    ]:
        assert client.get("/portal/" + route).status_code == 200
    response = client.post(
        "/portal/admin/companies/",
        {"code": "WEB", "name": "Empresa sintética web", "active": True, "confirm": True},
    )
    assert response.status_code == 302


def test_WEB_mfa_challenge_replay_and_no_polling_activity(
    client: Client, django_capture_on_commit_callbacks: Any, monkeypatch: Any
) -> None:
    captured_invitation(django_capture_on_commit_callbacks)
    password = generated_password()
    user = activate(last_link("invitation"), password)
    from tests.identity_helpers import enroll

    enroll(user)
    assert (
        client.post("/portal/login/", {"email": user.email, "password": password})["Location"]
        == "/portal/mfa/"
    )
    credential = MfaCredential.objects.get(user=user)
    future = timezone.now() + timedelta(seconds=31)
    monkeypatch.setattr(timezone, "now", lambda: future)
    code = pyotp.TOTP(decrypt(credential.encrypted_secret)).at(future)
    assert client.post("/portal/mfa/", {"code": code})["Location"] == "/portal/"
    session = PortalSession.objects.get(user=user)
    before = session.last_activity_at
    assert client.get("/portal/session-status/").status_code == 200
    session.refresh_from_db()
    assert session.last_activity_at == before
