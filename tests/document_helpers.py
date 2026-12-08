"""Synthetic document actors and exact allowlisted bytes, distinct from real engine tests."""

import hashlib
import io
from copy import deepcopy

from apps.documents.files import stage_file
from apps.documents.services import (
    configure_category,
    create_draft,
    edit_draft,
    publish,
    review_action,
)
from apps.documents.validation import DEFAULT_POLICY
from apps.identity.provisioning import assign_initial_roles
from cryptography.fernet import Fernet
from pypdf import PdfWriter

from tests.ticket_helpers import ticket_world


def pdf_content():
    stream = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    writer.write(stream)
    return stream.getvalue()


def document_world(settings, tmp_path):
    world = ticket_world()
    assign_initial_roles(world.coordinator_membership, ["DOCUMENT_CUSTODIAN"])
    assign_initial_roles(world.supervisor_membership, ["DOCUMENT_APPROVER", "DOCUMENT_SUPERVISOR"])
    assign_initial_roles(world.manager_membership, ["DOCUMENT_EDITOR"])
    world.custodian, world.approver, world.editor = (
        world.coordinator,
        world.supervisor,
        world.manager,
    )
    settings.IDENTITY_PRIVATE_ROOT = tmp_path / "private"
    settings.IDENTITY_KEY_FILE = tmp_path / "keys" / "primary.key"
    settings.IDENTITY_ENCRYPTION_KEYS = Fernet.generate_key().decode("ascii")
    settings.DOCUMENTS_SYNTHETIC_FILES = True
    settings.DOCUMENTS_SYNTHETIC_HASHES = (hashlib.sha256(pdf_content()).hexdigest(),)
    settings.FILE_SCAN_TRANSPORT = "disabled"
    world.category = configure_category(
        world.custodian,
        code="RULES",
        name="Reglamentos sintéticos",
        configuration=deepcopy(DEFAULT_POLICY),
    )
    return world


def payload(**changes):
    result = {
        "title": "Reglamento sintético",
        "description": "Prueba controlada",
        "document_date": None,
        "valid_from": None,
        "valid_until": None,
        "audience": [{"institution": True}],
        "track": True,
        "acknowledge": True,
        "file_ids": [],
    }
    result.update(changes)
    return result


def prepared_draft(world, *, document_id=None, **changes):
    draft = create_draft(
        world.editor,
        category_id=world.category.id,
        payload=payload(**changes),
        document_id=document_id,
    )
    item = stage_file(
        world.editor,
        draft.id,
        expected_revision=1,
        name="reglamento-sintetico.pdf",
        content=pdf_content(),
    )
    assert item.validation_state == "ACCEPTED", item.diagnostic
    draft = edit_draft(
        world.editor,
        draft.id,
        expected_revision=1,
        payload=payload(file_ids=[str(item.id)], **changes),
    )
    return draft


def published_version(world, **changes):
    draft = prepared_draft(world, **changes)
    review_action(world.editor, draft.id, "submit", expected_revision=2)
    review_action(world.approver, draft.id, "approve", expected_revision=2)
    return publish(world.publisher, draft.id, expected_revision=2)
