"""Encrypted quarantine retained before commit, exact-byte scan and single-use publication."""

import hashlib
from datetime import timedelta
from pathlib import Path, PurePath
from typing import Any
from uuid import UUID, uuid4

from cryptography.fernet import InvalidToken
from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.audit.service import record_event
from apps.file_security.models import FileScanResult
from apps.file_security.scanner import (
    ScanObservation,
    Verdict,
    observation_from_record,
    persist,
    require_clean,
    scan_bytes,
)
from apps.identity.authorization import AccessContext, identity_transaction
from apps.identity.crypto import cipher
from apps.identity.local_files import private_directory, private_write

from .audit import event
from .models import DocumentDraftRevision, DocumentFile
from .parsing import parse_file
from .services import DocumentConflict, current_revision, draft_transaction, require_draft


def storage_root() -> Path:
    path = Path(settings.IDENTITY_PRIVATE_ROOT) / "document-evidence"
    if path.is_symlink():
        raise ValidationError("El almacenamiento privado no admite enlaces simbólicos.")
    if not path.exists():
        private_directory(path)
    return path.resolve()


def file_path(identifier: UUID) -> Path:
    root = storage_root()
    path = root / f"{UUID(str(identifier))}.original.enc"
    if path.is_symlink() or path.resolve().parent != root:
        raise ValidationError("El archivo está fuera del almacenamiento privado.")
    return path


def read_payload(item: DocumentFile) -> bytes:
    try:
        content = cipher().decrypt(file_path(item.id).read_bytes())
    except (OSError, InvalidToken) as exc:
        raise ValidationError("El archivo privado no está disponible o está dañado.") from exc
    if len(content) != item.byte_count or hashlib.sha256(content).hexdigest() != item.content_hash:
        raise ValidationError("El archivo no corresponde a los bytes registrados.")
    return content


def latest_scan(item: DocumentFile) -> FileScanResult:
    """The newest observation wins, including failures; never fall back to an older CLEAN."""
    return (
        FileScanResult.objects.filter(
            institution_id=item.institution_id,
            content_hash=item.content_hash,
            byte_count=item.byte_count,
        )
        .order_by("-scanned_at", "-created_at", "-id")
        .first()
        or item.scan
    )


def record_observation(context: AccessContext, observation: ScanObservation) -> FileScanResult:
    """Retain an authorized scan attempt even if later storage or authorization fails."""
    with identity_transaction(
        user_ids=[context.actor_id], institution_ids=[context.institution_id]
    ):
        scan = persist(
            observation, institution_id=context.institution_id, actor_id=context.actor_id
        )
        record_event(
            "file.scan_completed",
            entity_type="filescanresult",
            entity_id=scan.id,
            actor_id=context.actor_id,
            institution_id=context.institution_id,
            correlation_id=context.correlation_id,
            channel=context.channel,
            metadata={"file_hash": scan.content_hash},
        )
        return scan


def rescan_file(
    context: AccessContext, draft_id: UUID, file_id: UUID, *, expected_revision: int
) -> FileScanResult:
    """Append a scan of accepted bytes without rewriting a revision or approval."""
    require_draft(context, draft_id, "document.edit")
    item = DocumentFile.objects.filter(
        id=file_id,
        draft_id=draft_id,
        institution_id=context.institution_id,
        validation_state="ACCEPTED",
    ).first()
    if item is None:
        raise ValidationError("Seleccione un archivo aceptado de este borrador.")
    content = read_payload(item)
    observation = scan_bytes(content, allow_synthetic=True)
    scan = record_observation(context, observation)
    with draft_transaction(context, draft_id, "document.edit", expected_revision):
        if read_payload(item) != content:
            raise DocumentConflict("Los bytes cambiaron durante la verificación.")
        return scan


def preview_file(
    context: AccessContext, draft_id: UUID, file_id: UUID, *, expected_revision: int
) -> tuple[bytes, str, str]:
    draft, _ = require_draft(context, draft_id, "document.manage_drafts")
    if draft.state in {"PUBLISHED", "DISCARDED"}:
        raise ValidationError(
            "La consulta de revisión terminó; use el acceso documental autorizado."
        )
    item = DocumentFile.objects.filter(
        id=file_id, draft=draft, institution_id=context.institution_id, validation_state="ACCEPTED"
    ).first()
    if item is None:
        raise ValidationError("El archivo aceptado no pertenece a esta revisión.")
    content = read_payload(item)
    require_clean(observation_from_record(latest_scan(item)), content)
    with draft_transaction(context, draft_id, "document.manage_drafts", expected_revision) as (
        current,
        _,
    ):
        if current.state in {"PUBLISHED", "DISCARDED"}:
            raise DocumentConflict("El estado de revisión cambió.")
        content = read_payload(item)
        require_clean(observation_from_record(latest_scan(item)), content)
        event(context, "file_previewed", item, metadata={"file_hash": item.content_hash})
        return content, item.media_type, item.original_name


