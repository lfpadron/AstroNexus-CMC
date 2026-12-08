"""Current permissions, exact review content, append-only rescans and private API contracts."""

import json
import subprocess

import pytest
from apps.audit.models import AuditEvent
from apps.documents import files, reading, services, workbooks
from apps.documents.models import DocumentAccessEvent, DocumentFile
from apps.file_security import scanner
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError, connection, transaction
from django.test import Client

from scripts.evidence import evidence_path
from tests.document_helpers import (
    document_world,
    pdf_content,
    prepared_draft,
    published_version,
)
from tests.test_identity_real_estate import bind_client

pytestmark = pytest.mark.django_db


def test_F3_PERM_001_portal_api_matrix(settings, tmp_path):
    world = document_world(settings, tmp_path)
    version = published_version(world)
    draft = prepared_draft(world)
    permissions = {
        "owner": {"view"},
        "staff": {"view"},
        "receiver": {"view"},
        "publisher": {"view", "draft"},
        "editor": {"view", "draft"},
        "approver": {"view", "draft", "history", "metrics"},
        "custodian": {"view", "draft", "history", "category"},
        "technical": set(),
    }
    checks = []
    for actor, grants in permissions.items():
        client = Client()
        bind_client(client, getattr(world, actor))
        for surface, base in (("portal", "/portal/documents/"), ("api", "/api/v1/documents/")):
            routes = {
                "view": ["", f"{version.id}/", "pending/"],
                "draft": ["drafts/", f"drafts/{draft.id}/", f"drafts/{draft.id}/audience/"],
                "history": ["?history=1"],
                "metrics": [f"{version.id}/metrics/"],
                "category": ["categories/"],
            }
            for capability, suffixes in routes.items():
                for suffix in suffixes:
                    response = client.get(base + suffix)
                    expected = 200 if capability in grants else 403
                    assert response.status_code == expected, (
                        actor,
                        surface,
                        suffix,
                        response.status_code,
                    )
                    checks.append(
                        {
                            "actor": actor,
                            "surface": surface,
                            "capability": capability,
                            "route": suffix.replace(str(version.id), "<version>").replace(
                                str(draft.id), "<draft>"
                            ),
                            "expected": expected,
                            "actual": response.status_code,
                            "status": "PASS",
                        }
                    )
    assert not DocumentAccessEvent.objects.filter(institution=world.institution).exists()
    evidence_path("document-permission-matrix.json").write_text(
        json.dumps({"status": "PASS", "checks": checks}, indent=2), encoding="utf-8"
    )


def test_F3_REVIEW_001_exact_private_draft_preview_and_restriction(settings, tmp_path):
    world = document_world(settings, tmp_path)
    draft = prepared_draft(world)
    item = DocumentFile.objects.get(draft=draft)
    original = pdf_content()
    data, _, _ = files.preview_file(world.approver, draft.id, item.id, expected_revision=2)
    assert (
        data == original
        and not DocumentAccessEvent.objects.filter(institution=world.institution).exists()
    )
    assert (
        AuditEvent.objects.filter(institution_id=world.institution.id)
        .filter(event_type="document.file_previewed", entity_id=item.id)
        .count()
        == 1
    )
    with pytest.raises(PermissionDenied):
        files.preview_file(world.owner, draft.id, item.id, expected_revision=2)
    services.review_action(world.editor, draft.id, "submit", expected_revision=2)
    services.review_action(world.approver, draft.id, "approve", expected_revision=2)
    version = services.publish(world.publisher, draft.id, expected_revision=2)
    with pytest.raises(ValidationError):
        files.preview_file(world.approver, draft.id, item.id, expected_revision=2)
    services.revoke_or_restrict(
        world.custodian, version.id, restriction=True, reason="Restricción sintética"
    )
    with pytest.raises(PermissionDenied):
        services.require_draft(world.editor, draft.id, "document.manage_drafts")
    assert services.require_draft(world.custodian, draft.id, "document.manage_drafts")[0] == draft


