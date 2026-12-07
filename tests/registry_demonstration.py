"""Complete synthetic scenarios and bounded performance measurements for F1.3."""

import hashlib
import json
import platform
import threading
import time
from collections.abc import Callable
from datetime import timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import django
import psutil
from apps.core.models import User
from apps.identity import real_estate as catalog
from apps.identity.authorization import require_permission
from apps.identity.local_files import private_write
from apps.identity.models import InstitutionMembership
from apps.real_estate.models import Office
from apps.real_estate_relationships import exports, imports, queries, services, workbooks
from apps.real_estate_relationships.authorization import resolve_offices
from apps.real_estate_relationships.models import CommitteeAppointment, PersonRecord
from django.db import connection
from django.utils import timezone

from scripts.evidence import ROOT, evidence_path
from tests.identity_helpers import context_for
from tests.test_registry_excel import integral_rows


def measured(operation: Callable[[], Any]) -> tuple[Any, dict[str, Any]]:
    process = psutil.Process()
    initial = process.memory_info().rss
    peak, statements = initial, 0
    done = threading.Event()

    def sample() -> None:
        nonlocal peak
        while not done.wait(0.01):
            peak = max(peak, process.memory_info().rss)

    def count(execute: Any, sql: Any, params: Any, many: Any, context: Any) -> Any:
        nonlocal statements
        statements += 1
        return execute(sql, params, many, context)

    worker = threading.Thread(target=sample, daemon=True)
    worker.start()
    start = time.perf_counter()
    try:
        with connection.execute_wrapper(count):
            value = operation()
    finally:
        done.set()
        worker.join()
    final = process.memory_info().rss
    return value, {
        "seconds": round(time.perf_counter() - start, 6),
        "queries": statements,
        "initial_rss_bytes": initial,
        "sampled_peak_rss_bytes": max(peak, final),
        "final_rss_bytes": final,
    }


