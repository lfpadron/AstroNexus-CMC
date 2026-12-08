"""Reporting boundaries, multi-role scope and durable failure observations."""

import io
from datetime import date, timedelta
from uuid import uuid4

import pytest
from apps.audit.models import AuditEvent
from apps.documents import files, reading, services, workbooks
from apps.documents.models import DocumentFile, DocumentVersion
from apps.file_security.models import FileScanResult
from apps.identity.models import Permission, Role, RoleAssignment, RolePermission
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError, transaction
from django.test import Client
from django.utils import timezone
from openpyxl import load_workbook

from tests.document_helpers import (
    document_world,
    payload,
    pdf_content,
    prepared_draft,
    published_version,
)
from tests.test_document_audiences import relationships
from tests.test_identity_real_estate import bind_client, building_for


@pytest.mark.django_db
def test_F3_EXPORT_006_row_budget_includes_relationship_snapshots(settings, tmp_path, monkeypatch):
    world = document_world(settings, tmp_path)
    relationships(world)
    version = published_version(world)
    reading.deliver(world.owner, version.id, version.files.get().file_id, download=True)
    # Summary + eleven recipients + one delivery + two office snapshots exceed this budget.
    full = workbooks.export(world.approver, {"version": str(version.id)}, nominal=True)
    workbook = load_workbook(io.BytesIO(full))
    count = sum(sheet.max_row - 1 for sheet in list(workbook)[:4])
    monkeypatch.setattr(workbooks, "MAX_ROWS", count - 1)
    with pytest.raises(ValidationError, match="límites"):
        workbooks.export(world.approver, {"version": str(version.id)}, nominal=True)


@pytest.mark.django_db
def test_F3_PERM_002_category_revoke_role_cannot_borrow_another_scope(settings, tmp_path):
    world = document_world(settings, tmp_path)
    version = published_version(world)
    building = building_for(world.owner)
    RoleAssignment.objects.filter(
        membership=world.coordinator_membership, role__code="DOCUMENT_CUSTODIAN"
    ).update(scope_type="building", scope_id=building.id)
    role = Role.objects.create(code="SYNTHETIC_REVOKER", label="Facultad sintética independiente")
    RolePermission.objects.create(
        role=role, permission=Permission.objects.get(code="document.revoke")
    )
    RoleAssignment.objects.create(
        membership=world.coordinator_membership, role=role, scope_type="institution"
    )
    with pytest.raises(PermissionDenied):
        services.revoke_or_restrict(
            world.custodian, version.id, restriction=False, reason="Prueba de ámbito"
        )
    assert not version.events.filter(kind="REVOKED").exists()


@pytest.mark.django_db
def test_F3_FILE_005_scan_fact_survives_storage_failure(settings, tmp_path, monkeypatch):
    world = document_world(settings, tmp_path)
    draft = services.create_draft(world.editor, category_id=world.category.id, payload=payload())

    def fail(*args, **kwargs):
        raise OSError("Synthetic storage failure")

    monkeypatch.setattr(files, "private_write", fail)
    with pytest.raises(OSError):
        files.stage_file(
            world.editor, draft.id, expected_revision=1, name="safe.pdf", content=pdf_content()
        )
    scan = FileScanResult.objects.get(institution=world.institution)
    assert scan.synthetic_only and scan.result == "CLEAN"
    assert AuditEvent.objects.filter(entity_id=scan.id, event_type="file.scan_completed").exists()
    assert not DocumentFile.objects.filter(institution=world.institution).exists()


@pytest.mark.django_db
@pytest.mark.parametrize("field", ["document_date", "valid_from", "valid_until"])
def test_F3_DB_002_publication_cannot_change_approved_dates(field, settings, tmp_path, monkeypatch):
    world = document_world(settings, tmp_path)
    draft = prepared_draft(world)
    services.review_action(world.editor, draft.id, "submit", expected_revision=2)
    services.review_action(world.approver, draft.id, "approve", expected_revision=2)
    create = DocumentVersion.objects.create

    def altered(**kwargs):
        kwargs[field] = (
            date(2020, 1, 1) if field == "document_date" else timezone.now() + timedelta(days=5)
        )
        return create(**kwargs)

    monkeypatch.setattr(DocumentVersion.objects, "create", altered)
    with pytest.raises(DatabaseError), transaction.atomic():
        services.publish(world.publisher, draft.id, expected_revision=2)
    assert not DocumentVersion.objects.filter(institution=world.institution).exists()
    assert not DocumentFile.objects.filter(
        institution=world.institution, consumed_at__isnull=False
    ).exists()


