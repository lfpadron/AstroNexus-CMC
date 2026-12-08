import io
from copy import deepcopy
from datetime import timedelta
from uuid import uuid4

import pytest
from apps.audit.models import AuditEvent
from apps.core.models import User
from apps.documents import files, queries, reading, scheduled, search, services, workbooks
from apps.documents.models import (
    DocumentApproval,
    DocumentCategoryPolicy,
    DocumentDraft,
    DocumentFile,
    DocumentVersion,
)
from apps.documents.validation import DEFAULT_POLICY
from apps.identity.models import RoleAssignment
from apps.identity.provisioning import assign_initial_roles
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError, connection, transaction
from django.utils import timezone
from openpyxl import load_workbook

from tests.document_helpers import (
    document_world,
    payload,
    pdf_content,
    prepared_draft,
    published_version,
)

pytestmark = pytest.mark.django_db


def approved(world, **values):
    draft = prepared_draft(world, **values)
    services.review_action(world.editor, draft.id, "submit", expected_revision=2)
    services.review_action(world.approver, draft.id, "approve", expected_revision=2)
    return draft


@pytest.mark.parametrize(
    "case",
    [
        "edit",
        "policy",
        "category",
        "approver",
        "publisher",
        "file_bytes",
        "file_missing",
        "unselected",
        "stale_revision",
        "separation",
    ],
)
def test_F3_PUB_001_revalidate_every_publication_precondition(case, settings, tmp_path):
    world = document_world(settings, tmp_path)
    draft = approved(world)
    item = DocumentFile.objects.get(draft=draft)
    expected = 2
    if case == "edit":
        services.edit_draft(
            world.editor,
            draft.id,
            expected_revision=2,
            payload=payload(title="Revisión modificada", file_ids=[str(item.id)]),
        )
        expected = 3
    elif case in {"policy", "category"}:
        configuration = deepcopy(DEFAULT_POLICY)
        if case == "policy":
            configuration["text_search"] = False
        services.configure_category(
            world.custodian,
            identifier=world.category.id,
            code="RULES",
            name="Reglamentos sintéticos",
            configuration=configuration,
            active=case != "category",
        )
    elif case in {"approver", "publisher"}:
        RoleAssignment.objects.filter(
            membership_id=getattr(world, case + "_membership").id
            if case == "publisher"
            else world.supervisor_membership.id,
            role__code="PUBLISHER" if case == "publisher" else "DOCUMENT_APPROVER",
        ).update(is_active=False)
    elif case == "file_bytes":
        files.file_path(item.id).write_bytes(b"corrupt synthetic cipher")
    elif case == "file_missing":
        # Retain the fixture under a new name; never delete evidence.
        files.file_path(item.id).rename(files.file_path(item.id).with_suffix(".retained"))
    elif case == "unselected":
        services.edit_draft(world.editor, draft.id, expected_revision=2, payload=payload())
        expected = 3
    elif case == "stale_revision":
        expected = 1
    else:
        assign_initial_roles(world.supervisor_membership, ["PUBLISHER"])
    actor = world.approver if case == "separation" else world.publisher
    with pytest.raises((ValidationError, PermissionDenied)):
        services.publish(actor, draft.id, expected_revision=expected)
    assert DocumentVersion.objects.filter(institution=world.institution).count() == 0
    item.refresh_from_db()
    assert item.consumed_at is None


def test_F3_PUB_002_approval_separation_and_withdrawal(settings, tmp_path):
    world = document_world(settings, tmp_path)
    draft = prepared_draft(world)
    assign_initial_roles(world.manager_membership, ["DOCUMENT_APPROVER"])
    services.review_action(world.editor, draft.id, "submit", expected_revision=2)
    with pytest.raises(PermissionDenied):
        services.review_action(world.editor, draft.id, "approve", expected_revision=2)
    services.review_action(world.editor, draft.id, "withdraw", expected_revision=2)
    with pytest.raises(ValidationError):
        services.review_action(world.approver, draft.id, "approve", expected_revision=2)
    services.review_action(world.editor, draft.id, "submit", expected_revision=2)
    services.review_action(
        world.approver, draft.id, "reject", expected_revision=2, reason="Corrección sintética"
    )
    services.review_action(
        world.editor, draft.id, "discard", expected_revision=2, reason="Descartado sintético"
    )
    with pytest.raises(ValidationError):
        services.edit_draft(world.editor, draft.id, expected_revision=2, payload=payload())
    assert files.file_path(DocumentFile.objects.get(draft=draft).id).exists()


