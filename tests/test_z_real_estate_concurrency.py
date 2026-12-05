import json
import threading
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, cast

import pytest
from apps.audit.models import AuditEvent
from apps.real_estate.excel import apply_import, dry_run, write_template
from apps.real_estate.models import Building, Floor, Office
from apps.real_estate.services import (
    LocalContext,
    create_entity,
    locked,
    move_office,
    rename_office,
    set_status,
)
from django.core.exceptions import ValidationError
from django.db import DatabaseError, connection, connections

from scripts.evidence import evidence_path

pytestmark = pytest.mark.django_db


def isolated(operation: Callable[[], Any]) -> Any:
    try:
        with connection.cursor() as cursor:
            cursor.execute("SET lock_timeout = '8s'")
            cursor.execute("SET statement_timeout = '15s'")
        return operation()
    finally:
        connections.close_all()


def seed() -> tuple[uuid.UUID, uuid.UUID, uuid.UUID, uuid.UUID]:
    context = LocalContext()
    institution = create_entity(
        "institution",
        context=context,
        code="RACE-" + uuid.uuid4().hex[:12],
        name="Concurrencia sintética",
    )
    campus = create_entity(
        "campus", context=context, parent=institution, code="C", name="Sede sintética"
    )
    building = cast(
        Building,
        create_entity(
            "building", context=context, parent=campus, code="B", name="Edificio sintético"
        ),
    )
    floors = [
        cast(
            Floor,
            create_entity(
                "floor", context=context, parent=building, code=str(i), name=f"Piso sintético {i}"
            ),
        )
        for i in range(2)
    ]
    return institution.id, building.id, floors[0].id, floors[1].id


def test_CAT_026_real_postgresql_concurrency(tmp_path: Path) -> None:
    results: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        institution_id, building_id, floor_id, target_id = pool.submit(isolated, seed).result(
            timeout=30
        )

        def race(first: Callable[[], Any], second: Callable[[], Any], name: str) -> list[str]:
            barrier = threading.Barrier(2)
            pids: list[int] = []

            def perform(operation: Callable[[], Any]) -> str:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT pg_backend_pid()")
                    pids.append(cursor.fetchone()[0])
                barrier.wait(timeout=8)
                try:
                    operation()
                    return "committed"
                except DatabaseError, ValidationError:
                    return "rejected"

            futures = [
                pool.submit(isolated, lambda operation=operation: perform(operation))
                for operation in [first, second]
            ]
            outcomes = [future.result(timeout=30) for future in futures]
            assert len(set(pids)) == 2
            results.append({"case": name, "sessions": pids, "outcomes": outcomes})
            return outcomes

        def create(identifier: str) -> None:
            create_entity(
                "office",
                context=LocalContext(),
                parent=Floor.objects.get(id=floor_id),
                identifier=identifier,
            )

        assert sorted(
            race(lambda: create("same"), lambda: create(" SAME "), "normalized_duplicate")
        ) == ["committed", "rejected"]
        pool.submit(isolated, lambda: create("SECOND")).result(timeout=30)
        ids = list(Office.objects.filter(building_id=building_id).values_list("id", flat=True))
        assert sorted(
            race(
                lambda: rename_office(
                    Office.objects.get(id=ids[0]), "OCCUPIED", context=LocalContext()
                ),
                lambda: rename_office(
                    Office.objects.get(id=ids[1]), "occupied", context=LocalContext()
                ),
                "rename_collision",
            )
        ) == ["committed", "rejected"]
        path = tmp_path / "race.xlsx"
        write_template(path, [("0", "Cero")], rows=[("0", "IMPORTED", "", "Sí")])
        plan = pool.submit(
            isolated, lambda: dry_run(Building.objects.get(id=building_id), path)
        ).result(timeout=30)

        def apply() -> None:
            apply_import(Building.objects.get(id=building_id), path, plan)

        assert sorted(race(apply, apply, "simultaneous_imports")) == ["committed", "rejected"]
        assert Office.objects.filter(building_id=building_id, identifier="IMPORTED").count() == 1
        # Make ordering deterministic while the contender uses a genuinely separate connection.
        ready, contender = threading.Event(), threading.Event()

        def deactivate() -> None:
            with locked(Building.objects.get(id=building_id)):
                ready.set()
                assert contender.wait(8)
                set_status(Floor.objects.get(id=floor_id), False, context=LocalContext())

        def dependent() -> str:
            assert ready.wait(8)
            contender.set()
            try:
                create("AFTER-INACTIVE")
            except ValidationError:
                return "rejected"
            return "committed"

        left, right = pool.submit(isolated, deactivate), pool.submit(isolated, dependent)
        left.result(timeout=30)
        assert right.result(timeout=30) == "rejected"
        results.append(
            {"case": "ancestor_inactivation_vs_create", "outcomes": ["committed", "rejected"]}
        )
        pool.submit(
            isolated,
            lambda: set_status(Floor.objects.get(id=floor_id), True, context=LocalContext()),
        ).result(timeout=30)
        imported = Office.objects.get(building_id=building_id, identifier="IMPORTED")
        plan = pool.submit(
            isolated, lambda: dry_run(Building.objects.get(id=building_id), path)
        ).result(timeout=30)
        ready.clear()
        contender.clear()

        def move() -> None:
            with locked(Building.objects.get(id=building_id)):
                ready.set()
                assert contender.wait(8)
                move_office(
                    Office.objects.get(id=imported.id),
                    Floor.objects.get(id=target_id),
                    context=LocalContext(),
                )

        def stale() -> str:
            assert ready.wait(8)
            contender.set()
            try:
                apply()
            except ValidationError:
                return "rejected"
            return "committed"

        left, right = pool.submit(isolated, move), pool.submit(isolated, stale)
        left.result(timeout=30)
        assert right.result(timeout=30) == "rejected"
        results.append({"case": "move_vs_import_stale_plan", "outcomes": ["committed", "rejected"]})
        assert not Office.objects.filter(
            building_id=building_id, identifier="AFTER-INACTIVE"
        ).exists()
        assert (
            AuditEvent.objects.filter(
                institution_id=institution_id, event_type="real_estate.import.applied"
            ).count()
            == 1
        )
    evidence_path("regression/concurrency-results.json").write_text(
        json.dumps(
            {"status": "PASS", "database": "PostgreSQL real, base test_ aislada", "cases": results},
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
