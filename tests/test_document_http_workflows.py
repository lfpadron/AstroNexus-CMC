"""Actual HTTP forms and API transitions through the shared permission boundary."""

import io
import json
from datetime import timedelta

import pytest
from apps.documents import services
from apps.documents.models import DocumentDraft, DocumentFile, DocumentVersion
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client
from django.utils import timezone

from tests.document_helpers import (
    document_world,
    payload,
    pdf_content,
    prepared_draft,
    published_version,
)
from tests.test_identity_real_estate import bind_client

pytestmark = pytest.mark.django_db


def test_F3_API_010_publication_workflow_exact_review_then_read(settings, tmp_path):
    world = document_world(settings, tmp_path)
    client = Client()
    bind_client(client, world.editor)
    base = "/api/v1/documents/"

    def post(path, value, expected=200):
        response = client.post(base + path, json.dumps(value), content_type="application/json")
        assert response.status_code == expected, response.content[:400]
        return response.json()

    draft = post("drafts/", {"category_id": str(world.category.id), "payload": payload()}, 201)
    url = "drafts/" + draft["id"] + "/"
    result = client.post(
        base + url + "files/",
        {
            "expected_revision": "1",
            "file": SimpleUploadedFile(
                "synthetic.pdf", pdf_content(), content_type="application/pdf"
            ),
        },
    )
    assert result.status_code == 201, result.content[:400]
    file_id = result.json()["id"]
    post(url, {"expected_revision": 1, "payload": payload(file_ids=[file_id])})
    assert client.get(base + url + "audience/").json()["current_users"] == 8
    post(url + "actions/submit/", {"expected_revision": 2, "confirmed": True})
    bind_client(client, world.approver)
    preview = client.post(
        base + url + f"files/{file_id}/preview/",
        json.dumps({"expected_revision": 2}),
        content_type="application/json",
    )
    assert preview.status_code == 200 and preview.content == pdf_content()
    post(url + "actions/approve/", {"expected_revision": 2, "confirmed": True})
    bind_client(client, world.publisher)
    version = post(url + "actions/publish/", {"expected_revision": 2, "confirmed": True}, 201)
    bind_client(client, world.approver)
    metrics = client.get(base + version["id"] + "/metrics/")
    assert metrics.status_code == 200 and metrics.json()["access_events"] == 0
    exported = client.post(
        base + "export/",
        json.dumps({"confirmed": True, "nominal": True, "filters": {"version": version["id"]}}),
        content_type="application/json",
    )
    assert exported.status_code == 200 and exported.content.startswith(b"PK")
    bind_client(client, world.custodian)
    assert client.get(base + "categories/", {"page": 1, "limit": 1}).status_code == 200
    post(
        version["id"] + "/measures/restrict/",
        {"confirmed": True, "reason": "Restricción por prueba"},
    )
    bind_client(client, world.owner)
    assert client.get(base + version["id"] + "/").status_code == 403


