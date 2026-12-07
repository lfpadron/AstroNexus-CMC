"""Deterministic synthetic business patterns; credentials stay in the private fixture."""

import hashlib
import json
import time
from collections.abc import Callable
from datetime import timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import psutil
from apps.core.models import User
from apps.identity.local_files import private_write
from apps.identity.models import InstitutionMembership, Specialty
from apps.real_estate.models import Office
from apps.real_estate_relationships import exports, imports, queries, services, workbooks
from apps.real_estate_relationships.authorization import resolve_offices
from apps.real_estate_relationships.models import PersonRecord
from django.db import connection
from django.utils import timezone

from scripts.evidence import ROOT, evidence_path
from tests.identity_helpers import context_for
from tests.test_registry_excel import person_row


def measure(operation: Callable[[], Any]) -> tuple[Any, dict[str, Any]]:
    statements = 0

    def count(execute: Any, sql: Any, params: Any, many: Any, context: Any) -> Any:
        nonlocal statements
        statements += 1
        return execute(sql, params, many, context)

    start = time.perf_counter()
    with connection.execute_wrapper(count):
        value = operation()
    return value, {
        "seconds": round(time.perf_counter() - start, 6),
        "queries": statements,
        "rss_bytes_after": psutil.Process().memory_info().rss,
    }


def dataset(building_id: UUID, *, start: str) -> dict[str, list[dict[str, Any]]]:
    rows: dict[str, list[dict[str, Any]]] = {key: [] for key in workbooks.MODE_SHEETS["integral"]}
    for index in range(1, 251):
        rows["offices"].append(
            {
                "floor": "P1" if index <= 125 else "P2",
                "identifier": f"R-{index:03}",
                "description": f"Consultorio sintético {index:03}",
                "active": "Sí",
            }
        )
    # The first eight people reuse explicitly registered account profiles.
    for index in range(9, 401):
        rows["persons"].append(
            {
                **person_row(f"P-{index:03}"),
                "first_name": f"Persona sintética {index:03}",
                "last_name": "Demostración",
                "is_doctor": "Sí" if index % 4 == 0 else "No",
                "primary_specialty": "SYN-ESP" if index % 4 == 0 else "",
            }
        )
    for index in range(1, 31):
        rows["legal_entities"].append(
            {
                "reference": f"LE-{index:03}",
                "legal_name": f"Entidad sintética {index:03}",
                "is_active": "Sí",
            }
        )
    for index in range(1, 251):
        entity = index <= 50
        rows["ownership"].append(
            {
                "reference": f"OWN-{index:03}",
                "building": str(building_id),
                "office": f"R-{index:03}",
                "owner_type": "LEGAL_ENTITY" if entity else "PERSON",
                "owner": f"LE-{(index - 1) % 30 + 1:03}"
                if entity
                else f"P-{(index - 51) % 200 + 1:03}",
                "starts_at": start,
                "percentage": "50" if index <= 100 else "",
            }
        )
    for index in range(1, 51):
        rows["ownership"].append(
            {
                "reference": f"OWN-{250 + index:03}",
                "building": str(building_id),
                "office": f"R-{index:03}",
                "owner_type": "PERSON",
                "owner": f"P-{index:03}",
                "starts_at": start,
                "percentage": "50",
            }
        )
    for index in range(1, 61):
        entity_number = (index - 1) % 30 + 1
        reference = f"REP-{index:03}"
        rows["representatives"].append(
            {
                "reference": reference,
                "legal_entity": f"LE-{entity_number:03}",
                "person": f"P-{index:03}",
                "starts_at": start,
                "scope_kind": "SELECTED" if index <= 30 else "ALL",
            }
        )
        rows["powers"].append({"representation": reference, "power": "VIEW_REPRESENTED_OFFICES"})
        if index % 2:
            rows["powers"].append(
                {"representation": reference, "power": "VIEW_OWNERSHIP_RELATIONSHIPS"}
            )
        if index <= 30:
            rows["scope"].append(
                {
                    "representation": reference,
                    "building": str(building_id),
                    "office": f"R-{entity_number:03}",
                }
            )
    for index in range(1, 451):
        rows["occupants"].append(
            {
                "reference": f"OCC-{index:03}",
                "person": f"P-{(index - 1) % 400 + 1:03}",
                "building": str(building_id),
                "office": f"R-{(index - 1) % 250 + 1:03}",
                "occupancy_type": "TENANT" if index % 2 else "AUTHORIZED_OCCUPANT",
                "starts_at": start,
            }
        )
    return rows


