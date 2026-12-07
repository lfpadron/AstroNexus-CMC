import hashlib
import io
from pathlib import Path
from typing import Any

import pytest
from apps.tickets import attachments, services
from apps.tickets.file_validation import validate_file
from apps.tickets.models import StagedAttachment, TicketAttachment
from cryptography.fernet import Fernet
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError, transaction
from PIL import Image
from pypdf import PdfWriter

from tests.ticket_helpers import new_ticket, ticket_world

pytestmark = pytest.mark.django_db


def synthetic_image(kind: str = "PNG") -> bytes:
    stream = io.BytesIO()
    Image.new("RGB", (20, 16), "#316479").save(stream, format=kind)
    return stream.getvalue()


def synthetic_pdf(*, active: bool = False, encrypted: bool = False) -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=240, height=240)
    if active:
        writer.add_js("app.alert('synthetic');")
    if encrypted:
        writer.encrypt("synthetic-only")
    stream = io.BytesIO()
    writer.write(stream)
    return stream.getvalue()


@pytest.fixture
def upload_world(settings: Any, tmp_path: Path):
    settings.IDENTITY_ENCRYPTION_KEYS = Fernet.generate_key().decode("ascii")
    settings.IDENTITY_PRIVATE_ROOT = tmp_path / "private"
    settings.TICKETS_SYNTHETIC_UPLOADS = True
    settings.TICKETS_SYNTHETIC_HASHES = [hashlib.sha256(synthetic_image()).hexdigest()]
    return ticket_world()


def test_FILE_001_encrypted_stage_single_use_private_download(upload_world):
    world = upload_world
    ticket = new_ticket(world)
    content = synthetic_image()
    staged = attachments.stage_files(
        world.owner,
        ticket.id,
        [("evidencia.png", content, "image/png")],
        visibility="REQUESTER_VISIBLE",
    )
    assert attachments.file_path(staged[0].id, "original").read_bytes() != content
    assert not TicketAttachment.objects.filter(ticket=ticket).exists()
    log = attachments.publish_files(
        world.owner, ticket.id, [staged[0].id], caption="Evidencia sintética"
    )
    published = TicketAttachment.objects.get(entry=log)
    downloaded, media, name = attachments.download(world.owner, ticket.id, published.id)
    assert media == "image/png" and name == "evidencia.png"
    assert hashlib.sha256(downloaded).hexdigest() == staged[0].sanitized_hash
    with pytest.raises(ValidationError):
        attachments.publish_files(world.owner, ticket.id, [staged[0].id], caption="Repetición")
    with pytest.raises(PermissionDenied):
        attachments.download(world.other, ticket.id, published.id)
    assert attachments.reconcile()["missing"] == []


def test_FILE_002_internal_evidence_and_restriction_never_delete(upload_world):
    world = upload_world
    ticket = new_ticket(world)
    services.assign_ticket(world.staff, ticket.id)
    upload = attachments.stage_files(
        world.staff,
        ticket.id,
        [("interno.png", synthetic_image(), "image/png")],
        visibility="INTERNAL",
    )[0]
    log = attachments.publish_files(
        world.staff, ticket.id, [upload.id], caption="Nota interna sintética"
    )
    published = TicketAttachment.objects.get(entry=log)
    with pytest.raises(PermissionDenied):
        attachments.download(world.owner, ticket.id, published.id)
    assert attachments.download(world.manager, ticket.id, published.id)[1] == "image/png"
    services.resolve(world.manager, ticket.id, solution="Solución sintética")
    services.accept(world.owner, ticket.id)
    attachments.restrict(
        world.coordinator, ticket.id, published.id, reason="Restricción administrativa sintética"
    )
    with pytest.raises(PermissionDenied):
        attachments.download(world.manager, ticket.id, published.id)
    assert attachments.file_path(upload.id, "original").exists()
    with pytest.raises(DatabaseError), transaction.atomic():
        TicketAttachment.objects.filter(id=published.id).update(restriction_reason="Reescritura")


def test_FILE_003_unavailable_scanner_fails_closed(settings: Any):
    settings.TICKETS_SYNTHETIC_UPLOADS = False
    with pytest.raises(ValidationError, match="antimalware"):
        validate_file("real.png", synthetic_image(), "image/png")


