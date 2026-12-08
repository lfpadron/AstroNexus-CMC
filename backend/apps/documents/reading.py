"""Explicit delivery and acknowledgement; immutable snapshots belong to the actual actor."""

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.file_security.scanner import observation_from_record, require_clean
from apps.identity.authorization import AccessContext, identity_transaction, require_permission

from . import audiences
from .audit import event
from .files import latest_scan, read_payload
from .models import (
    DocumentAccessEvent,
    DocumentAccessOfficeSnapshot,
    DocumentAcknowledgement,
    DocumentRecipientSnapshot,
    DocumentVersion,
)
from .queries import require_version, state, visible_versions


def snapshot_recipients(version: DocumentVersion, *, original: bool) -> None:
    existing = set(version.recipients.filter(user__isnull=False).values_list("user_id", flat=True))
    rows = [
        DocumentRecipientSnapshot(
            version=version,
            user_id=user_id,
            institution_id=version.institution_id,
            kind="ORIGINAL" if original else "LATER",
        )
        for user_id in audiences.current_recipients(version.institution_id, version.audience.groups)
        if user_id not in existing
    ]
    if original:
        people = set(
            version.recipients.filter(user__isnull=True).values_list("person_id", flat=True)
        )
        for person_id in audiences.people_without_accounts(
            version.institution_id, version.audience.groups
        ):
            if person_id not in people:
                rows.append(
                    DocumentRecipientSnapshot(
                        version=version,
                        person_id=person_id,
                        institution_id=version.institution_id,
                        kind="NO_ACCOUNT",
                    )
                )
    DocumentRecipientSnapshot.objects.bulk_create(rows, batch_size=500)


def snapshot_offices(
    context: AccessContext,
    version: DocumentVersion,
    *,
    access: DocumentAccessEvent | None = None,
    acknowledgement: DocumentAcknowledgement | None = None,
) -> None:
    match = audiences.match_context(context, version.audience.groups)
    rows = []
    for association in audiences.associations(
        context.actor_id, context.institution_id, snapshots=True
    ):
        office = association.office
        for reason in association.reasons:
            rows.append(
                DocumentAccessOfficeSnapshot(
                    institution_id=context.institution_id,
                    access=access,
                    acknowledgement=acknowledgement,
                    office=office,
                    office_code=office.identifier,
                    building_id_snapshot=office.building_id,
                    floor_id_snapshot=office.floor_id,
                    relationship_id=reason.relationship_id,
                    relationship_kind=reason.kind,
                    represented_entity_id=reason.legal_entity_id,
                    provided_access=reason.relationship_id in match.relationships,
                )
            )
    DocumentAccessOfficeSnapshot.objects.bulk_create(rows)


def deliver(
    context: AccessContext,
    version_id: UUID,
    file_id: UUID,
    *,
    download: bool,
    history: bool = False,
) -> tuple[bytes, str, str]:
    # Expensive decryption precedes the serialization point; re-read exact hash under the lock.
    version = require_version(context, version_id, history=history)
    link = version.files.select_related("file__scan").filter(file_id=file_id).first()
    if not link:
        raise ValidationError("El archivo no pertenece a esta versión.")
    content = read_payload(link.file)
    require_clean(observation_from_record(latest_scan(link.file)), content)
    with identity_transaction(
        user_ids=[context.actor_id], institution_ids=[context.institution_id]
    ):
        version = require_version(context, version_id, history=history)
        content = read_payload(link.file)
        require_clean(observation_from_record(latest_scan(link.file)), content)
        if version.reading.track:
            access = DocumentAccessEvent.objects.create(
                institution_id=context.institution_id,
                version=version,
                actor_id=context.actor_id,
                file=link.file,
                kind="DOCUMENT_DOWNLOADED" if download else "DOCUMENT_ACCESSED",
            )
            snapshot_offices(context, version, access=access)
            DocumentRecipientSnapshot.objects.get_or_create(
                version=version,
                user_id=context.actor_id,
                defaults={"institution_id": context.institution_id, "kind": "LATER"},
            )
            event(context, "downloaded" if download else "accessed", access)
        return content, link.file.media_type, link.file.original_name


def acknowledge(
    context: AccessContext, version_id: UUID, *, confirmed: bool
) -> DocumentAcknowledgement:
    if confirmed is not True:
        raise ValidationError("Seleccione expresamente la confirmación de lectura.")
    with identity_transaction(
        user_ids=[context.actor_id], institution_ids=[context.institution_id]
    ):
        require_permission(context, "document.acknowledge", collection=True, recent=False)
        version = require_version(context, version_id)
        if not version.reading.acknowledge:
            raise ValidationError("Esta versión no solicita confirmación de lectura.")
        existing = DocumentAcknowledgement.objects.filter(
            version=version, actor_id=context.actor_id
        ).first()
        if existing:
            return existing
        prior = (
            DocumentAccessEvent.objects.filter(version=version, actor_id=context.actor_id)
            .order_by("-created_at")
            .first()
        )
        if not prior:
            raise ValidationError("Abra o descargue esta versión antes de confirmar su lectura.")
        record = DocumentAcknowledgement.objects.create(
            institution_id=context.institution_id,
            version=version,
            actor_id=context.actor_id,
            prior_access=prior,
        )
        snapshot_offices(context, version, acknowledgement=record)
        event(context, "acknowledged", record)
        return record


def pending_versions(context: AccessContext) -> list[DocumentVersion]:
    with identity_transaction(
        user_ids=[context.actor_id], institution_ids=[context.institution_id]
    ):
        return list(
            visible_versions(context)
            .filter(reading__acknowledge=True)
            .exclude(acknowledgements__actor_id=context.actor_id)
        )


def metrics(context: AccessContext, version_id: UUID, *, history: bool = False) -> dict[str, Any]:
    with identity_transaction(
        user_ids=[context.actor_id], institution_ids=[context.institution_id]
    ):
        version = require_version(
            context, version_id, history=history, permission="document.metrics"
        )
        current = (
            set(audiences.current_recipients(context.institution_id, version.audience.groups))
            if state(version) == "PUBLISHED"
            else set()
        )
        acknowledgements = set(version.acknowledgements.values_list("actor_id", flat=True))
        original = set(version.recipients.filter(kind="ORIGINAL").values_list("user_id", flat=True))
        denominator = len(current) if version.reading.acknowledge else 0
        confirmed = len(current & acknowledgements)
        return {
            "version_id": str(version.id),
            "cutoff_utc": timezone.now().isoformat(),
            "original_recipients": len(original),
            "current_recipients": len(current),
            "later_recipients": len(current - original),
            "people_without_accounts": len(
                audiences.people_without_accounts(context.institution_id, version.audience.groups)
            ),
            "accessed_users": version.access_events.filter(kind="DOCUMENT_ACCESSED")
            .values("actor_id")
            .distinct()
            .count(),
            "downloaded_users": version.access_events.filter(kind="DOCUMENT_DOWNLOADED")
            .values("actor_id")
            .distinct()
            .count(),
            "access_events": version.access_events.count(),
            "acknowledged_current_users": confirmed,
            "acknowledged_historical_users": len(acknowledgements - current),
            "pending_current_users": denominator - confirmed if denominator else 0,
            "denominator": denominator,
            "acknowledgement_rate": confirmed / denominator if denominator else None,
            "denominator_definition": (
                "Usuarios actuales autorizados a una versión vigente que solicita confirmación. "
                "Personas sin cuenta excluidas."
            ),
        }
