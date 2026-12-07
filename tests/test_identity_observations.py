"""OBS-025: critical identity branches exercised with registry relationships present."""

from datetime import timedelta
from typing import Any
from uuid import uuid4

import pyotp
import pytest
from apps.core.models import User
from apps.identity import accounts
from apps.identity.authorization import AccessContext, require_permission, session_valid
from apps.identity.crypto import token_digest
from apps.identity.models import InstitutionMembership, PortalSession
from apps.identity.sessions import touch_session
from apps.real_estate_relationships import services
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from tests.identity_helpers import activate, context_for, enroll, last_link
from tests.test_identity_directory import administrator, invite
from tests.test_identity_foundation import generated_password
from tests.test_registry_foundation import private_capture  # noqa: F401

pytestmark = pytest.mark.django_db


def test_LINK_002_email_collision_change_and_lifecycle_preserve_registry_identity(
    django_capture_on_commit_callbacks: Any,
) -> None:
    capture = django_capture_on_commit_callbacks
    admin = administrator(capture)
    user, member = invite(admin, capture)
    record = services.save_person(
        admin,
        reference="LINK-LIFECYCLE",
        existing_profile_id=user.profile.id,
        first_name=user.profile.first_name,
        last_name=user.profile.last_name,
        primary_phone=user.profile.primary_phone,
        email="registry@example.test",
    )
    original = record.id, record.profile_id, user.id
    own = context_for(user, member)
    with capture(execute=True):
        accounts.request_email_change(own, "collision@example.test")
    token = last_link("email_change")
    User.objects.create_user("collision@example.test")
    with pytest.raises(ValidationError):
        accounts.consume_account_link(token, kind="email_change")
    user.refresh_from_db()
    assert user.email != "collision@example.test"
    with capture(execute=True):
        accounts.request_email_change(own, "changed@example.test")
    with capture(execute=True):
        accounts.consume_account_link(last_link("email_change"), kind="email_change")
    with pytest.raises(PermissionDenied):
        require_permission(own, "profile.view_self")
    accounts.change_account_state(admin, user.id, "SUSPENDED")
    accounts.change_account_state(admin, user.id, "ACTIVE")
    user.refresh_from_db()
    record.refresh_from_db()
    assert (record.id, record.profile_id, user.id) == original
    assert record.profile.user_id == user.id and record.email == "registry@example.test"
    assert user.email == "changed@example.test"
    require_permission(context_for(user, member), "office_relationship.view_self")


def test_SEC_004_active_account_invitation_requires_existing_password_and_mfa(
    django_capture_on_commit_callbacks: Any,
) -> None:
    capture = django_capture_on_commit_callbacks
    first, second = administrator(capture), administrator(capture)
    password = generated_password()
    with capture(execute=True):
        accounts.invite_user(first, "existing@example.test", ["OWNER"])
    user = activate(last_link("invitation"), password)
    secret, _ = enroll(user)
    password_hash, profile_id = user.password, user.profile.id
    with capture(execute=True):
        accounts.invite_user(second, user.email, ["DOCTOR"])
    token = last_link("invitation")
    values = {
        "first_name": "Do not replace",
        "last_name": "Existing",
        "primary_phone": "5550001111",
    }
    with pytest.raises(ValidationError):
        accounts.activate_account(token, password="invalid", **values)
    with pytest.raises(ValidationError):
        accounts.activate_account(token, password=password, factor="invalid", **values)
    code = pyotp.TOTP(secret).at(timezone.now() + timedelta(seconds=30))
    accounts.activate_account(token, password=password, factor=code, **values)
    user.refresh_from_db()
    assert user.password == password_hash and user.profile.id == profile_id
    assert user.profile.first_name != values["first_name"]
    assert InstitutionMembership.objects.filter(user=user).count() == 2


def test_SEC_005_targeted_revocation_and_absolute_session_expiry(
    django_capture_on_commit_callbacks: Any,
) -> None:
    admin = administrator(django_capture_on_commit_callbacks)
    user, member = invite(admin, django_capture_on_commit_callbacks)
    first, second = context_for(user, member), context_for(user, member)
    accounts.revoke_sessions(admin, user.id, first.session_id)
    accounts.revoke_sessions(admin, user.id, first.session_id)
    with pytest.raises(PermissionDenied):
        touch_session(first)
    require_permission(second, "office_relationship.view_self")
    expired = PortalSession.objects.create(
        user=user,
        institution_id=member.institution_id,
        key_digest=token_digest(str(uuid4())),
        auth_version=user.auth_version,
        authenticated_at=timezone.now() - timedelta(hours=25),
        absolute_expires_at=timezone.now() + timedelta(hours=1),
    )
    assert not session_valid(expired)
    with pytest.raises(PermissionDenied):
        require_permission(
            AccessContext(user.id, member.institution_id, expired.id),
            "office_relationship.view_self",
        )