def test_F3_AV_010_rescan_preserves_revision_and_newest_failure_blocks(settings, tmp_path):
    world = document_world(settings, tmp_path)
    version = published_version(world)
    item = version.files.get().file
    revision = version.revision
    old = item.scan_id
    fresh = files.rescan_file(world.editor, revision.draft_id, item.id, expected_revision=2)
    assert fresh.id != old and files.latest_scan(item) == fresh
    revision.refresh_from_db()
    assert revision.content_hash == version.approval.content_hash
    settings.DOCUMENTS_SYNTHETIC_FILES = False
    failed = files.rescan_file(world.editor, revision.draft_id, item.id, expected_revision=2)
    assert failed.result == "UNAVAILABLE"
    settings.DOCUMENTS_SYNTHETIC_FILES = True
    with pytest.raises(ValidationError):
        reading.deliver(world.owner, version.id, item.id, download=True)
    renewed = files.rescan_file(world.editor, revision.draft_id, item.id, expected_revision=2)
    assert files.latest_scan(item) == renewed
    assert reading.deliver(world.owner, version.id, item.id, download=True)[0] == pdf_content()
    item.refresh_from_db()
    assert item.scan_id == old


@pytest.mark.parametrize(
    "exit_code,line,expected",
    [
        (0, b"stdin: OK", "CLEAN"),
        (2, b"stdin: OK", "ERROR"),
        (1, b"stdin: Synthetic.Test FOUND", "INFECTED"),
        (0, b"stdin: Synthetic.Test FOUND", "ERROR"),
    ],
)
def test_F3_AV_UNIT_007_exec_exit_status(exit_code, line, expected, monkeypatch, settings):
    from tests.test_document_scanner import observation

    settings.FILE_SCAN_TRANSPORT = "exec"
    monkeypatch.setattr(scanner, "engine_status", lambda: observation().status)
    monkeypatch.setattr(
        scanner, "exec_command", lambda *args: subprocess.CompletedProcess([], exit_code, line, b"")
    )
    assert scanner.scan_bytes(b"synthetic bounded bytes").result == expected


def test_F3_EXPORT_002_normalized_filters_audited_and_unknown_rejected(settings, tmp_path):
    world = document_world(settings, tmp_path)
    version = published_version(world)
    workbooks.export(
        world.approver, {"version": str(version.id), "date_from": "2020-01-01"}, nominal=True
    )
    rows = list(
        AuditEvent.objects.filter(institution_id=world.institution.id)
        .filter(event_type="document.exported", entity_id=version.id)
        .values_list("metadata", flat=True)
    )
    values = {key: value for row in rows for key, value in row.get("doc_filters", {}).items()}
    assert values == {
        "version": str(version.id),
        "date_from": "2020-01-01",
        "nominal": True,
        "history": False,
    }
    assert all(len(json.dumps(row).encode()) <= 512 for row in rows)
    from apps.documents.audit import event

    with pytest.raises((ValidationError, DatabaseError)), transaction.atomic():
        event(
            world.approver, "exported", version, metadata={"doc_filters": {"secret": "not allowed"}}
        )
    with pytest.raises(DatabaseError), transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("UPDATE audit_auditevent SET metadata='{}' WHERE entity_id=%s", [version.id])


def test_F3_API_003_revision_actions_and_paginated_lists_closed(settings, tmp_path):
    world = document_world(settings, tmp_path)
    draft = prepared_draft(world)
    version = published_version(world)
    client = Client()
    bind_client(client, world.publisher)
    base = "/api/v1/documents/"
    for suffix in ("", "pending/", "drafts/"):
        response = client.get(base + suffix, {"limit": 1})
        assert response.status_code == 200 and len(response.json()["results"]) <= 1
    assert client.get(base + f"{version.id}/", {"history": "yes"}).status_code == 400
    response = client.post(
        base + f"drafts/{draft.id}/actions/publish/",
        json.dumps({"expected_revision": 2, "confirmed": True, "at": "2027-01-01T00:00:00Z"}),
        content_type="application/json",
    )
    assert response.status_code == 400
    strict = Client(enforce_csrf_checks=True)
    bind_client(strict, world.publisher)
    response = strict.post(
        base + f"drafts/{draft.id}/actions/publish/",
        json.dumps({"expected_revision": 2, "confirmed": True}),
        content_type="application/json",
    )
    assert response.status_code == 403
