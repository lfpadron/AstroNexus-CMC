"""Real PostgreSQL races: separate connections and at most two active workers."""

import json
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from functools import partial
from pathlib import Path
from typing import Any
from uuid import uuid4

import pyotp
import pytest
from apps.core.models import User
from apps.identity import accounts, real_estate
from apps.identity.administrators import appoint, schedule_duty
from apps.identity.authorization import AccessContext, authorized
from apps.identity.directory import save_contact
from apps.identity.mfa import verify_factor
from apps.identity.models import (
    ContactMethod,
    InstitutionMembership,
    MfaCredential,
)
from apps.identity.provisioning import bootstrap_administrator
from apps.real_estate.models import Building
from cryptography.fernet import Fernet
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError, connection, connections
from django.utils import timezone

from scripts.evidence import evidence_path
from tests.identity_helpers import activate, context_for, enroll, last_link
from tests.test_identity_foundation import generated_password, institution
from tests.test_identity_real_estate import building_for

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def private_capture(settings: Any, tmp_path: Path) -> None:
    settings.IDENTITY_ENCRYPTION_KEYS = Fernet.generate_key().decode("ascii")
    settings.IDENTITY_PRIVATE_ROOT = tmp_path / "private"


def isolated(action: Any) -> Any:
    try:
        with connection.cursor() as cursor:
            cursor.execute("SET lock_timeout='8s'")
            cursor.execute("SET statement_timeout='20s'")
        return action()
    finally:
        connections.close_all()


def seed_admin() -> tuple[AccessContext, User, str]:
    owner = institution()
    invitation = bootstrap_administrator(owner.id, f"{uuid4().hex}@example.test", confirmed=True)
    user = activate(last_link("invitation"))
    secret, _ = enroll(user)
    return context_for(user, invitation.membership, mfa=True), user, secret


def invite(
    context: AccessContext, *, role: str = "OWNER"
) -> tuple[User, InstitutionMembership, str]:
    invitation = accounts.invite_user(context, f"{uuid4().hex}@example.test", [role])
    raw = last_link("invitation")
    return invitation.membership.user, invitation.membership, raw


def race(pool: ThreadPoolExecutor, first: Any, second: Any, case: str) -> list[str]:
    barrier = threading.Barrier(2)
    pids: list[int] = []

    def execute(action: Any) -> str:
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_backend_pid()")
            pids.append(cursor.fetchone()[0])
        barrier.wait(timeout=10)
        try:
            action()
            return "committed"
        except DatabaseError, ValidationError, PermissionDenied:
            return "rejected"

    futures = [
        pool.submit(isolated, lambda: execute(first)),
        pool.submit(isolated, lambda: execute(second)),
    ]
    results = [future.result(timeout=40) for future in futures]
    assert len(set(pids)) == 2
    evidence_path(f"concurrency/{case}.json").write_text(
        json.dumps({"case": case, "sessions": pids, "outcomes": results, "workers": 2}),
        encoding="utf-8",
    )
    return results


@pytest.mark.parametrize("kind", ["invitation", "password_reset", "totp", "recovery_code"])
def test_RACE_single_consumption(kind: str) -> None:
    with ThreadPoolExecutor(max_workers=2) as pool:
        context, _, _ = pool.submit(isolated, seed_admin).result(timeout=30)
        user, _, raw = pool.submit(isolated, lambda: invite(context)).result(timeout=30)
        password = generated_password()
        if kind == "invitation":
            action = partial(activate, raw, password)
        else:
            user = pool.submit(isolated, lambda: activate(raw, password)).result(timeout=30)
            if kind == "password_reset":
                pool.submit(isolated, lambda: accounts.request_password_reset(user.email)).result(
                    timeout=30
                )
                raw = pool.submit(isolated, lambda: last_link("password_reset")).result(timeout=30)
                action = partial(
                    accounts.consume_account_link, raw, kind="password_reset", password=password
                )
            else:
                secret, codes = pool.submit(isolated, lambda: enroll(user)).result(timeout=30)
                if kind == "totp":
                    counter = pool.submit(
                        isolated, lambda: MfaCredential.objects.get(user=user).last_counter
                    ).result(timeout=30)
                    value = pyotp.TOTP(secret).at((counter + 1) * 30)
                    action = partial(verify_factor, user.id, value)
                else:
                    action = partial(verify_factor, user.id, codes[0], recovery=True)
        assert sorted(race(pool, action, action, kind)) == ["committed", "rejected"]


