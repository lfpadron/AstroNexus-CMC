from datetime import timedelta
from uuid import UUID, uuid4

import pyotp
from apps.core.models import User
from apps.identity.accounts import activate_account, issue_invitation
from apps.identity.authorization import AccessContext, identity_transaction
from apps.identity.crypto import token_digest
from apps.identity.mail import read_captured_mail
from apps.identity.mfa import complete_enrollment, enrollment_secret, prepare_enrollment
from apps.identity.models import InstitutionMembership, Invitation, MailDelivery, PortalSession
from apps.identity.provisioning import assign_initial_roles, bootstrap_administrator, seed_policy
from django.contrib.sessions.backends.db import SessionStore
from django.http import HttpRequest
from django.utils import timezone

from tests.test_identity_foundation import generated_password, institution


def last_link(kind: str) -> str:
    delivery = MailDelivery.objects.filter(kind=kind).latest("created_at")
    return read_captured_mail(delivery.id)["link"].split("#token=", 1)[1]


def context_for(
    user: User, membership: InstitutionMembership, *, mfa: bool = False
) -> AccessContext:
    user.refresh_from_db()
    now = timezone.now()
    session = PortalSession.objects.create(
        user=user,
        institution_id=membership.institution_id,
        key_digest=token_digest(str(uuid4())),
        absolute_expires_at=now + timedelta(hours=8),
        mfa_at=now if mfa else None,
        reauthenticated_at=now,
        auth_version=user.auth_version,
    )
    return AccessContext(user.id, membership.institution_id, session.id)


def invitation_for(role: str = "OWNER") -> Invitation:
    owner = institution()
    if role == "SYSTEM_ADMIN":
        return bootstrap_administrator(owner.id, f"{uuid4().hex}@example.test", confirmed=True)
    with identity_transaction(institution_ids=[owner.id]):
        seed_policy()
        user = User.objects.create_user(
            f"{uuid4().hex}@example.test", is_active=False, account_state="PENDING_ACTIVATION"
        )
        membership = InstitutionMembership.objects.create(user=user, institution=owner)
        return issue_invitation(membership, [role])


def activate(raw: str, password: str | None = None) -> User:
    return activate_account(
        raw,
        password=password or generated_password(),
        first_name="Persona",
        last_name="Sintética",
        primary_phone="5550000000",
    )


def enroll(user: User) -> tuple[str, list[str]]:
    user.refresh_from_db()
    envelope = prepare_enrollment(user)
    secret = enrollment_secret(envelope, user)
    result = complete_enrollment(user.id, envelope, pyotp.TOTP(secret).now())
    return secret, result.codes


def authorize_catalog_request(request: HttpRequest, institution_id: UUID) -> None:
    """Explicit read grant for legacy serializer tests; all original assertions remain."""
    seed_policy()
    user = User.objects.create_user(f"{uuid4().hex}@example.test", email_verified_at=timezone.now())
    membership = InstitutionMembership.objects.create(user=user, institution_id=institution_id)
    assign_initial_roles(membership, ["COMMITTEE_MEMBER"])
    # DEC-031: legacy catalog readers now need an explicit current appointment.
    from apps.real_estate_relationships.models import CommitteeAppointment

    CommitteeAppointment.objects.create(
        institution_id=institution_id,
        membership=membership,
        reference="SYN-" + uuid4().hex.upper(),
        position="MEMBER",
        recorded_by=user,
        reason="Lector sintético de regresión DEC-031",
    )
    context = context_for(user, membership)
    request.user = user
    request.session = SessionStore()
    request.session["portal_session"] = str(context.session_id)
    request.session.save()
    PortalSession.objects.filter(id=context.session_id).update(
        key_digest=token_digest(request.session.session_key or "")
    )
