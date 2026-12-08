import json

import pytest
from apps.documents.models import DocumentAccessEvent, DocumentAcknowledgement
from django.test import Client

from tests.document_helpers import document_world, published_version
from tests.test_identity_real_estate import bind_client

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("surface", ["portal", "api"])
def test_F3_WEB_001_metadata_never_records_reading(surface, settings, tmp_path):
    world = document_world(settings, tmp_path)
    version = published_version(world)
    client = Client()
    bind_client(client, world.owner)
    prefix = "/portal/documents/" if surface == "portal" else "/api/v1/documents/"
    for path in [prefix, prefix + str(version.id) + "/", prefix + "pending/"]:
        response = client.get(path)
        assert response.status_code == 200, response.content[:300]
        assert "no-store" in response["Cache-Control"]
    assert (
        DocumentAccessEvent.objects.filter(institution=world.institution).count()
        == DocumentAcknowledgement.objects.filter(institution=world.institution).count()
        == 0
    )
    bind_client(client, world.technical)
    assert client.get(prefix).status_code == 403


def test_F3_API_002_closed_inputs_and_post_only_delivery(settings, tmp_path):
    world = document_world(settings, tmp_path)
    version = published_version(world)
    client = Client()
    bind_client(client, world.owner)
    base = f"/api/v1/documents/{version.id}/"
    file_id = version.files.get().file_id
    content = base + f"files/{file_id}/"
    assert client.get(content).status_code == 405
    assert client.head(content).status_code == 405
    assert (
        client.post(
            content,
            json.dumps({"download": True, "actor_id": str(world.other.actor_id)}),
            content_type="application/json",
        ).status_code
        == 400
    )
    response = client.post(content, json.dumps({"download": True}), content_type="application/json")
    assert response.status_code == 200 and response.content.startswith(b"%PDF-")
    assert (
        client.post(
            base + "acknowledge/", json.dumps({"confirmed": True}), content_type="application/json"
        ).status_code
        == 200
    )
    assert DocumentAcknowledgement.objects.filter(institution=world.institution).count() == 1
    assert (
        client.post(
            base + "acknowledge/",
            json.dumps({"confirmed": "true"}),
            content_type="application/json",
        ).status_code
        == 400
    )


def test_F3_WEB_003_manager_pages_render_without_leaking_to_owner(settings, tmp_path):
    world = document_world(settings, tmp_path)
    client = Client()
    bind_client(client, world.editor)
    assert client.get("/portal/documents/drafts/new/").status_code == 200
    assert client.get("/portal/documents/drafts/").status_code == 200
    bind_client(client, world.custodian)
    assert client.get("/portal/documents/categories/").status_code == 200
    bind_client(client, world.owner)
    assert client.get("/portal/documents/drafts/").status_code == 403
    assert client.get("/portal/documents/categories/").status_code == 403
