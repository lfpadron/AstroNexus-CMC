"""Encrypted retained staging; publication is a database fact, never a public path."""

import hashlib
from datetime import timedelta
from pathlib import Path
from uuid import UUID

from cryptography.fernet import InvalidToken
from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Sum
from django.utils import timezone

from apps.audit.service import record_event
from apps.file_security.models import FileScanResult, TicketFileScan
from apps.file_security.scanner import (
    ScanObservation,
    observation_from_record,
    persist,
    require_clean,
)
from apps.identity.authorization import AccessContext, identity_transaction
from apps.identity.crypto import cipher
from apps.identity.local_files import private_directory, private_write

from .authorization import (
    TicketConflict,
    internal_visible,
    is_requester,
    require_ticket,
    ticket_transaction,
)
from .file_validation import MAX_FILES, ValidatedFile, validate_file
from .models import ServiceTicket, StagedAttachment, TicketAttachment, TicketEntry, TicketPolicy
from .services import bump, cycle_for, entry, event, text


def storage_root() -> Path:
    root = Path(settings.IDENTITY_PRIVATE_ROOT) / "ticket-evidence"
    if root.is_symlink():
        raise ValidationError("El almacenamiento privado no admite enlaces simbólicos.")
    if not root.exists():
        private_directory(root)
    return root.resolve()


def file_path(identifier: UUID, variant: str) -> Path:
    if variant not in {"original", "sanitized"}:
        raise ValidationError("Variante de evidencia no reconocida.")
    root = storage_root()
    path = root / f"{UUID(str(identifier))}.{variant}.enc"
    if path.is_symlink() or path.resolve().parent != root:
        raise ValidationError("Ruta de evidencia fuera del almacenamiento privado.")
    return path


def save_payload(identifier: UUID, value: ValidatedFile) -> None:
    encryptor = cipher()
    private_write(file_path(identifier, "original"), encryptor.encrypt(value.original))
    private_write(file_path(identifier, "sanitized"), encryptor.encrypt(value.sanitized))


def read_payload(upload: StagedAttachment, *, original: bool = False) -> bytes:
    variant = "original" if original else "sanitized"
    try:
        content = cipher().decrypt(file_path(upload.id, variant).read_bytes())
    except (OSError, InvalidToken) as exc:
        raise ValidationError(
            "La evidencia no está disponible o no supera la comprobación de integridad."
        ) from exc
    expected = upload.original_hash if original else upload.sanitized_hash
    if hashlib.sha256(content).hexdigest() != expected:
        raise ValidationError("La evidencia no supera la comprobación de integridad.")
    return content


def require_upload(context: AccessContext, ticket: ServiceTicket, visibility: str) -> None:
    require_ticket(context, ticket, "ticket.attachment_upload")
    if ticket.state not in {"OPEN", "IN_PROGRESS"}:
        raise TicketConflict(
            "Las evidencias se agregan mientras el ticket está abierto o en atención."
        )
    if visibility not in {"REQUESTER_VISIBLE", "INTERNAL"}:
        raise ValidationError("Seleccione una visibilidad definida.")
    if visibility == "INTERNAL":
        require_ticket(context, ticket, "ticket.add_internal_note")
    elif is_requester(context, ticket):
        require_ticket(context, ticket, "ticket.add_information", own=True, power="TICKET_RESPOND")
    else:
        require_ticket(context, ticket, "ticket.add_progress")


def stage_files(
    context: AccessContext,
    identifier: UUID,
    files: list[tuple[str, bytes, str]],
    *,
    visibility: str,
    expected_version: int | None = None,
) -> list[StagedAttachment]:
    if not 1 <= len(files) <= MAX_FILES:
        raise ValidationError("Agregue entre uno y cinco archivos por operación.")
    with ticket_transaction(context, identifier, expected_version=expected_version) as ticket:
        require_upload(context, ticket, visibility)
        captured_version = ticket.version
    observations: dict[UUID, FileScanResult] = {}

    def observed(observation: ScanObservation) -> None:
        # Scan attempts are retained even when parsing, authorization or publication later fails.
        # This records no document content and grants no continued access to the ticket.
        with identity_transaction(institution_ids=[context.institution_id]):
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
            observations[observation.operation_id] = scan

    validated = [validate_file(*item, observer=observed) for item in files]
    with ticket_transaction(context, identifier, expected_version=captured_version) as ticket:
        require_upload(context, ticket, visibility)
        maximum = TicketPolicy.objects.get(
            institution_id=context.institution_id
        ).attachment_total_bytes
        retained = (
            StagedAttachment.objects.filter(ticket=ticket).aggregate(total=Sum("original_bytes"))[
                "total"
            ]
            or 0
        )
        if retained + sum(len(item.original) for item in validated) > maximum:
            raise ValidationError("El ticket alcanzó el límite acumulado de evidencias privadas.")
        results = []
        for item in validated:
            upload = StagedAttachment(
                institution_id=context.institution_id,
                ticket=ticket,
                cycle=cycle_for(ticket),
                actor_id=context.actor_id,
                visibility=visibility,
                original_name=item.name,
                media_type=item.media_type,
                original_bytes=len(item.original),
                sanitized_bytes=len(item.sanitized),
                original_hash=item.original_hash,
                sanitized_hash=item.sanitized_hash,
                expires_at=timezone.now() + timedelta(minutes=30),
                validation_state=item.validation_state,
            )
            # Files precede the commit. A failure leaves retained, unreachable orphan files.
            save_payload(upload.id, item)
            upload.save()
            if item.validation_state == "SCANNED" and item.scans:
                if len(item.scans) != 2:
                    raise ValidationError("Falta verificar los bytes originales y derivados.")
                scans = []
                for observation in item.scans:
                    scans.append(observations[observation.operation_id])
                TicketFileScan.objects.create(
                    institution_id=context.institution_id,
                    upload=upload,
                    original_scan=scans[0],
                    sanitized_scan=scans[1],
                )
            event(
                context,
                "attachment_staged",
                upload,
                institution_id=context.institution_id,
                metadata={"file_hash": item.original_hash},
            )
            results.append(upload)
        return results


