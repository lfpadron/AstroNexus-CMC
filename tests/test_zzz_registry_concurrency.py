"""Thirteen F1.3 races with independent PostgreSQL connections and recorded ordering."""

import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from functools import partial
from typing import Any
from uuid import uuid4

import pytest
from apps.core.models import User
from apps.identity import real_estate
from apps.identity.authorization import authorized, require_permission
from apps.identity.models import InstitutionMembership, RolePermission
from apps.real_estate_relationships import imports, services, workbooks
from apps.real_estate_relationships.authorization import protected_office
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError, connection
from django.utils import timezone

from scripts.evidence import evidence_path
from tests.identity_helpers import activate, context_for
from tests.test_identity_real_estate import building_for
from tests.test_registry_excel import integral_rows, person_row
from tests.test_registry_foundation import office_for, person, private_capture  # noqa: F401
from tests.test_zz_identity_concurrency import invite, isolated, race, seed_admin

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    "kind",
    [
        "person_reference",
        "account_link",
        "ownership_duplicate",
        "ownership_percentage",
        "occupancy_duplicate",
        "representation_duplicate",
        "integral_import",
    ],
)
def test_CONC_registry_serializes_competing_writes(kind: str) -> None:
    with ThreadPoolExecutor(max_workers=2) as pool:

        def run(action: Any) -> Any:
            return pool.submit(isolated, action).result(timeout=45)

        context, _, _ = run(seed_admin)
        first: Any
        second: Any
        if kind == "person_reference":
            first = second = partial(person, context)
        elif kind == "account_link":
            item = run(lambda: person(context))
            candidates = []
            for _ in range(2):

                def account() -> Any:
                    user = User.objects.create_user(
                        f"{uuid4().hex}@example.test", email_verified_at=timezone.now()
                    )
                    InstitutionMembership.objects.create(
                        user=user, institution_id=context.institution_id
                    )
                    return user

                candidates.append(run(account))
            first = partial(
                services.link_account, context, item.id, candidates[0].id, confirmed=True
            )
            second = partial(
                services.link_account, context, item.id, candidates[1].id, confirmed=True
            )
        elif kind == "integral_import":
            building = run(lambda: building_for(context))
            data = workbooks.write_workbook(
                "integral",
                context.institution_id,
                building_id=building.id,
                rows=integral_rows(building.id),
            )
            reviews = [
                run(
                    lambda: imports.prepare_import(
                        context, "integral", data, building_id=building.id
                    )
                )
                for _ in range(2)
            ]
            first = partial(imports.apply_review, context, reviews[0].id, confirmed=True)
            second = partial(imports.apply_review, context, reviews[1].id, confirmed=True)
        else:
            item = run(lambda: person(context))
            office = run(lambda: office_for(context))
            values = {
                "starts_at": timezone.now() - timedelta(days=1),
                "reason": "Carrera sintética",
            }
            if kind.startswith("ownership"):
                other = (
                    run(lambda: person(context, "P-002")) if kind.endswith("percentage") else item
                )
                share = Decimal("60") if kind.endswith("percentage") else None
                first = partial(
                    services.create_ownership,
                    context,
                    reference="RACE-A",
                    office_id=office.id,
                    person_id=item.id,
                    percentage=share,
                    **values,
                )
                second = partial(
                    services.create_ownership,
                    context,
                    reference="RACE-B",
                    office_id=office.id,
                    person_id=other.id,
                    percentage=share,
                    **values,
                )
            elif kind == "occupancy_duplicate":
                first = partial(
                    services.create_occupancy,
                    context,
                    reference="RACE-A",
                    office_id=office.id,
                    person_id=item.id,
                    occupancy_type="TENANT",
                    **values,
                )
                second = partial(
                    services.create_occupancy,
                    context,
                    reference="RACE-B",
                    office_id=office.id,
                    person_id=item.id,
                    occupancy_type="AUTHORIZED_OCCUPANT",
                    **values,
                )
            else:
                entity = run(
                    lambda: services.save_legal_entity(
                        context, reference="LE-RACE", legal_name="Entidad sintética"
                    )
                )
                run(
                    lambda: services.create_ownership(
                        context,
                        reference="OWN-LE",
                        office_id=office.id,
                        legal_entity_id=entity.id,
                        **values,
                    )
                )
                first = partial(
                    services.create_representation,
                    context,
                    reference="RACE-A",
                    person_id=item.id,
                    legal_entity_id=entity.id,
                    scope_kind="ALL",
                    powers=["VIEW_REPRESENTED_OFFICES"],
                    office_ids=[],
                    **values,
                )
                second = partial(
                    services.create_representation,
                    context,
                    reference="RACE-B",
                    person_id=item.id,
                    legal_entity_id=entity.id,
                    scope_kind="ALL",
                    powers=["VIEW_REPRESENTED_OFFICES"],
                    office_ids=[],
                    **values,
                )
        outcomes = race(pool, first, second, "registry_" + kind)
        assert sorted(outcomes) == ["committed", "rejected"]