@pytest.mark.django_db
def test_F3_EXPORT_003_geography_preserves_former_occupant_events(settings, tmp_path):
    world = document_world(settings, tmp_path)
    data = relationships(world)
    version = published_version(world)
    for actor in (world.owner, world.other):
        reading.deliver(actor, version.id, version.files.get().file_id, download=True)
    reading.acknowledge(world.owner, version.id, confirmed=True)
    data.occupancy.ends_at = timezone.now()
    data.occupancy.save(update_fields=["ends_at", "updated_at"])
    book = load_workbook(
        io.BytesIO(
            workbooks.export(
                world.approver,
                {"version": str(version.id), "office": str(data.offices[0].id)},
                nominal=True,
            )
        ),
        data_only=True,
    )
    users = {row[4]: row for row in list(book["Usuarios y confirmaciones"].values)[1:]}
    assert users[str(world.owner.actor_id)][6:9] == ("Actual", "Original", "Confirmado")
    assert users[str(world.other.actor_id)][6:9] == ("Histórico", "Original", "No aplica")
    summary = list(book["Resumen"].values)[1]
    assert summary[9] == summary[16] == 1
    assert len(list(book["Consultas y descargas"].values)) == 4
    assert all(
        row[4] == data.offices[0].identifier
        for row in list(book["Relaciones inmobiliarias"].values)[1:]
    )


@pytest.mark.django_db
def test_F3_EXPORT_004_portal_filters_confirmation_and_nominal_delivery(settings, tmp_path):
    world = document_world(settings, tmp_path)
    version = published_version(world)
    client = Client()
    bind_client(client, world.approver)
    path = f"/portal/documents/{version.id}/export/"
    response = client.get(path)
    assert response.status_code == 200 and b'name="version"' in response.content
    assert client.post(path, {"version": str(version.id), "nominal": "on"}).status_code == 200
    response = client.post(
        path, {"version": str(version.id), "nominal": "on", "history": "on", "confirm": "on"}
    )
    assert response.status_code == 200 and response.content[:2] == b"PK"
    assert set(response["Cache-Control"].split(", ")) == {"private", "no-store"}
    bind_client(client, world.owner)
    assert client.get(path).status_code == 403


@pytest.mark.django_db
def test_F3_HTTP_009_rescan_and_review_content_both_surfaces(settings, tmp_path):
    world = document_world(settings, tmp_path)
    draft = prepared_draft(world)
    item = DocumentFile.objects.get(draft=draft)
    client = Client()
    bind_client(client, world.editor)
    portal = f"/portal/documents/drafts/{draft.id}/files/{item.id}"
    assert client.get(portal + "/rescan/").status_code == 200
    assert (
        client.post(portal + "/rescan/", {"expected_revision": 2, "confirm": "on"}).status_code
        == 302
    )
    api = f"/api/v1/documents/drafts/{draft.id}/files/{item.id}"
    assert (
        client.post(
            api + "/rescan/",
            {"expected_revision": 2, "confirmed": True},
            content_type="application/json",
        ).status_code
        == 201
    )
    response = client.post(
        api + "/preview/", {"expected_revision": 2}, content_type="application/json"
    )
    assert response.status_code == 200 and response.content == pdf_content()
    assert (
        client.post(
            api + "/rescan/",
            {"expected_revision": 2, "confirmed": False},
            content_type="application/json",
        ).status_code
        == 400
    )
    assert (
        client.post(
            api.replace(str(item.id), str(uuid4())) + "/preview/",
            {"expected_revision": 2},
            content_type="application/json",
        ).status_code
        == 400
    )


@pytest.mark.parametrize(
    "filters",
    [
        {"unknown": "x"},
        {"user": "bad-uuid"},
        {"date_from": "2026-02-30"},
        {"status": "UNKNOWN"},
        {"event": "UNKNOWN"},
        {"category": 7},
        {"date_from": "2026-12-07", "date_to": "2026-12-01"},
        {"period_start": "2026-12-07", "period_end": "2026-12-01"},
    ],
)
def test_F3_EXPORT_005_closed_filter_contract(filters):
    with pytest.raises(ValidationError):
        workbooks.normalize_filters(filters)