def seed_registry(directory: Path) -> dict[str, Any]:
    if (
        not connection.settings_dict["NAME"].startswith("f13_demo_")
        or PersonRecord.objects.exists()
    ):
        raise ValueError("Registry demo requires a new isolated f13_demo_ database")
    fixture = json.loads((directory / "browser-fixture.json").read_text(encoding="utf-8"))
    admin = User.objects.get(id=fixture["users"]["admin"]["id"])
    context = context_for(admin, InstitutionMembership.objects.get(user=admin), mfa=True)
    specialty = Specialty.objects.get(institution_id=context.institution_id, code="SYN-ESP")
    for index, label in enumerate(
        ["doctor", "owner", "staff", "manager", "multiple", "committee", "admin2", "reserve"], 1
    ):
        user = User.objects.select_related("profile").get(id=fixture["users"][label]["id"])
        services.save_person(
            context,
            reference=f"P-{index:03}",
            existing_profile_id=user.profile.id,
            first_name=user.profile.first_name,
            last_name=user.profile.last_name,
            primary_phone=user.profile.primary_phone,
            email=user.email,
            is_doctor=label in {"doctor", "multiple"},
            is_owner=True,
            primary_specialty_id=specialty.id if label in {"doctor", "multiple"} else None,
        )
    anchor = timezone.now().replace(microsecond=0)
    building_id = UUID(fixture["building_id"])
    rows = dataset(building_id, start=(anchor - timedelta(days=30)).isoformat())
    data = workbooks.write_workbook(
        "integral", context.institution_id, building_id=building_id, rows=rows
    )
    example = evidence_path("examples/integral-synthetic.xlsx", output=True)
    example.write_bytes(data)
    user_count = User.objects.count()
    review, dry = measure(
        lambda: imports.prepare_import(context, "integral", data, building_id=building_id)
    )
    if not review.plan["applicable"]:
        raise AssertionError(json.dumps(review.plan["rows"])[:3000])
    _, apply = measure(lambda: imports.apply_review(context, review.id, confirmed=True))
    assert User.objects.count() == user_count
    print(
        json.dumps(
            {
                "stage": "integral_applied",
                "rows": sum(map(len, rows.values())),
                "seconds": apply["seconds"],
            }
        ),
        flush=True,
    )
    manifest = []
    for mode in workbooks.LABELS:
        payload = exports.template(context, mode, building_id=building_id)
        path = evidence_path("initial/templates/" + workbooks.filename(mode), output=True)
        path.write_bytes(payload)
        manifest.append(
            {
                "mode": mode,
                "path": str(path.relative_to(ROOT)),
                "sha256": hashlib.sha256(payload).hexdigest(),
            }
        )
        if mode != "offices":
            example_data = exports.export(context, mode, building_id=building_id)
            evidence_path("initial/examples/" + workbooks.filename(mode), output=True).write_bytes(
                example_data
            )
    # The large import is measured once; stable read and repeated dry-run operations are repeated.
    timings: dict[str, Any] = {"integral_initial_dry_run": [dry], "integral_initial_apply": [apply]}
    own = User.objects.get(id=fixture["users"]["owner"]["id"])
    own_context = context_for(own, InstitutionMembership.objects.get(user=own))
    for label, operation in {
        "persons_page": lambda: list(queries.collection(context, "persons")[:25]),
        "my_offices": lambda: resolve_offices(own_context),
        "integral_idempotent_dry_run": lambda: imports.prepare_import(
            context, "integral", data, building_id=building_id
        ),
        "integral_export": lambda: exports.export(context, "integral", building_id=building_id),
    }.items():
        timings[label] = [measure(operation)[1] for _ in range(3)]
    fixture["registry"] = {
        "anchor": anchor.isoformat(),
        "person_id": str(PersonRecord.objects.get(reference="P-009").id),
        "office_id": str(Office.objects.get(building_id=building_id, identifier="R-001").id),
        "example": str(example),
    }
    private_write(directory / "browser-registry-fixture.json", json.dumps(fixture).encode())
    result = {
        "status": "PASS",
        "synthetic_only": True,
        "seed": "registry-v1",
        "anchor": anchor.isoformat(),
        "database": connection.settings_dict["NAME"],
        "counts": {key: len(values) for key, values in rows.items()},
        "persons": PersonRecord.objects.count(),
        "users_before": user_count,
        "users_after": User.objects.count(),
        "timings": timings,
        "capacity_certification": False,
        "rss_method": "process RSS after each operation",
    }
    evidence_path("initial-performance.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    evidence_path("initial-templates-manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    return result