def test_RACE_four_contacts_serialized() -> None:
    with ThreadPoolExecutor(max_workers=2) as pool:
        context, _, _ = pool.submit(isolated, seed_admin).result(timeout=30)
        user, membership, raw = pool.submit(isolated, lambda: invite(context)).result(timeout=30)
        user = pool.submit(isolated, lambda: activate(raw)).result(timeout=30)
        ordinary = pool.submit(isolated, lambda: context_for(user, membership)).result(timeout=30)
        for index in range(3):
            pool.submit(
                isolated,
                lambda index=index: save_contact(ordinary, kind="phone", value=f"555000000{index}"),
            ).result(timeout=30)
        assert sorted(
            race(
                pool,
                lambda: save_contact(ordinary, kind="phone", value="5550000004"),
                lambda: save_contact(ordinary, kind="phone", value="5550000005"),
                "four_contacts",
            )
        ) == ["committed", "rejected"]
        assert ContactMethod.objects.filter(user_id=user.id, is_active=True).count() == 4


@pytest.mark.parametrize("kind", ["appointments", "duties"])
def test_RACE_administrative_future_capacity(kind: str) -> None:
    with ThreadPoolExecutor(max_workers=2) as pool:
        context, _, _ = pool.submit(isolated, seed_admin).result(timeout=30)
        start = timezone.now() + timedelta(days=1)
        candidates = []
        for _ in range(4 if kind == "appointments" else 3):
            user, membership, raw = pool.submit(
                isolated, lambda: invite(context, role="SYSTEM_ADMIN")
            ).result(timeout=30)
            user = pool.submit(isolated, partial(activate, raw)).result(timeout=30)
            pool.submit(isolated, partial(enroll, user)).result(timeout=30)
            candidates.append(membership)
        if kind == "appointments":
            for membership in candidates[:2]:
                pool.submit(
                    isolated,
                    lambda membership=membership: appoint(
                        context,
                        membership.id,
                        starts_at=start,
                        reason="Nombramiento sintético concurrente",
                    ),
                ).result(timeout=30)
            first = partial(
                appoint,
                context,
                candidates[2].id,
                starts_at=start,
                reason="Nombramiento sintético concurrente",
            )
            second = partial(
                appoint,
                context,
                candidates[3].id,
                starts_at=start,
                reason="Nombramiento sintético concurrente",
            )
        else:
            appointments = []
            for membership in candidates:
                appointment = pool.submit(
                    isolated,
                    lambda membership=membership: appoint(
                        context,
                        membership.id,
                        starts_at=start,
                        reason="Nombramiento sintético concurrente",
                    ),
                ).result(timeout=30)
                appointments.append(appointment)
            pool.submit(
                isolated,
                lambda: schedule_duty(
                    context,
                    appointments[0].id,
                    starts_at=start,
                    reason="Periodo sintético concurrente",
                ),
            ).result(timeout=30)
            first = partial(
                schedule_duty,
                context,
                appointments[1].id,
                starts_at=start,
                reason="Periodo sintético concurrente",
            )
            second = partial(
                schedule_duty,
                context,
                appointments[2].id,
                starts_at=start,
                reason="Periodo sintético concurrente",
            )
        assert sorted(race(pool, first, second, kind)) == ["committed", "rejected"]


def test_RACE_revocation_precedes_business_write() -> None:
    with ThreadPoolExecutor(max_workers=2) as pool:
        context, _, _ = pool.submit(isolated, seed_admin).result(timeout=30)
        target, membership, raw = pool.submit(
            isolated, lambda: invite(context, role="SYSTEM_ADMIN")
        ).result(timeout=30)
        target = pool.submit(isolated, lambda: activate(raw)).result(timeout=30)
        pool.submit(isolated, lambda: enroll(target)).result(timeout=30)
        appointment = pool.submit(
            isolated,
            lambda: appoint(context, membership.id, reason="Administrador sintético concurrente"),
        ).result(timeout=30)
        pool.submit(
            isolated,
            lambda: schedule_duty(
                context, appointment.id, reason="Administrador sintético concurrente"
            ),
        ).result(timeout=30)
        target_context = pool.submit(
            isolated, lambda: context_for(target, membership, mfa=True)
        ).result(timeout=30)
        building = pool.submit(isolated, lambda: building_for(context)).result(timeout=30)
        ready, waiting = threading.Event(), threading.Event()

        def revoke() -> None:
            with authorized(context, "identity.suspend_user", target_users=[target.id]):
                ready.set()
                assert waiting.wait(timeout=10)
                accounts.change_account_state(context, target.id, "SUSPENDED")

        def write() -> str:
            assert ready.wait(timeout=10)
            waiting.set()
            try:
                real_estate.modify(
                    target_context,
                    "building",
                    building.id,
                    "update",
                    name="Cambio sintético denegado",
                )
                return "committed"
            except PermissionDenied:
                return "rejected"

        revoked = pool.submit(isolated, revoke)
        writer = pool.submit(isolated, write)
        revoked.result(timeout=30)
        outcome = writer.result(timeout=30)
        assert outcome == "rejected"
        assert Building.objects.get(id=building.id).name == building.name
        evidence_path("concurrency/revocation_write.json").write_text(
            json.dumps(
                {"case": "revocation_before_business_write", "outcome": outcome, "workers": 2}
            ),
            encoding="utf-8",
        )