def finish_registry(directory: Path) -> dict[str, Any]:
    fixture = json.loads((directory / "browser-fixture.json").read_text(encoding="utf-8"))
    if not connection.settings_dict["NAME"].startswith("f13_demo_"):
        raise ValueError("Only isolated synthetic databases are allowed")
    admin = User.objects.get(id=fixture["users"]["admin"]["id"])
    context = context_for(admin, InstitutionMembership.objects.get(user=admin), mfa=True)
    building_id = UUID(fixture["building_id"])
    now = timezone.now().replace(microsecond=0)
    if not CommitteeAppointment.objects.filter(reference="COM-HIST").exists():
        member = InstitutionMembership.objects.get(user_id=fixture["users"]["committee"]["id"])
        services.appoint_committee(
            context,
            reference="COM-HIST",
            membership_id=member.id,
            position="MEMBER",
            starts_at=now - timedelta(days=60),
            ends_at=now - timedelta(days=31),
            reason="Nombramiento histórico sintético",
        )
        for suffix, person_ref, start, end in [
            ("HIST", "P-398", now - timedelta(days=60), now - timedelta(days=31)),
            ("FUT", "P-399", now + timedelta(days=365), None),
        ]:
            person = PersonRecord.objects.get(reference=person_ref)
            office = Office.objects.get(building_id=building_id, identifier="R-250")
            services.create_ownership(
                context,
                reference="OWN-" + suffix,
                office_id=office.id,
                person_id=person.id,
                starts_at=start,
                ends_at=end,
                reason="Periodo sintético",
            )
            services.create_occupancy(
                context,
                reference="OCC-" + suffix,
                office_id=office.id,
                person_id=person.id,
                starts_at=start,
                ends_at=end,
                occupancy_type="TENANT",
                reason="Periodo sintético",
            )
        services.create_occupancy(
            context,
            reference="OCC-OWNER",
            person_id=PersonRecord.objects.get(reference="P-001").id,
            office_id=Office.objects.get(building_id=building_id, identifier="R-051").id,
            starts_at=now,
            occupancy_type="OWNER_OCCUPANT",
            reason="Propietario ocupante sintético",
        )
        catalog.modify(
            context,
            "office",
            Office.objects.get(building_id=building_id, identifier="R-250").id,
            "status",
            active=False,
        )
    for variant in ("valid", "invalid"):
        rows = integral_rows(building_id)
        for values in rows.values():
            for row in values:
                for key in ("reference", "person", "owner", "legal_entity", "representation"):
                    if key in row:
                        row[key] = "WEB-" + row[key]
        if variant == "invalid":
            rows["occupants"][0]["person"] = "MISSING"
        path = directory / f"registry-{variant}-v2.xlsx"
        if not path.exists():
            private_write(
                path,
                workbooks.write_workbook(
                    "integral", context.institution_id, building_id=building_id, rows=rows
                ),
            )
    fixture["registry"] = {
        "person_id": str(PersonRecord.objects.get(reference="P-009").id),
        "office_id": str(Office.objects.get(building_id=building_id, identifier="R-001").id),
    }
    # Separate from the identity fixture, which may already contain private credentials.
    extended = directory / "browser-registry-fixture.json"
    if not extended.exists():
        private_write(extended, json.dumps(fixture).encode())
    manifest, operations = [], {}
    for mode in workbooks.LABELS:
        payload, metric = measured(
            lambda mode=mode: exports.template(context, mode, building_id=building_id)
        )
        path = evidence_path("templates/" + workbooks.filename(mode), output=True)
        path.write_bytes(payload)
        manifest.append(
            {
                "mode": mode,
                "path": path.relative_to(ROOT).as_posix(),
                "sha256": hashlib.sha256(payload).hexdigest(),
                "empty": True,
            }
        )
        operations["template_" + mode] = [metric] + [
            measured(lambda mode=mode: exports.template(context, mode, building_id=building_id))[1]
            for _ in range(2)
        ]
        exported = exports.export(context, mode, building_id=building_id)
        evidence_path("examples/" + workbooks.filename(mode), output=True).write_bytes(exported)
        if mode != "offices":
            operations["dry_run_" + mode] = [
                measured(
                    lambda mode=mode, exported=exported: imports.prepare_import(
                        context, mode, exported, building_id=building_id
                    )
                )[1]
                for _ in range(3)
            ]
    user = User.objects.get(id=fixture["users"]["owner"]["id"])
    own = context_for(user, InstitutionMembership.objects.get(user=user))
    office_id = UUID(fixture["registry"]["office_id"])
    read_operations: dict[str, Callable[[], Any]] = {
        "own_offices": lambda: resolve_offices(own),
        "office_relationships": lambda: queries.office_relationships(context, office_id),
        "permission": lambda: require_permission(
            own, "office_relationship.view_self", collection=True
        ),
        "export_integral": lambda: exports.export(context, "integral", building_id=building_id),
    }
    for kind in ("persons", "ownership", "representatives", "occupants"):
        read_operations["list_" + kind] = lambda kind=kind: list(
            queries.collection(context, kind)[:25]
        )
    for label, operation in read_operations.items():
        operations[label] = [measured(operation)[1] for _ in range(3)]
    payload = exports.export(context, "integral", building_id=building_id)
    operations["integral_idempotent_apply"] = []
    for _ in range(3):
        receipt = imports.prepare_import(context, "integral", payload, building_id=building_id)
        assert receipt.plan["applicable"] and not receipt.plan["counts"]["CREATE"]
        _, metric = measured(
            lambda receipt=receipt: imports.apply_review(context, receipt.id, confirmed=True)
        )
        operations["integral_idempotent_apply"].append(metric)
    result = {
        "status": "PASS",
        "database": connection.settings_dict["NAME"],
        "synthetic_only": True,
        "seed": "registry-v1",
        "persons": PersonRecord.objects.count(),
        "users": User.objects.count(),
        "counts": {kind: queries.collection(context, kind).count() for kind in queries.COLLECTIONS},
        "offices": Office.objects.filter(building_id=building_id).count(),
        "operations": operations,
        "environment": {
            "python": platform.python_version(),
            "django": django.get_version(),
            "os": platform.platform(),
            "postgresql_version": connection.pg_version,
        },
        "memory_method": "RSS sampled every 10 ms; short peaks may be missed",
        "capacity_certification": False,
        "limitations": [
            "Single local process; warm database; no load test",
            "Synthetic identity and business data only",
            "Repeated apply is idempotent, not a new 1602-row creation",
        ],
    }
    evidence_path("performance.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    evidence_path("templates-manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    return result