@pytest.mark.parametrize("kind", ["JPEG", "PNG", "WEBP", "PDF"])
def test_FILE_004_valid_controlled_formats(settings: Any, kind: str):
    content = synthetic_pdf() if kind == "PDF" else synthetic_image(kind)
    settings.TICKETS_SYNTHETIC_UPLOADS = True
    settings.TICKETS_SYNTHETIC_HASHES = [hashlib.sha256(content).hexdigest()]
    item = validate_file(
        "sintetico." + {"JPEG": "jpg", "PNG": "png", "WEBP": "webp", "PDF": "pdf"}[kind], content
    )
    assert item.validation_state == "SYNTHETIC_ONLY" and len(item.sanitized) > 0


@pytest.mark.parametrize(
    "case",
    [
        "active_pdf",
        "encrypted_pdf",
        "svg",
        "html",
        "empty",
        "big",
        "trailing_png",
        "trailing_pdf",
        "mismatch",
        "mime",
        "path",
        "control",
        "unlisted",
    ],
)
def test_FILE_005_malformed_or_unapproved_content_is_rejected(settings: Any, case: str):
    settings.TICKETS_SYNTHETIC_UPLOADS = True
    content, name, media = synthetic_image(), "foto.png", "image/png"
    if case in {"active_pdf", "encrypted_pdf", "trailing_pdf"}:
        content = synthetic_pdf(active=case == "active_pdf", encrypted=case == "encrypted_pdf")
        name, media = "archivo.pdf", "application/pdf"
    if case == "svg":
        content = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
    if case == "html":
        content = b"<html><script>synthetic()</script></html>"
    if case == "empty":
        content = b""
    if case == "big":
        content = b"0" * (10 * 1024 * 1024 + 1)
    if case.startswith("trailing"):
        content += b"<script>synthetic()</script>"
    if case == "mismatch":
        name = "imagen.pdf"
    if case == "mime":
        media = "text/html"
    if case == "path":
        name = "../foto.png"
    if case == "control":
        name = "foto\r.png"
    settings.TICKETS_SYNTHETIC_HASHES = (
        [] if case == "unlisted" else [hashlib.sha256(content).hexdigest()]
    )
    with pytest.raises(ValidationError):
        validate_file(name, content, media)


def test_FILE_006_failure_before_commit_retains_orphans(upload_world, monkeypatch: Any):
    world = upload_world
    ticket = new_ticket(world)

    def fail(*args: Any, **kwargs: Any) -> None:
        raise OSError("synthetic failure before database commit")

    monkeypatch.setattr(attachments, "event", fail)
    with pytest.raises(OSError):
        attachments.stage_files(
            world.owner,
            ticket.id,
            [("foto.png", synthetic_image(), "image/png")],
            visibility="REQUESTER_VISIBLE",
        )
    assert StagedAttachment.objects.count() == 0
    inventory = attachments.reconcile()
    assert len(inventory["orphan_files"]) == 2 and inventory["deleted"] == 0


def test_FILE_007_failure_after_commit_has_one_publication(upload_world):
    world = upload_world
    ticket = new_ticket(world)
    staged = attachments.stage_files(
        world.owner,
        ticket.id,
        [("foto.png", synthetic_image(), "image/png")],
        visibility="REQUESTER_VISIBLE",
    )[0]
    # A response failure after the command returns does not undo its logical publication.
    with pytest.raises(OSError):
        attachments.publish_files(
            world.owner, ticket.id, [staged.id], caption="Prueba de publicación"
        )
        raise OSError("synthetic response failure")
    assert TicketAttachment.objects.filter(ticket=ticket).count() == 1
    with pytest.raises(ValidationError):
        attachments.publish_files(world.owner, ticket.id, [staged.id], caption="Reenvío")
    item = TicketAttachment.objects.get(ticket=ticket)
    assert attachments.download(world.owner, ticket.id, item.id)[0]


def test_FILE_008_missing_corrupt_and_limits(upload_world, settings: Any):
    world = upload_world
    ticket = new_ticket(world)
    files = [("foto.png", synthetic_image(), "image/png")]
    with pytest.raises(ValidationError):
        attachments.stage_files(world.owner, ticket.id, files * 6, visibility="REQUESTER_VISIBLE")
    staged = attachments.stage_files(world.owner, ticket.id, files, visibility="REQUESTER_VISIBLE")[
        0
    ]
    # Corrupt only the private temporary test fixture, preserving repository evidence.
    attachments.file_path(staged.id, "sanitized").write_bytes(b"corrupt synthetic fixture")
    with pytest.raises(ValidationError):
        attachments.publish_files(world.owner, ticket.id, [staged.id], caption="Debe fallar")
    assert attachments.reconcile()["corrupt"] == [f"{staged.id}:sanitized"]