def test_F3_VERSION_001_future_replacement_no_revoked_fallback(settings, tmp_path, monkeypatch):
    world = document_world(settings, tmp_path)
    first = published_version(world)
    future = timezone.now() + timedelta(seconds=40)
    second = published_version(world, document_id=first.document_id, valid_from=future.isoformat())
    assert list(queries.visible_versions(world.owner)) == [first]
    monkeypatch.setattr(timezone, "now", lambda: future)
    assert list(queries.visible_versions(world.owner)) == [second]
    assert queries.state(first) == "SUPERSEDED"
    services.revoke_or_restrict(
        world.custodian, second.id, restriction=False, reason="Revocación sintética"
    )
    assert not queries.visible_versions(world.owner).exists()
    assert set(queries.visible_versions(world.custodian, history=True)) == {first, second}
    with pytest.raises(ValidationError):
        services.revoke_or_restrict(
            world.custodian, second.id, restriction=False, reason="Repetición"
        )


def test_F3_VERSION_002_expiration_and_new_version_pending(settings, tmp_path, monkeypatch):
    world = document_world(settings, tmp_path)
    first = published_version(world)
    reading.deliver(world.owner, first.id, first.files.get().file_id, download=True)
    reading.acknowledge(world.owner, first.id, confirmed=True)
    end = timezone.now() + timedelta(seconds=45)
    second = published_version(world, document_id=first.document_id, valid_until=end.isoformat())
    assert reading.pending_versions(world.owner) == [second]
    assert first.acknowledgements.count() == 1
    monkeypatch.setattr(timezone, "now", lambda: end)
    assert queries.state(second) == "EXPIRED" and reading.pending_versions(world.owner) == []


def test_F3_VERSION_003_prepared_from_same_base_cannot_overwrite_successor(settings, tmp_path):
    world = document_world(settings, tmp_path)
    first = published_version(world)
    second, competing = (
        approved(world, document_id=first.document_id),
        approved(world, document_id=first.document_id),
    )
    services.publish(world.publisher, second.id, expected_revision=2)
    with pytest.raises(ValidationError):
        services.publish(world.publisher, competing.id, expected_revision=2)
    assert first.document.versions.count() == 2


@pytest.mark.parametrize("case", ["dry", "apply", "cancel", "policy_changed", "actor_revoked"])
def test_F3_SCHEDULE_001_explicit_execution_revalidation_and_idempotency(
    case, settings, tmp_path, monkeypatch
):
    world = document_world(settings, tmp_path)
    draft = approved(world)
    at = timezone.now() + timedelta(seconds=30)
    services.schedule(world.publisher, draft.id, expected_revision=2, at=at)
    assert scheduled.publish_due(apply=False) == []
    if case == "cancel":
        services.cancel_schedule(
            world.publisher, draft.id, expected_revision=2, reason="Cancelación sintética"
        )
    elif case == "policy_changed":
        configuration = deepcopy(DEFAULT_POLICY)
        configuration["text_search"] = False
        services.configure_category(
            world.custodian,
            identifier=world.category.id,
            code="RULES",
            name="Reglamento sintético",
            configuration=configuration,
        )
    elif case == "actor_revoked":
        RoleAssignment.objects.filter(
            membership=world.publisher_membership, role__code="PUBLISHER"
        ).update(is_active=False)
    monkeypatch.setattr(timezone, "now", lambda: at)
    rows = scheduled.publish_due(apply=case != "dry", confirmed=True)
    if case == "apply":
        assert (
            rows[0]["applied"]
            and DocumentVersion.objects.filter(institution=world.institution).get().published_at
            == at
        )
        assert scheduled.publish_due(apply=True, confirmed=True) == []
    elif case == "cancel":
        assert rows == []
    else:
        assert (
            not rows[0]["applied"]
            and not DocumentVersion.objects.filter(institution=world.institution).exists()
        )
        assert rows[0]["status"] == ("PASS" if case == "dry" else "BLOCKED")


@pytest.mark.parametrize(
    "table",
    [
        "documents_documentversion",
        "documents_documentapproval",
        "documents_documentdraftrevision",
        "documents_documentaudience",
        "documents_documentreadingrequirement",
        "documents_documentlifecycleevent",
        "file_security_filescanresult",
    ],
)
def test_F3_DB_001_published_facts_reject_direct_mutation(table, settings, tmp_path):
    world = document_world(settings, tmp_path)
    published_version(world)
    for statement in (
        f"UPDATE {table} SET updated_at=clock_timestamp()",
        f"DELETE FROM {table}",
        f"TRUNCATE {table} CASCADE",
    ):
        with pytest.raises(DatabaseError), transaction.atomic(), connection.cursor() as cursor:
            cursor.execute(statement)


def test_F3_ATOMIC_001_audit_failure_rolls_back_publication(settings, tmp_path, monkeypatch):
    world = document_world(settings, tmp_path)
    draft = approved(world)
    original = services.event

    def fail(context, kind, entity, **kwargs):
        if kind == "published":
            raise RuntimeError("Synthetic audit failure")
        return original(context, kind, entity, **kwargs)

    monkeypatch.setattr(services, "event", fail)
    with pytest.raises(RuntimeError):
        services.publish(world.publisher, draft.id, expected_revision=2)
    assert not DocumentVersion.objects.filter(institution=world.institution).exists()
    assert not DocumentFile.objects.filter(
        institution=world.institution, consumed_at__isnull=False
    ).exists()
    assert (
        not AuditEvent.objects.filter(institution_id=world.institution.id)
        .filter(event_type="document.published")
        .exists()
    )