def test_F3_WEB_010_document_preparation_approval_publication_and_confirmation(settings, tmp_path):
    world = document_world(settings, tmp_path)
    client = Client()
    bind_client(client, world.editor)
    base = "/portal/documents/"
    data = {
        "title": "Reglamento por formulario",
        "description": "Caso sintético",
        "category": str(world.category.id),
        "series": "GENERAL",
        "expected_revision": "0",
        "track": "on",
        "acknowledge": "on",
        "audience-TOTAL_FORMS": "1",
        "audience-INITIAL_FORMS": "0",
        "audience-MIN_NUM_FORMS": "0",
        "audience-MAX_NUM_FORMS": "20",
        "audience-0-institution": "on",
    }
    response = client.post(base + "drafts/new/", data)
    assert response.status_code == 302, response.context["form"].errors
    draft = DocumentDraft.objects.get(institution=world.institution)
    url = f"drafts/{draft.id}/"
    for suffix in ("", "edit/", "upload/", "audience/"):
        assert client.get(base + url + suffix).status_code == 200
    assert (
        client.post(
            base + url + "upload/",
            {
                "expected_revision": "1",
                "file": SimpleUploadedFile(
                    "review.pdf", pdf_content(), content_type="application/pdf"
                ),
            },
        ).status_code
        == 302
    )
    item = DocumentFile.objects.get(draft=draft)
    data.update(expected_revision="1", file_ids=[str(item.id)])
    data["audience-INITIAL_FORMS"] = "1"
    response = client.post(base + url + "edit/", data)
    assert response.status_code == 302, response.context["form"].errors
    assert (
        client.post(
            base + url + "actions/submit/", {"expected_revision": "2", "confirm": "on"}
        ).status_code
        == 302
    )
    bind_client(client, world.approver)
    assert client.get(base + url).status_code == 200
    preview = client.post(base + url + f"files/{item.id}/preview/", {"expected_revision": "2"})
    assert preview.status_code == 200 and preview.content == pdf_content()
    assert (
        client.post(
            base + url + "actions/approve/", {"expected_revision": "2", "confirm": "on"}
        ).status_code
        == 302
    )
    bind_client(client, world.publisher)
    response = client.post(
        base + url + "actions/publish/", {"expected_revision": "2", "confirm": "on"}
    )
    assert response.status_code == 302 and response["Location"] == base + url
    version = DocumentVersion.objects.get(institution=world.institution)
    bind_client(client, world.owner)
    assert client.get(base + f"{version.id}/acknowledge/").status_code == 200
    delivered = client.post(base + f"{version.id}/files/{item.id}/open/")
    assert delivered.status_code == 200 and delivered.content == pdf_content()
    assert client.post(base + f"{version.id}/acknowledge/", {"confirmed": "on"}).status_code == 302
    bind_client(client, world.editor)
    assert client.post(base + f"{version.id}/new-version/", {"confirm": "on"}).status_code == 302
    assert version.document.drafts.count() == 2
    bind_client(client, world.custodian)
    assert client.get(base + f"{version.id}/measure/revoke/").status_code == 200
    assert (
        client.post(
            base + f"{version.id}/measure/revoke/",
            {"confirm": "on", "reason": "Revocación de prueba"},
        ).status_code
        == 302
    )


def test_F3_OPS_001_explicit_commands_rebuild_and_reconcile(settings, tmp_path):
    world = document_world(settings, tmp_path)
    version = published_version(world)
    out = io.StringIO()
    options = {
        "institution": world.institution.id,
        "actor": world.custodian.actor_id,
        "document_version": version.id,
        "stdout": out,
    }
    call_command("rebuild_document_search", **options)
    call_command("rebuild_document_search", **options, apply=True, confirm=True)
    with pytest.raises(CommandError):
        call_command("rebuild_document_search", **options, apply=True)
    with pytest.raises(CommandError):
        call_command(
            "rebuild_document_search",
            institution=world.institution.id,
            actor=world.technical.actor_id,
            stdout=out,
        )
    call_command("reconcile_document_storage", stdout=out)
    call_command("publish_scheduled_documents", stdout=out)
    assert version.search_projection.source_hash


@pytest.mark.parametrize("action", ["withdraw", "reject", "discard", "schedule", "cancel-schedule"])
def test_F3_API_011_review_and_schedule_contracts(action, settings, tmp_path):
    world = document_world(settings, tmp_path)
    draft = prepared_draft(world)
    if action != "discard":
        services.review_action(world.editor, draft.id, "submit", expected_revision=2)
    if action in {"schedule", "cancel-schedule"}:
        services.review_action(world.approver, draft.id, "approve", expected_revision=2)
    if action == "cancel-schedule":
        services.schedule(
            world.publisher, draft.id, expected_revision=2, at=timezone.now() + timedelta(hours=1)
        )
    client = Client()
    actor = (
        world.approver
        if action == "reject"
        else world.publisher
        if action in {"schedule", "cancel-schedule"}
        else world.editor
    )
    bind_client(client, actor)
    data = {"expected_revision": 2, "confirmed": True}
    if action in {"reject", "discard", "cancel-schedule"}:
        data["reason"] = "Acción sintética explícita"
    if action == "schedule":
        data["at"] = (timezone.now() + timedelta(hours=1)).isoformat()
    response = client.post(
        f"/api/v1/documents/drafts/{draft.id}/actions/{action}/",
        json.dumps(data),
        content_type="application/json",
    )
    assert response.status_code == 200, response.content[:400]
