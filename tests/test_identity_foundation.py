import secrets
import string
from datetime import timedelta
from types import SimpleNamespace
from typing import Any

import pytest
from apps.core.models import User
from apps.identity.models import (
    AdministratorAppointment,
    AdministratorDutyPeriod,
    ContactMethod,
    InstitutionMembership,
    PersonProfile,
    Role,
    RoleAssignment,
)
from apps.identity.passwords import InstitutionPasswordValidator
from apps.real_estate.services import LocalContext, create_entity
from django.core.exceptions import ValidationError
from django.db import DatabaseError, connection, transaction
from django.utils import timezone


def generated_password(length: int = 16) -> str:
    validator = InstitutionPasswordValidator()
    while True:
        value = "Q8m" + "".join(
            secrets.choice(string.ascii_letters + string.digits) for _ in range(length - 3)
        )
        try:
            validator.validate(value)
        except ValidationError:
            continue
        return value


@pytest.mark.parametrize("length", [12, 20])
@pytest.mark.parametrize("specials", [0, 1, 2])
def test_PWD_valid_boundaries_and_optional_specials(length: int, specials: int) -> None:
    password = generated_password(length)
    if specials:
        password = password[:-specials] + "!@"[:specials]
    InstitutionPasswordValidator().validate(password)


@pytest.mark.parametrize(
    "case",
    [
        "short",
        "long",
        "no_upper",
        "no_lower",
        "no_digit",
        "three_specials",
        "control",
        "space",
        "non_ascii",
        "ascending_letters",
        "descending_letters",
        "ascending_digits",
        "descending_digits",
        "keyboard",
        "reverse_keyboard",
        "mixed_keyboard",
    ],
)
def test_PWD_invalid_policy(case: str) -> None:
    value = generated_password()
    variants = {
        "short": value[:11],
        "long": value + "Z6tP9",
        "no_upper": value.lower(),
        "no_lower": value.upper(),
        "no_digit": "ZmrTjvPkWhRn",
        "three_specials": value[:-3] + "!@#",
        "control": value[:-1] + "\n",
        "space": value[:-1] + " ",
        "non_ascii": value[:-1] + "ñ",
        "ascending_letters": "abcd",
        "descending_letters": "DCBA",
        "ascending_digits": "1234",
        "descending_digits": "9876",
        "keyboard": "qwer",
        "reverse_keyboard": "rewq",
        "mixed_keyboard": "AsDf",
    }
    candidate = variants[case]
    if len(candidate) == 4:
        candidate += value[4:]
    with pytest.raises(ValidationError) as error:
        InstitutionPasswordValidator().validate(candidate)
    assert candidate not in str(error.value)


@pytest.mark.parametrize(
    "field,component",
    [
        ("first_name", "Álvaro"),
        ("last_name", "Gómez"),
        ("email", "alvaro.gomez@example.test"),
    ],
)
def test_PWD_identity_components(field: str, component: str) -> None:
    person = SimpleNamespace(
        email="persona@example.test", first_name="Nombre", last_name="Apellido"
    )
    setattr(person, field, component)
    password = "V9t" + ("Alvaro" if field != "last_name" else "Gomez") + "R8mK"
    with pytest.raises(ValidationError):
        InstitutionPasswordValidator().validate(password, person)


def test_PWD_no_circular_digits_and_connectors() -> None:
    InstitutionPasswordValidator().validate(
        "Vt7890RmK6zL", SimpleNamespace(email="x@example.test", first_name="De", last_name="La")
    )


def force_checks() -> None:
    with connection.cursor() as cursor:
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
        cursor.execute("SET CONSTRAINTS ALL DEFERRED")


def institution() -> Any:
    return create_entity(
        "institution",
        context=LocalContext(),
        code="I" + secrets.token_hex(5),
        name="Institución sintética",
    )


def member(owner: Any) -> InstitutionMembership:
    user = User.objects.create_user(email=secrets.token_hex(8) + "@example.test")
    return InstitutionMembership.objects.create(user=user, institution=owner)


@pytest.mark.django_db
def test_IDN_contact_capacity_and_account_history() -> None:
    membership = member(institution())
    profile = PersonProfile.objects.create(
        user=membership.user,
        first_name="Persona",
        last_name="Sintética",
        primary_phone="5550000000",
    )
    assert profile.pk != membership.user_id
    for index in range(4):
        ContactMethod.objects.create(user=membership.user, kind="phone", value=f"555000000{index}")
    with pytest.raises(DatabaseError), transaction.atomic():
        ContactMethod.objects.create(user=membership.user, kind="phone", value="5550000005")
    with pytest.raises(DatabaseError), transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("DELETE FROM core_user WHERE id=%s", [membership.user_id])


@pytest.mark.django_db
def test_ADM_four_appointments_three_duties_and_future_boundaries() -> None:
    owner = institution()
    start = timezone.now() + timedelta(days=1)
    people = [member(owner) for _ in range(5)]
    appointments = [
        AdministratorAppointment.objects.create(
            membership=m, starts_at=start, reason="Prueba sintética"
        )
        for m in people[:4]
    ]
    force_checks()
    with pytest.raises(DatabaseError), transaction.atomic():
        AdministratorAppointment.objects.create(
            membership=people[4], starts_at=start, reason="Conflicto sintético"
        )
        force_checks()
    end = start + timedelta(days=2)
    for appointment in appointments[:3]:
        AdministratorDutyPeriod.objects.create(
            appointment=appointment, starts_at=start, ends_at=end, reason="Periodo sintético"
        )
    force_checks()
    with pytest.raises(DatabaseError), transaction.atomic():
        AdministratorDutyPeriod.objects.create(
            appointment=appointments[3],
            starts_at=start + timedelta(hours=1),
            ends_at=end,
            reason="Conflicto futuro",
        )
        force_checks()
    AdministratorDutyPeriod.objects.create(
        appointment=appointments[3], starts_at=end, reason="Límite semiabierto"
    )
    force_checks()


@pytest.mark.django_db
def test_RBAC_reject_cross_institution_scope_sql() -> None:
    first, second = institution(), institution()
    membership = member(first)
    # F2 now seeds explicit ticket capabilities during migration; keep the cross-scope assertion.
    role, _ = Role.objects.get_or_create(code="OWNER", defaults={"label": "Propietario"})
    campus = create_entity(
        "campus", parent=second, context=LocalContext(), code="C", name="Campus sintético"
    )
    building = create_entity(
        "building", parent=campus, context=LocalContext(), code="B", name="Torre sintética"
    )
    with pytest.raises(DatabaseError), transaction.atomic():
        RoleAssignment.objects.create(
            membership=membership, role=role, scope_type="building", scope_id=building.id
        )