def test_F3_FILE_004_retained_rejection_and_orphan_reconciliation(settings, tmp_path, monkeypatch):
    world = document_world(settings, tmp_path)
    draft = services.create_draft(world.editor, category_id=world.category.id, payload=payload())
    settings.DOCUMENTS_SYNTHETIC_FILES = False
    item = files.stage_file(
        world.editor, draft.id, expected_revision=1, name="synthetic.pdf", content=pdf_content()
    )
    assert item.validation_state == "REJECTED" and item.scan.result == "UNAVAILABLE"
    assert str(item.id) in files.reconcile()["rejected"]
    settings.DOCUMENTS_SYNTHETIC_FILES = True
    monkeypatch.setattr(
        files,
        "event",
        lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("Synthetic audit failure")),
    )
    with pytest.raises(RuntimeError):
        files.stage_file(
            world.editor, draft.id, expected_revision=1, name="synthetic.pdf", content=pdf_content()
        )
    result = files.reconcile()
    assert len(result["orphan_files"]) == 1 and result["deleted"] == 0


@pytest.mark.parametrize("tracking,ack", [(False, False), (True, False), (True, True)])
def test_F3_READ_001_independent_controls_and_identity(tracking, ack, settings, tmp_path):
    world = document_world(settings, tmp_path)
    version = published_version(world, track=tracking, acknowledge=ack)
    reading.deliver(world.owner, version.id, version.files.get().file_id, download=True)
    assert version.access_events.count() == int(tracking)
    with pytest.raises(ValidationError):
        reading.acknowledge(world.owner, version.id, confirmed=False)
    if ack:
        reading.acknowledge(world.owner, version.id, confirmed=True)
        with pytest.raises(ValidationError):
            reading.acknowledge(world.other, version.id, confirmed=True)
    else:
        with pytest.raises(ValidationError):
            reading.acknowledge(world.owner, version.id, confirmed=True)


def test_F3_SEARCH_001_restriction_and_technical_denial_apply_without_rebuild(settings, tmp_path):
    world = document_world(settings, tmp_path)
    version = published_version(world, title="Reglamento extraordinario acentuación")
    assert search.search(world.owner, "acentuacion")["count"] == 1
    services.revoke_or_restrict(
        world.custodian, version.id, restriction=True, reason="Restricción sintética"
    )
    assert search.search(world.owner, "acentuacion")["count"] == 0
    assert search.search(world.custodian, "acentuacion", history=True)["count"] == 0
    with pytest.raises(PermissionDenied):
        search.search(world.technical, "acentuacion")


@pytest.mark.parametrize("nominal", [False, True])
def test_F3_EXPORT_001_typed_sheets_no_formula_injection_and_distinct_counts(
    nominal, settings, tmp_path
):
    world = document_world(settings, tmp_path)
    version = published_version(world, title="=1+1")
    reading.deliver(world.owner, version.id, version.files.get().file_id, download=False)
    reading.deliver(world.owner, version.id, version.files.get().file_id, download=True)
    reading.acknowledge(world.owner, version.id, confirmed=True)
    result = reading.metrics(world.approver, version.id)
    assert result["access_events"] == 2 and result["acknowledged_current_users"] == 1
    content = workbooks.export(world.approver, {"version": str(version.id)}, nominal=nominal)
    workbook = load_workbook(io.BytesIO(content))
    assert workbook.sheetnames == [
        "Resumen",
        "Usuarios y confirmaciones",
        "Consultas y descargas",
        "Relaciones inmobiliarias",
        "Parámetros",
    ]
    assert workbook["Resumen"]["E2"].value == "=1+1" and workbook["Resumen"]["E2"].data_type == "s"
    assert workbook["Consultas y descargas"].max_row == (4 if nominal else 1)
    for item in workbook:
        assert item.freeze_panes and item.auto_filter.ref
    with pytest.raises(PermissionDenied):
        workbooks.export(world.owner, {}, nominal=nominal)


def test_F3_TENANT_001_foreign_ids_do_not_authorize(settings, tmp_path):
    world = document_world(settings, tmp_path)
    version = published_version(world)
    context = world.owner
    from dataclasses import replace

    forged = replace(context, institution_id=uuid4())
    with pytest.raises(PermissionDenied):
        queries.require_version(forged, version.id)
    with pytest.raises(PermissionDenied):
        services.require_draft(context, version.revision.draft_id, "document.manage_drafts")
    assert DocumentCategoryPolicy.objects.filter(institution=world.institution).count() == 1
    assert DocumentApproval.objects.filter(institution=world.institution).count() == 1
    assert DocumentDraft.objects.filter(institution=world.institution).count() == 1
    assert User.objects.filter(memberships__institution=world.institution).count() == 9
