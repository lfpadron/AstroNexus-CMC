"""F1.3 transactional domain and authorization checks against real PostgreSQL."""

from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from apps.audit.models import AuditEvent
from apps.core.models import User
from apps.identity.authorization import require_permission
from apps.identity.models import InstitutionMembership, PersonProfile
from apps.identity.provisioning import assign_initial_roles
from apps.real_estate.models import Floor, Office
from apps.real_estate.services import LocalContext, create_entity
from apps.real_estate_relationships import services
from apps.real_estate_relationships.authorization import protected_office, resolve_offices
from apps.real_estate_relationships.models import PersonRecord
from cryptography.fernet import Fernet
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError, connection, transaction
from django.utils import timezone

from tests.identity_helpers import context_for
from tests.test_identity_directory import administrator, invite
from tests.test_identity_real_estate import building_for

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def private_capture(settings: Any, tmp_path: Path) -> None:
    settings.IDENTITY_ENCRYPTION_KEYS = Fernet.generate_key().decode("ascii")
    settings.IDENTITY_PRIVATE_ROOT = tmp_path / "private"


def office_for(context: Any, identifier: str = "SYN-01", floor: Floor | None = None) -> Office:
    floor = floor or Floor.objects.get(building=building_for(context))
    entity = create_entity(
        "office",
        parent=floor,
        context=LocalContext(),
        identifier=identifier,
        description="Consultorio sintético",
    )
    return Office.objects.get(id=entity.id)


def person(context: Any, reference: str = "P-001", **values: Any) -> PersonRecord:
    return services.save_person(
        context, reference=reference, first_name="Persona", last_name="Sintética", **values
    )


def test_REGISTRY_001_people_without_accounts_and_no_fuzzy_merge(
    django_capture_on_commit_callbacks: Any,
) -> None:
    admin = administrator(django_capture_on_commit_callbacks)
    before = User.objects.count()
    first = person(admin, email="possible@example.test")
    second = person(admin, "P-002", email="possible@example.test")
    assert first.id != second.id and first.profile_id != second.profile_id
    assert first.profile.user_id is None and User.objects.count() == before
    assert not first.professional_profile.membership_id
    assert AuditEvent.objects.filter(
        event_type="registry.person.created", entity_id=first.id, actor_id=admin.actor_id
    ).exists()
    with pytest.raises(ValidationError):
        person(admin, "p-001")
    with pytest.raises(ValidationError):
        person(admin, "P-003", is_doctor=True)
    assert not PersonRecord.objects.filter(reference="P-003").exists()


def test_LINK_001_explicit_account_link_preserves_uuid_and_credentials(
    django_capture_on_commit_callbacks: Any,
) -> None:
    admin = administrator(django_capture_on_commit_callbacks)
    item = person(admin)
    user = User.objects.create_user(f"{uuid4().hex}@example.test", email_verified_at=timezone.now())
    membership = InstitutionMembership.objects.create(
        user=user, institution_id=admin.institution_id
    )
    password, profile_id = user.password, item.profile_id
    with pytest.raises(ValidationError):
        services.link_account(admin, item.id, user.id, confirmed=False)
    services.link_account(admin, item.id, user.id, confirmed=True)
    item.refresh_from_db()
    user.refresh_from_db()
    assert (
        item.profile_id == profile_id
        and user.profile.id == profile_id
        and user.password == password
    )
    assert item.professional_profile.membership_id == membership.id
    with pytest.raises(ValidationError):
        services.link_account(admin, item.id, user.id, confirmed=True)
    with pytest.raises(DatabaseError), transaction.atomic():
        PersonProfile.objects.filter(id=profile_id).update(user_id=None)


def test_OWN_001_percentage_temporal_boundaries_and_unknown_share(
    django_capture_on_commit_callbacks: Any,
) -> None:
    admin = administrator(django_capture_on_commit_callbacks)
    office = office_for(admin)
    first, second = person(admin), person(admin, "P-002")
    start = timezone.now() - timedelta(days=1)
    boundary = timezone.now() + timedelta(days=1)
    services.create_ownership(
        admin,
        reference="OWN-001",
        office_id=office.id,
        person_id=first.id,
        starts_at=start,
        ends_at=boundary,
        percentage=Decimal("60"),
        reason="Prueba sintética",
    )
    with pytest.raises(DatabaseError):
        services.create_ownership(
            admin,
            reference="OWN-002",
            office_id=office.id,
            person_id=second.id,
            starts_at=start,
            percentage=Decimal("41"),
            reason="Prueba sintética",
        )
    services.create_ownership(
        admin,
        reference="OWN-003",
        office_id=office.id,
        person_id=second.id,
        starts_at=start,
        ends_at=boundary,
        reason="Porcentaje desconocido",
    )
    services.create_ownership(
        admin,
        reference="OWN-004",
        office_id=office.id,
        person_id=first.id,
        starts_at=boundary,
        percentage=Decimal("100"),
        reason="Periodo contiguo",
    )
    with pytest.raises(DatabaseError):
        services.create_ownership(
            admin,
            reference="OWN-005",
            office_id=office.id,
            person_id=first.id,
            starts_at=start,
            reason="Duplicado",
        )