def ordered_check(
    pool: ThreadPoolExecutor, context: Any, mutation: Any, operation: Any, kind: str
) -> None:
    held, waiting = threading.Event(), threading.Event()
    pids = []

    def backend() -> None:
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_backend_pid()")
            pids.append(cursor.fetchone()[0])

    def first() -> None:
        backend()
        with authorized(context, "registry.update_person"):
            held.set()
            assert waiting.wait(timeout=10)
            mutation()

    def second() -> str:
        backend()
        assert held.wait(timeout=10)
        waiting.set()
        try:
            operation()
            return "committed"
        except PermissionDenied, ValidationError, DatabaseError:
            return "rejected"

    one, two = pool.submit(isolated, first), pool.submit(isolated, second)
    one.result(timeout=45)
    outcome = two.result(timeout=45)
    assert len(set(pids)) == 2 and outcome == "rejected"
    evidence_path("concurrency/registry_" + kind + ".json").write_text(
        json.dumps(
            {
                "case": kind,
                "status": "PASS",
                "sessions": pids,
                "workers": 2,
                "order": "mutation_or_expiry_before_protected_operation",
                "outcome": outcome,
            }
        ),
        encoding="utf-8",
    )


@pytest.mark.parametrize(
    "kind",
    [
        "representation_revoked",
        "occupancy_ended",
        "catalog_changed",
        "relationship_changed",
        "importer_permission_revoked",
        "committee_expired",
    ],
)
def test_CONC_registry_rechecks_after_revocation_change_or_expiry(kind: str) -> None:
    with ThreadPoolExecutor(max_workers=2) as pool:

        def run(action: Any) -> Any:
            return pool.submit(isolated, action).result(timeout=45)

        context, _, _ = run(seed_admin)
        office = run(lambda: office_for(context))
        if kind in {"representation_revoked", "occupancy_ended", "committee_expired"}:
            user, membership, raw = run(
                lambda: invite(
                    context, role="COMMITTEE_MEMBER" if kind == "committee_expired" else "OWNER"
                )
            )
            user = run(lambda: activate(raw))
            ordinary = run(lambda: context_for(user, membership))
            item = run(
                lambda: person(
                    context,
                    existing_profile_id=user.profile.id,
                    primary_phone=user.profile.primary_phone,
                )
            )
            values = {
                "starts_at": timezone.now() - timedelta(days=1),
                "reason": "Carrera sintética",
            }
            if kind == "representation_revoked":
                entity = run(
                    lambda: services.save_legal_entity(
                        context, reference="LE-RACE", legal_name="Entidad sintética"
                    )
                )
                run(
                    lambda: services.create_ownership(
                        context,
                        reference="OWN-LE",
                        office_id=office.id,
                        legal_entity_id=entity.id,
                        **values,
                    )
                )
                relation = run(
                    lambda: services.create_representation(
                        context,
                        reference="REP-RACE",
                        person_id=item.id,
                        legal_entity_id=entity.id,
                        scope_kind="ALL",
                        powers=["VIEW_REPRESENTED_OFFICES"],
                        office_ids=[],
                        **values,
                    )
                )
                mutation = partial(
                    services.revise_relationship,
                    context,
                    "representation",
                    relation.id,
                    reason="Revocación concurrente",
                )
            elif kind == "occupancy_ended":
                relation = run(
                    lambda: services.create_occupancy(
                        context,
                        reference="OCC-RACE",
                        person_id=item.id,
                        office_id=office.id,
                        occupancy_type="TENANT",
                        **values,
                    )
                )
                mutation = partial(
                    services.revise_relationship,
                    context,
                    "occupancy",
                    relation.id,
                    reason="Finalización concurrente",
                )
            else:
                expiry = timezone.now() + timedelta(seconds=2)
                run(
                    lambda: services.appoint_committee(
                        context,
                        reference="COM-RACE",
                        membership_id=membership.id,
                        position="MEMBER",
                        ends_at=expiry,
                        **values,
                    )
                )

                def expire() -> None:
                    while timezone.now() < expiry:
                        time.sleep(0.02)

                mutation = expire

            def operation() -> None:
                if kind == "committee_expired":
                    with authorized(ordinary, "real_estate.view"):
                        require_permission(ordinary, "real_estate.view")
                else:
                    with protected_office(ordinary, office.id):
                        return
        else:
            item = run(lambda: person(context))
            relation = run(
                lambda: services.create_ownership(
                    context,
                    reference="OWN-RACE",
                    person_id=item.id,
                    office_id=office.id,
                    starts_at=timezone.now() - timedelta(days=1),
                    reason="Prueba",
                )
            )
            data = workbooks.write_workbook(
                "persons", context.institution_id, rows={"persons": [person_row("P-NEW")]}
            )
            review = run(lambda: imports.prepare_import(context, "persons", data))
            if kind == "catalog_changed":
                mutation = partial(
                    real_estate.modify,
                    context,
                    "office",
                    office.id,
                    "update",
                    description="Cambio concurrente sintético",
                )
            elif kind == "relationship_changed":
                mutation = partial(
                    services.revise_relationship,
                    context,
                    "ownership",
                    relation.id,
                    reason="Fin concurrente",
                )
            else:

                def revoke_import() -> None:
                    RolePermission.objects.filter(
                        role__code="SYSTEM_ADMIN", permission__code="registry.import"
                    ).update(is_active=False)

                mutation = revoke_import
            operation = partial(imports.apply_review, context, review.id, confirmed=True)
        ordered_check(pool, context, mutation, operation, kind)