def publish_files(
    context: AccessContext,
    identifier: UUID,
    upload_ids: list[UUID],
    *,
    caption: str,
    expected_version: int | None = None,
) -> TicketEntry:
    if not 1 <= len(upload_ids) <= MAX_FILES or len(set(upload_ids)) != len(upload_ids):
        raise ValidationError("Seleccione entre una y cinco evidencias sin repetirlas.")
    with ticket_transaction(context, identifier, expected_version=expected_version) as ticket:
        uploads = list(
            StagedAttachment.objects.select_for_update().filter(
                id__in=upload_ids,
                ticket=ticket,
                actor_id=context.actor_id,
                cycle__number=ticket.current_cycle_number,
            )
        )
        if len(uploads) != len(upload_ids) or len({item.visibility for item in uploads}) != 1:
            raise PermissionDenied("Las evidencias no corresponden a esta operación autorizada.")
        require_upload(context, ticket, uploads[0].visibility)
        now = timezone.now()
        if any(item.consumed_at or now >= item.expires_at for item in uploads):
            raise TicketConflict(
                "La evidencia ya fue utilizada o venció; revise el historial del ticket."
            )
        for upload in uploads:
            original, sanitized = read_payload(upload, original=True), read_payload(upload)
            binding = (
                TicketFileScan.objects.filter(upload=upload)
                .select_related("original_scan", "sanitized_scan")
                .first()
            )
            if binding:
                require_clean(
                    observation_from_record(binding.original_scan), original, same_generation=True
                )
                require_clean(
                    observation_from_record(binding.sanitized_scan), sanitized, same_generation=True
                )
        log = entry(context, ticket, "ATTACHMENT", caption, visibility=uploads[0].visibility)
        for upload in uploads:
            upload.consumed_at = now
            upload.save(update_fields=["consumed_at", "updated_at"])
            attachment = TicketAttachment.objects.create(
                institution_id=context.institution_id,
                ticket=ticket,
                cycle=cycle_for(ticket),
                entry=log,
                upload=upload,
                actor_id=context.actor_id,
                visibility=upload.visibility,
                published_at=now,
            )
            event(
                context,
                "attachment_registered",
                attachment,
                institution_id=context.institution_id,
                metadata={"file_hash": upload.sanitized_hash},
            )
        bump(ticket)
        return log


def download(
    context: AccessContext, identifier: UUID, attachment_id: UUID
) -> tuple[bytes, str, str]:
    with ticket_transaction(context, identifier) as ticket:
        require_ticket(context, ticket, "ticket.attachment_download", recent=False)
        attachment = (
            TicketAttachment.objects.select_related("upload")
            .filter(id=attachment_id, ticket=ticket)
            .first()
        )
        if (
            not attachment
            or attachment.restricted_at
            or attachment.visibility == "INTERNAL"
            and not internal_visible(context, ticket)
        ):
            raise PermissionDenied("La evidencia no está disponible en su ámbito autorizado.")
        content = read_payload(attachment.upload)
        binding = (
            TicketFileScan.objects.filter(upload=attachment.upload)
            .select_related("sanitized_scan")
            .first()
        )
        if binding:
            require_clean(observation_from_record(binding.sanitized_scan), content)
        return (
            content,
            attachment.upload.media_type,
            attachment.upload.original_name,
        )


def restrict(context: AccessContext, identifier: UUID, attachment_id: UUID, *, reason: str) -> None:
    with ticket_transaction(context, identifier) as ticket:
        require_ticket(context, ticket, "ticket.restrict_attachment")
        attachment = TicketAttachment.objects.select_for_update().get(
            id=attachment_id, ticket=ticket
        )
        if attachment.restricted_at:
            raise TicketConflict("La evidencia ya está restringida.")
        attachment.restricted_at, attachment.restricted_by_id = timezone.now(), context.actor_id
        attachment.restriction_reason = text(reason, limit=1000)
        attachment.save(
            update_fields=["restricted_at", "restricted_by", "restriction_reason", "updated_at"]
        )
        # Administrative restriction is separate from the immutable terminal ticket.
        event(context, "attachment_restricted", attachment, institution_id=context.institution_id)


def reconcile() -> dict[str, object]:
    """Read-only inventory; no deletion and no payload, filename or key in the result."""
    root = storage_root()
    known = set()
    missing, corrupt, unconsumed, published = [], [], [], 0
    for upload in StagedAttachment.objects.all().iterator():
        for variant in ("original", "sanitized"):
            path = file_path(upload.id, variant)
            known.add(path.name)
            if not path.exists():
                missing.append(f"{upload.id}:{variant}")
                continue
            try:
                read_payload(upload, original=variant == "original")
            except ValidationError:
                corrupt.append(f"{upload.id}:{variant}")
        if upload.consumed_at:
            published += 1
        else:
            unconsumed.append(str(upload.id))
    return {
        "mode": "DRY_RUN",
        "published": published,
        "unconsumed": unconsumed,
        "missing": missing,
        "corrupt": corrupt,
        "orphan_files": [
            path.name for path in sorted(root.glob("*.enc")) if path.name not in known
        ],
        "deleted": 0,
    }