def stage_file(
    context: AccessContext,
    draft_id: UUID,
    *,
    expected_revision: int,
    name: str,
    content: bytes,
    claimed_type: str = "",
) -> DocumentFile:
    draft, _ = require_draft(context, draft_id, "document.edit")
    if draft.state not in {"DRAFT", "IN_REVIEW", "APPROVED"}:
        raise DocumentConflict("El borrador no admite archivos en este estado.")
    policy = current_revision(draft).policy.configuration
    if (
        not name
        or len(name) > 150
        or any(c in name for c in "/\\")
        or any(ord(c) < 32 for c in name)
    ):
        raise ValidationError(
            "Use un nombre de archivo simple, sin rutas ni caracteres de control."
        )
    if not content or len(content) > min(policy["max_file_bytes"], 25 * 1024 * 1024):
        raise ValidationError("El archivo está vacío o supera el máximo de la categoría.")
    kind = PurePath(name).suffix[1:].upper()
    media_type = {
        "PDF": "application/pdf",
        "XLSX": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    }.get(kind, "")
    if (
        kind not in policy["formats"]
        or not media_type
        or claimed_type
        and claimed_type not in {media_type, "application/octet-stream"}
    ):
        raise ValidationError("El formato declarado no corresponde a la categoría.")
    # Only exact bytes enter the shared scanner. Parsing never occurs before an accepted scan.
    observation = scan_bytes(content, allow_synthetic=True)
    scan = record_observation(context, observation)
    parsed: dict[str, Any] = (
        parse_file(content, kind, extract=policy["text_search"])
        if observation.result == Verdict.CLEAN
        else {"valid": False, "diagnostic": "SCAN_NOT_CLEAN", "text": "", "extraction": "DISABLED"}
    )
    identifier = uuid4()
    private_write(file_path(identifier), cipher().encrypt(content))
    with draft_transaction(context, draft_id, "document.edit", expected_revision) as (
        current,
        _scope,
    ):
        if (
            current.state not in {"DRAFT", "IN_REVIEW", "APPROVED"}
            or current_revision(current).policy.configuration != policy
        ):
            raise DocumentConflict("El borrador o la política cambió durante el escaneo.")
        item = DocumentFile.objects.create(
            id=identifier,
            institution_id=context.institution_id,
            actor_id=context.actor_id,
            draft=current,
            original_name=name,
            media_type=media_type,
            byte_count=len(content),
            content_hash=observation.content_hash,
            scan=scan,
            validation_state="ACCEPTED" if parsed["valid"] else "REJECTED",
            diagnostic=parsed["diagnostic"],
            extracted_text=parsed.get("text", ""),
            extraction_state=parsed.get("extraction", "DISABLED"),
            expires_at=timezone.now() + timedelta(minutes=30),
        )
        event(
            context,
            "file_staged" if parsed["valid"] else "file_rejected",
            item,
            metadata={"file_hash": item.content_hash},
        )
        return item


def verify_revision_files(
    revision: DocumentDraftRevision, *, same_generation: bool
) -> list[DocumentFile]:
    files = list(
        DocumentFile.objects.select_related("scan").filter(
            id__in=revision.payload["file_ids"],
            draft=revision.draft,
            institution_id=revision.institution_id,
        )
    )
    expected = {item["id"]: item for item in revision.payload["files"]}
    if not files or len(files) != len(expected):
        raise ValidationError("La revisión no conserva todos sus archivos.")
    for item in files:
        if (
            item.consumed_at
            or item.validation_state != "ACCEPTED"
            or expected[str(item.id)]
            != {"id": str(item.id), "hash": item.content_hash, "scan_id": str(item.scan_id)}
        ):
            raise DocumentConflict(
                "Un archivo fue consumido, rechazado o cambió después de la revisión."
            )
        require_clean(
            observation_from_record(latest_scan(item)),
            read_payload(item),
            same_generation=same_generation,
        )
    return files


def reconcile() -> dict[str, object]:
    known, missing, corrupt, rejected, unconsumed = set(), [], [], [], []
    for item in DocumentFile.objects.all().iterator():
        path = file_path(item.id)
        known.add(path.name)
        if not path.exists():
            missing.append(str(item.id))
        else:
            try:
                read_payload(item)
            except ValidationError:
                corrupt.append(str(item.id))
        if item.validation_state == "REJECTED":
            rejected.append(str(item.id))
        if not item.consumed_at:
            unconsumed.append(str(item.id))
    return {
        "mode": "DRY_RUN",
        "missing": missing,
        "corrupt": corrupt,
        "rejected": rejected,
        "unconsumed": unconsumed,
        "orphan_files": [
            path.name for path in sorted(storage_root().glob("*.enc")) if path.name not in known
        ],
        "deleted": 0,
    }
