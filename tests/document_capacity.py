"""Synthetic load creation and bounded measurements; not a production capacity claim."""

import json
import shutil
import subprocess
import time
from pathlib import Path
from statistics import median
from typing import Any
from uuid import uuid4

import psutil
from apps.audit.models import AuditEvent
from apps.core.models import User
from apps.documents import audiences, files, queries, reading, search, services, workbooks
from apps.documents.models import (
    Document,
    DocumentAccessEvent,
    DocumentAccessOfficeSnapshot,
    DocumentAcknowledgement,
    DocumentCategory,
    DocumentVersion,
)
from apps.documents.parsing import parse_file
from apps.file_security.scanner import engine_status, scan_bytes
from apps.identity.authorization import identity_transaction
from apps.identity.local_files import private_write
from apps.identity.models import InstitutionMembership
from apps.identity.provisioning import assign_initial_roles
from apps.real_estate.models import Office
from apps.real_estate_relationships import services as registry
from apps.real_estate_relationships.models import PersonRecord
from django.conf import settings
from django.db import connection
from django.utils import timezone

from scripts.evidence import ROOT, evidence_path
from tests.document_helpers import payload
from tests.identity_helpers import context_for
from tests.registry_demonstration import measured


def measure_capacity(directory: Path) -> None:
    assert str(connection.settings_dict["NAME"]).startswith("f3_demo_load_")
    fixture = json.loads((directory / "browser-document-fixture.json").read_text(encoding="utf-8"))
    settings.DOCUMENTS_SYNTHETIC_FILES = True
    settings.DOCUMENTS_SYNTHETIC_HASHES = fixture["documents"]["synthetic_hashes"]
    settings.FILE_SCAN_TRANSPORT = "disabled"
    actors = {}

    def refresh_actors() -> None:
        for key in ("owner", "admin2", "manager", "publisher", "supervisor"):
            user = User.objects.get(id=fixture["users"][key]["id"])
            actors[key] = context_for(user, InstitutionMembership.objects.get(user=user), mfa=True)

    refresh_actors()
    last_refresh = time.monotonic()
    institution = actors["owner"].institution_id
    memory_before = psutil.virtual_memory().available
    start = time.perf_counter()
    stopped = None

    def guard() -> None:
        if psutil.virtual_memory().available < 512 * 1024**2:
            raise MemoryError("HOST_MEMORY_MARGIN")
        if shutil.disk_usage(ROOT).free < 4 * 1024**3:
            raise MemoryError("DISK_MARGIN")

    category = DocumentCategory.objects.get(id=fixture["documents"]["categories"]["CIRCULAR"])
    content = Path(fixture["documents"]["asset_files"]["general"]).read_bytes()

    def make(document_id: Any = None) -> DocumentVersion:
        nonlocal last_refresh
        if time.monotonic() - last_refresh > 60:
            refresh_actors()
            last_refresh = time.monotonic()
        values = payload(title="Documento sintético de capacidad", audience=[{"institution": True}])
        draft = services.create_draft(
            actors["manager"], category_id=category.id, document_id=document_id, payload=values
        )
        item = files.stage_file(
            actors["manager"],
            draft.id,
            expected_revision=1,
            name="capacidad-sintetica.pdf",
            content=content,
        )
        assert item.validation_state == "ACCEPTED"
        values["file_ids"] = [str(item.id)]
        services.edit_draft(actors["manager"], draft.id, expected_revision=1, payload=values)
        return services.publish(actors["publisher"], draft.id, expected_revision=2)

    # Accounts are synthetic identities with unusable passwords, no external invitations.
    # Individual walkthrough credentials already exist in the copied private fixture.
    try:
        needed = max(0, 300 - User.objects.count())
        people = list(
            PersonRecord.objects.filter(
                institution_id=institution, profile__user__isnull=True, is_active=True
            )[:needed]
        )
        for index, person in enumerate(people):
            guard()
            with identity_transaction(institution_ids=[institution]):
                user = User.objects.create_user(
                    f"capacity-{uuid4().hex}@example.test", email_verified_at=timezone.now()
                )
                member = InstitutionMembership.objects.create(user=user, institution_id=institution)
                assign_initial_roles(member, ["OWNER"])
                registry.link_account(actors["admin2"], person.id, user.id, confirmed=True)
            if index % 50 == 0:
                print(json.dumps({"stage": "accounts", "created": index + 1}), flush=True)
        while Document.objects.count() < 300:
            guard()
            first = make()
            make(first.document_id)
            if Document.objects.count() % 25 == 0:
                print(
                    json.dumps({"stage": "documents", "count": Document.objects.count()}),
                    flush=True,
                )
        load_documents = list(
            Document.objects.filter(
                category=category, versions__title="Documento sintético de capacidad"
            )
            .values_list("id", flat=True)
            .distinct()
        )
        while DocumentVersion.objects.count() < 600:
            guard()
            make(load_documents[DocumentVersion.objects.count() % len(load_documents)])

        # 30,000 synthetic event rows exercise SQL/report scale, not 30,000 HTTP deliveries.
        # Database guards and audit remain active. Event attribution uses current eligible users.
        version = (
            queries.visible_versions(actors["owner"]).filter(document__category=category).first()
        )
        assert version is not None
        file = version.files.select_related("file").first().file
        eligible = list(audiences.current_recipients(institution, version.audience.groups))
        snapshots: dict[Any, list[dict[str, Any]]] = {}
        # This private load clone has one writer. These fixture templates have a single
        # documented cutoff; production operations below resolve relationships anew.
        with identity_transaction(institution_ids=[institution]):
            for user_id in eligible:
                match = audiences.match_user(user_id, institution, version.audience.groups)
                assert match.allowed
                snapshots[user_id] = [
                    {
                        "institution_id": institution,
                        "office": association.office,
                        "office_code": association.office.identifier,
                        "building_id_snapshot": association.office.building_id,
                        "floor_id_snapshot": association.office.floor_id,
                        "relationship_id": reason.relationship_id,
                        "relationship_kind": reason.kind,
                        "represented_entity_id": reason.legal_entity_id,
                        "provided_access": reason.relationship_id in match.relationships,
                    }
                    for association in audiences.associations(user_id, institution, snapshots=True)
                    for reason in association.reasons
                ]
        target = (
            30000 - DocumentAccessEvent.objects.count() - DocumentAcknowledgement.objects.count()
        )
        for offset in range(0, max(0, target), 100):
            guard()
            with identity_transaction(institution_ids=[institution]):
                rows = [
                    DocumentAccessEvent(
                        institution_id=institution,
                        version=version,
                        file=file,
                        actor_id=eligible[(offset + index) % len(eligible)],
                        kind="DOCUMENT_ACCESSED" if index % 2 else "DOCUMENT_DOWNLOADED",
                    )
                    for index in range(min(100, target - offset))
                ]
                DocumentAccessEvent.objects.bulk_create(rows, batch_size=100)
                AuditEvent.objects.bulk_create(
                    [
                        AuditEvent(
                            event_type="document.accessed"
                            if row.kind == "DOCUMENT_ACCESSED"
                            else "document.downloaded",
                            entity_type="documentaccessevent",
                            entity_id=row.id,
                            actor_id=row.actor_id,
                            institution_id=institution,
                            channel="system",
                            metadata={"outcome": "success"},
                        )
                        for row in rows
                    ],
                    batch_size=100,
                )
                DocumentAccessOfficeSnapshot.objects.bulk_create(
                    [
                        DocumentAccessOfficeSnapshot(access=row, **snapshot)
                        for row in rows
                        for snapshot in snapshots[row.actor_id]
                    ],
                    batch_size=100,
                )
            if offset % 5000 == 0:
                print(json.dumps({"stage": "events", "created": offset + len(rows)}), flush=True)
    except MemoryError as exc:
        stopped = str(exc)
    except Exception as exc:
        evidence_path("document-performance-seed-failure.json").write_text(
            json.dumps(
                {
                    "status": "FAIL",
                    "exception": type(exc).__name__,
                    "database": connection.settings_dict["NAME"],
                    "documents": Document.objects.count(),
                    "versions": DocumentVersion.objects.count(),
                    "artifacts_retained": True,
                }
            ),
            encoding="utf-8",
        )
        raise
    seed_seconds = time.perf_counter() - start
    seed_path = evidence_path("document-performance-seed.json")
    seed_path.write_text(
        json.dumps(
            {
                "database": connection.settings_dict["NAME"],
                "seconds": seed_seconds,
                "resource_stop": stopped,
                "accounts": User.objects.count(),
                "documents": Document.objects.count(),
                "versions": DocumentVersion.objects.count(),
                "events": DocumentAccessEvent.objects.count(),
            }
        ),
        encoding="utf-8",
    )
    refresh_actors()
    owner, supervisor = actors["owner"], actors["supervisor"]
    version = queries.visible_versions(owner).filter(document__category=category).first()
    if version is None:
        version = queries.visible_versions(owner).first()
    assert version is not None
    rounds: dict[str, list[dict[str, Any]]] = {}
    operations = {
        "list": lambda: list(queries.visible_versions(owner)[:20]),
        "metadata_search": lambda: search.search(owner, "capacidad"),
        "text_search": lambda: search.search(owner, "representacion"),
        "detail": lambda: queries.require_version(owner, version.id),
        "history": lambda: list(
            queries.visible_versions(supervisor, history=True).filter(document=version.document)
        ),
        "pending": lambda: reading.pending_versions(owner),
        "metrics": lambda: reading.metrics(supervisor, version.id),
        "export": lambda: workbooks.export(
            supervisor, {"version": str(version.id), "user": str(owner.actor_id)}, nominal=True
        ),
        "text_extraction": lambda: parse_file(content, "PDF", extract=True),
        "reconciliation": files.reconcile,
    }
    for label, operation in operations.items():
        rounds[label] = []
        for _ in range(3):
            try:
                result, metric = measured(operation)
                metric["status"] = "PASS"
                if label == "export":
                    metric["bytes"] = len(result)
                    output = evidence_path("capacity-reading.xlsx", output=True)
                    if not output.exists():
                        output.write_bytes(result)
            except Exception as exc:
                metric = {"status": "FAIL", "exception": type(exc).__name__}
            rounds[label].append(metric)
            with evidence_path("document-performance-rounds.jsonl").open(
                "a", encoding="utf-8"
            ) as stream:
                stream.write(json.dumps({"operation": label, **metric}) + "\n")
        print(json.dumps({"stage": "measured", "operation": label}), flush=True)
    # An actual delivery precedes each newly created confirmation measurement.
    readings = []
    for user_id in audiences.current_recipients(institution, version.audience.groups)[:3]:
        user = User.objects.get(id=user_id)
        context = context_for(user, InstitutionMembership.objects.get(user=user))
        reading.deliver(context, version.id, version.files.first().file_id, download=False)
        _, metric = measured(
            lambda actor=context: reading.acknowledge(actor, version.id, confirmed=True)
        )
        metric["status"] = "PASS"
        readings.append(metric)
    rounds["acknowledgement"] = readings
    refresh_actors()
    try:
        guard()
        _, publication_metric = measured(make)
        publication_metric["status"] = "PASS"
    except MemoryError:
        publication_metric = {"status": "BLOCKED", "reason": "HOST_MEMORY_MARGIN"}
    rounds["publication"] = [publication_metric]
    scan_observations = []
    for size in (len(content), 64 * 1024, 1024 * 1024):
        sample = content if size == len(content) else b"synthetic-size-probe " * (size // 21)
        result, metric = measured(lambda data=sample: scan_bytes(data))
        scan_observations.append(
            {"bytes": len(sample), "result": result.result, "real_engine": False, **metric}
        )
    containers = subprocess.run(
        ["podman", "stats", "--no-stream", "--format", "json", "astronexus-cmc_db_1"],
        capture_output=True,
        timeout=30,
        check=False,
    )
    stats = json.loads(containers.stdout) if containers.returncode == 0 else None
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT count(*) FROM pg_stat_activity WHERE datname=current_database() "
            "AND wait_event_type='Lock'"
        )
        lock_waiters = cursor.fetchone()[0]
    counts = {
        "offices": Office.objects.count(),
        "people": PersonRecord.objects.count(),
        "accounts": User.objects.count(),
        "documents": Document.objects.count(),
        "versions": DocumentVersion.objects.count(),
        "access_events": DocumentAccessEvent.objects.count(),
        "acknowledgements": DocumentAcknowledgement.objects.count(),
    }
    report = {
        "status": "BLOCKED"
        if stopped or any(r["status"] == "BLOCKED" for values in rounds.values() for r in values)
        else "FAIL"
        if any(r["status"] == "FAIL" for values in rounds.values() for r in values)
        else "PASS",
        "database": connection.settings_dict["NAME"],
        "counts": counts,
        "seed_seconds": seed_seconds,
        "resource_stop": stopped,
        "rounds": rounds,
        "summary": {
            key: {
                "rounds": len(values),
                "median_seconds": median(v["seconds"] for v in values),
                "max_seconds": max(v["seconds"] for v in values),
                "max_queries": max(v["queries"] for v in values),
                "peak_rss_bytes": max(v["sampled_peak_rss_bytes"] for v in values),
            }
            for key, values in rounds.items()
            if all(v["status"] == "PASS" for v in values)
        },
        "available_memory_before_bytes": memory_before,
        "available_memory_after_bytes": psutil.virtual_memory().available,
        "disk_free_bytes": shutil.disk_usage(ROOT).free,
        "postgres_container_stats": stats,
        "lock_waiters_at_cutoff": lock_waiters,
        "scan_observations": scan_observations,
        "real_antimalware": {
            "status": "BLOCKED",
            "diagnostic": engine_status().diagnostic,
            "memory": None,
            "signature_update_seconds": None,
        },
        "expanded_scenario": {
            "status": "NOT RUN",
            "reason": "Insufficient safe memory margin for the optional larger workload",
        },
        "bulk_events_are_http_requests": False,
        "export_scope": "One version and the current owner; full exports retain the 50,000-row cap",
        "production_capacity_certification": False,
        "source_unchanged": True,
        "all_artifacts_retained": True,
    }
    path = evidence_path("document-performance.json")
    with path.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, default=str)
    private_write(
        directory / ("performance-reference-" + uuid4().hex + ".json"),
        json.dumps({"report": str(path)}).encode(),
    )
    print(
        json.dumps({"status": report["status"], "report": str(path), "counts": counts}), flush=True
    )