def test_RESAUTH_001_multiple_sources_expiration_and_representation_powers(
    django_capture_on_commit_callbacks: Any,
) -> None:
    admin = administrator(django_capture_on_commit_callbacks)
    user, membership = invite(admin, django_capture_on_commit_callbacks)
    context = context_for(user, membership)
    item = person(
        admin, primary_phone=user.profile.primary_phone, existing_profile_id=user.profile.id
    )
    office = office_for(admin)
    now = timezone.now()
    start = now - timedelta(days=1)
    own = services.create_ownership(
        admin,
        reference="OWN-P",
        office_id=office.id,
        person_id=item.id,
        starts_at=start,
        reason="Prueba",
    )
    company = services.save_legal_entity(admin, reference="LE-001", legal_name="Entidad sintética")
    services.create_ownership(
        admin,
        reference="OWN-LE",
        office_id=office.id,
        legal_entity_id=company.id,
        starts_at=start,
        reason="Prueba",
    )
    rep = services.create_representation(
        admin,
        reference="REP-001",
        person_id=item.id,
        legal_entity_id=company.id,
        scope_kind="SELECTED",
        powers=["VIEW_REPRESENTED_OFFICES"],
        office_ids=[office.id],
        starts_at=start,
        reason="Prueba",
    )
    access = resolve_offices(context)
    assert len(access) == 1 and {r.kind for r in access[0].reasons} == {"OWNER", "REPRESENTATIVE"}
    services.revise_relationship(admin, "ownership", own.id, reason="Finalización", ends_at=now)
    assert len(resolve_offices(context)) == 1
    assert resolve_offices(context, power="VIEW_OWNERSHIP_RELATIONSHIPS") == []
    services.revise_relationship(admin, "representation", rep.id, reason="Revocación", ends_at=now)
    assert resolve_offices(context) == []
    with pytest.raises(PermissionDenied), protected_office(context, office.id):
        pytest.fail("A revoked representation must not enter the protected operation")


def test_OCC_001_owner_occupancy_requires_covering_ownership(
    django_capture_on_commit_callbacks: Any,
) -> None:
    admin = administrator(django_capture_on_commit_callbacks)
    item, office = person(admin), office_for(admin)
    start = timezone.now() - timedelta(days=1)
    values = dict(
        reference="OCC-001",
        office_id=office.id,
        person_id=item.id,
        occupancy_type="OWNER_OCCUPANT",
        starts_at=start,
        reason="Prueba",
    )
    with pytest.raises(DatabaseError):
        services.create_occupancy(admin, **values)
    services.create_ownership(
        admin,
        reference="OWN-001",
        office_id=office.id,
        person_id=item.id,
        starts_at=start,
        reason="Prueba",
    )
    services.create_occupancy(admin, **values)
    with pytest.raises(DatabaseError):
        services.create_occupancy(
            admin, **{**values, "reference": "OCC-002", "occupancy_type": "TENANT"}
        )


def test_COM_001_role_and_appointment_both_required_other_roles_preserved(
    django_capture_on_commit_callbacks: Any,
) -> None:
    admin = administrator(django_capture_on_commit_callbacks)
    user, membership = invite(admin, django_capture_on_commit_callbacks, "COMMITTEE_MEMBER")
    context = context_for(user, membership)
    with pytest.raises(PermissionDenied):
        require_permission(context, "real_estate.view")
    now = timezone.now()
    appointment = services.appoint_committee(
        admin,
        reference="COM-001",
        membership_id=membership.id,
        position="MEMBER",
        starts_at=now - timedelta(days=1),
        reason="Prueba",
    )
    require_permission(context, "real_estate.view")
    assign_initial_roles(membership, ["OWNER"])
    services.revise_relationship(
        admin, "committee", appointment.id, ends_at=now, reason="Fin de vigencia"
    )
    with pytest.raises(PermissionDenied):
        require_permission(context, "real_estate.view")
    require_permission(context, "office_relationship.view_self")


def test_AUD_001_failed_audit_rolls_back_person_and_profile(
    django_capture_on_commit_callbacks: Any, monkeypatch: Any
) -> None:
    admin = administrator(django_capture_on_commit_callbacks)
    counts = PersonRecord.objects.count(), PersonProfile.objects.count()

    def reject(*args: Any, **kwargs: Any) -> None:
        raise ValidationError("Fallo sintético de auditoría")

    monkeypatch.setattr(services, "registry_event", reject)
    with pytest.raises(ValidationError):
        person(admin)
    assert counts == (PersonRecord.objects.count(), PersonProfile.objects.count())
    with connection.cursor() as cursor:
        cursor.execute("SELECT count(*) FROM pg_trigger WHERE tgname='registry_guard'")
        assert cursor.fetchone()[0] == 10
