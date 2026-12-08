"""Atomic publication and lifecycle transitions under the shared institution lock."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime
from typing import Any
from uuid import UUID

from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Max
from django.utils import timezone

from apps.identity.authorization import (
    AccessContext,
    Scope,
    identity_transaction,
    require_permission,
)

from . import audiences
from .audit import event
from .models import (
    Document,
    DocumentApproval,
    DocumentAudience,
    DocumentCategory,
    DocumentCategoryPolicy,
    DocumentDraft,
    DocumentDraftRevision,
    DocumentFile,
    DocumentLifecycleEvent,
    DocumentReadingRequirement,
    DocumentRestriction,
    DocumentVersion,
    DocumentVersionFile,
)
from .validation import category_code, digest, draft_data, instant, period_data, policy_data, text


class DocumentConflict(ValidationError):
    pass


def current_revision(draft: DocumentDraft) -> DocumentDraftRevision:
    return DocumentDraftRevision.objects.select_related("policy").get(
        draft=draft, number=draft.revision_number
    )


def lifecycle(
    context: AccessContext,
    kind: str,
    draft: DocumentDraft,
    *,
    version: DocumentVersion | None = None,
    reason: str = "",
) -> None:
    DocumentLifecycleEvent.objects.create(
        institution_id=context.institution_id,
        document=draft.document,
        draft=draft,
        version=version,
        actor_id=context.actor_id,
        kind=kind,
        revision_number=draft.revision_number,
        reason=reason,
    )
    event(context, kind.lower(), version or draft)


def require_draft(
    context: AccessContext, identifier: UUID, permission: str
) -> tuple[DocumentDraft, Scope]:
    scope = require_permission(context, permission, collection=True)
    draft = (
        DocumentDraft.objects.select_related("document__category__current_policy")
        .filter(id=identifier, institution_id=context.institution_id)
        .first()
    )
    if draft is None:
        raise PermissionDenied("El borrador no está disponible en su ámbito.")
    if DocumentVersion.objects.filter(revision__draft=draft, restriction__isnull=False).exists():
        require_permission(context, "document.view_restricted", collection=True)
    if not scope.unrestricted:
        audiences.validate_references(
            current_revision(draft).payload["audience"], context.institution_id, scope
        )
    return draft, scope


@contextmanager
def draft_transaction(
    context: AccessContext, identifier: UUID, permission: str, expected_revision: int | None = None
) -> Iterator[tuple[DocumentDraft, Scope]]:
    with identity_transaction(
        user_ids=[context.actor_id], institution_ids=[context.institution_id]
    ):
        draft, scope = require_draft(context, identifier, permission)
        if expected_revision is not None and draft.revision_number != expected_revision:
            raise DocumentConflict("El borrador cambió. Revíselo antes de repetir la operación.")
        yield draft, scope


def configure_category(
    context: AccessContext,
    *,
    code: str,
    name: str,
    configuration: dict[str, Any],
    identifier: UUID | None = None,
    active: bool = True,
    order: int = 0,
) -> DocumentCategory:
    configuration = policy_data(configuration)
    if type(active) is not bool or type(order) is not int or not 0 <= order <= 10000:
        raise ValidationError("Revise el estado y el orden de la categoría.")
    with identity_transaction(
        user_ids=[context.actor_id], institution_ids=[context.institution_id]
    ):
        require_permission(context, "document.manage_categories")
        if identifier:
            category = DocumentCategory.objects.filter(
                id=identifier, institution_id=context.institution_id
            ).first()
            if not category or category.code != category_code(code):
                raise PermissionDenied(
                    "La categoría no está disponible o su código permanente cambió."
                )
        else:
            category = DocumentCategory(
                institution_id=context.institution_id, code=category_code(code)
            )
        category.name, category.is_active, category.order = text(name, 120), active, order
        category.save()
        if not category.current_policy or category.current_policy.content_hash != digest(
            configuration
        ):
            number = (category.policies.aggregate(number=Max("number"))["number"] or 0) + 1
            category.current_policy = DocumentCategoryPolicy.objects.create(
                institution_id=context.institution_id,
                category=category,
                number=number,
                configuration=configuration,
                content_hash=digest(configuration),
                actor_id=context.actor_id,
            )
            category.save(update_fields=["current_policy", "updated_at"])
            event(context, "policy_changed", category.current_policy)
        event(context, "category_changed" if identifier else "category_created", category)
        return category


def revision_payload(
    context: AccessContext,
    draft: DocumentDraft,
    value: dict[str, Any],
    policy: DocumentCategoryPolicy,
    scope: Scope,
) -> dict[str, Any]:
    payload = draft_data(value, policy.configuration)
    previous = draft.document.versions.order_by("-number").first()
    payload["base_version_id"] = str(previous.id) if previous else None
    audiences.validate_references(payload["audience"], context.institution_id, scope)
    files = list(
        DocumentFile.objects.filter(
            id__in=payload["file_ids"], draft=draft, institution_id=context.institution_id
        )
    )
    if len(files) != len(payload["file_ids"]) or any(
        item.validation_state != "ACCEPTED" or item.consumed_at for item in files
    ):
        raise ValidationError("Seleccione archivos aceptados y disponibles de este borrador.")
    previous_ids = (
        set(current_revision(draft).payload["file_ids"]) if draft.revision_number else set()
    )
    if any(
        timezone.now() >= item.expires_at and str(item.id) not in previous_ids for item in files
    ):
        raise ValidationError("Un archivo temporal venció antes de agregarse al borrador.")
    if sum(item.byte_count for item in files) > 100 * 1024 * 1024:
        raise ValidationError("La versión supera 100 MiB.")
    for item in files:
        kind = "PDF" if item.media_type == "application/pdf" else "XLSX"
        if (
            kind not in policy.configuration["formats"]
            or item.byte_count > policy.configuration["max_file_bytes"]
        ):
            raise ValidationError("Los archivos ya no corresponden a la política vigente.")
    payload["files"] = [
        {"id": str(item.id), "hash": item.content_hash, "scan_id": str(item.scan_id)}
        for item in sorted(files, key=lambda item: item.id)
    ]
    return payload


def add_revision(
    context: AccessContext, draft: DocumentDraft, value: dict[str, Any], scope: Scope
) -> DocumentDraftRevision:
    policy = draft.document.category.current_policy
    if not policy or not draft.document.category.is_active:
        raise ValidationError("La categoría no está habilitada para preparar publicaciones.")
    payload = revision_payload(context, draft, value, policy, scope)
    draft.revision_number += 1
    draft.state, draft.scheduled_at, draft.scheduled_by_id = "DRAFT", None, None
    draft.save(
        update_fields=["revision_number", "state", "scheduled_at", "scheduled_by", "updated_at"]
    )
    return DocumentDraftRevision.objects.create(
        institution_id=context.institution_id,
        draft=draft,
        number=draft.revision_number,
        actor_id=context.actor_id,
        policy=policy,
        payload=payload,
        content_hash=digest({"payload": payload, "policy": str(policy.id)}),
    )


def create_draft(
    context: AccessContext,
    *,
    category_id: UUID,
    payload: dict[str, Any],
    document_id: UUID | None = None,
    series: str = "GENERAL",
    period_kind: str = "",
    period_start: date | None = None,
    period_end: date | None = None,
) -> DocumentDraft:
    with identity_transaction(
        user_ids=[context.actor_id], institution_ids=[context.institution_id]
    ):
        scope = require_permission(context, "document.edit", collection=True)
        category = (
            DocumentCategory.objects.select_related("current_policy")
            .filter(id=category_id, institution_id=context.institution_id, is_active=True)
            .first()
        )
        if not category or not category.current_policy:
            raise PermissionDenied("La categoría no está disponible.")
        if document_id:
            document = Document.objects.filter(id=document_id, category=category).first()
            if not document:
                raise PermissionDenied("El documento no está disponible en esta categoría.")
            if not scope.unrestricted:
                # Corrections cannot take over a document whose earlier audience exceeds the grant.
                for prior in document.drafts.all():
                    audiences.validate_references(
                        current_revision(prior).payload["audience"], context.institution_id, scope
                    )
            if any(
                value is not None and value != ""
                for value in (period_start, period_end, period_kind)
            ):
                raise ValidationError("Una corrección conserva el periodo de su documento.")
        else:
            modality = category.current_policy.configuration["modality"]
            period_data(period_kind, period_start, period_end, modality)
            number = Document.objects.filter(institution_id=context.institution_id).count() + 1
            document = Document.objects.create(
                institution_id=context.institution_id,
                identifier=f"DOC-{number:08d}",
                category=category,
                modality=modality,
                series=text(series, 80),
                period_kind=period_kind,
                period_start=period_start,
                period_end=period_end,
                created_by_id=context.actor_id,
            )
        draft = DocumentDraft.objects.create(
            institution_id=context.institution_id, document=document, preparer_id=context.actor_id
        )
        add_revision(context, draft, payload, scope)
        lifecycle(context, "DRAFT_CREATED", draft)
        return draft


def edit_draft(
    context: AccessContext, identifier: UUID, *, expected_revision: int, payload: dict[str, Any]
) -> DocumentDraft:
    with draft_transaction(context, identifier, "document.edit", expected_revision) as (
        draft,
        scope,
    ):
        if draft.state in {"PUBLISHED", "DISCARDED"}:
            raise DocumentConflict("El borrador ya terminó; prepare una nueva versión.")
        if draft.state == "SCHEDULED":
            lifecycle(context, "SCHEDULE_CANCELLED", draft)
        add_revision(context, draft, payload, scope)
        lifecycle(context, "DRAFT_EDITED", draft)
        return draft


def review_action(
    context: AccessContext,
    identifier: UUID,
    action: str,
    *,
    expected_revision: int,
    reason: str = "",
) -> DocumentDraft:
    mapping = {
        "submit": ("document.edit", "SUBMITTED", "IN_REVIEW"),
        "withdraw": ("document.edit", "WITHDRAWN", "DRAFT"),
        "approve": ("document.approve", "APPROVED", "APPROVED"),
        "reject": ("document.approve", "REJECTED", "DRAFT"),
        "discard": ("document.edit", "DISCARDED", "DISCARDED"),
    }
    if action not in mapping:
        raise ValidationError("La acción de revisión no está definida.")
    permission, kind, target = mapping[action]
    with draft_transaction(context, identifier, permission, expected_revision) as (draft, scope):
        revision = current_revision(draft)
        if (
            draft.state in {"PUBLISHED", "DISCARDED", "SCHEDULED"}
            or action in {"approve", "reject", "withdraw"}
            and draft.state != "IN_REVIEW"
            or action == "submit"
            and draft.state != "DRAFT"
        ):
            raise DocumentConflict("La acción no corresponde al estado actual del borrador.")
        if action in {"submit", "approve"}:
            if (
                not revision.payload["files"]
                or revision.policy_id != draft.document.category.current_policy_id
                or not draft.document.category.is_active
            ):
                raise ValidationError(
                    "Revise los archivos y la política antes de enviar o aprobar."
                )
            audiences.validate_references(
                revision.payload["audience"], context.institution_id, scope
            )
        if action == "approve":
            submitted = DocumentLifecycleEvent.objects.filter(
                draft=draft, revision_number=draft.revision_number, kind="SUBMITTED"
            ).latest("created_at")
            if revision.policy.configuration["separation_required"] and context.actor_id in {
                draft.preparer_id,
                revision.actor_id,
                submitted.actor_id,
            }:
                raise PermissionDenied(
                    "La aprobación requiere una persona distinta de quienes prepararon "
                    "o enviaron esta revisión."
                )
            if DocumentApproval.objects.filter(revision=revision).exists():
                raise DocumentConflict(
                    "Esta revisión ya tuvo aprobación; prepare una nueva revisión."
                )
            DocumentApproval.objects.create(
                institution_id=context.institution_id,
                revision=revision,
                approver_id=context.actor_id,
                submitter_id=submitted.actor_id,
                content_hash=revision.content_hash,
            )
        draft.state = target
        draft.save(update_fields=["state", "updated_at"])
        lifecycle(
            context,
            kind,
            draft,
            reason=text(reason, 500, required=action in {"reject", "discard"})
            if reason or action in {"reject", "discard"}
            else "",
        )
        return draft


def publication_ready(
    context: AccessContext, draft: DocumentDraft, scope: Scope
) -> tuple[DocumentDraftRevision, DocumentApproval | None]:
    revision = current_revision(draft)
    category, configuration = draft.document.category, revision.policy.configuration
    if (
        not category.is_active
        or category.current_policy_id != revision.policy_id
        or draft.document.modality != configuration["modality"]
    ):
        raise DocumentConflict("La política o categoría cambió; revise y apruebe nuevamente.")
    if draft.state not in {"DRAFT", "APPROVED", "SCHEDULED"} or not revision.payload["files"]:
        raise DocumentConflict("El borrador no está listo para publicación.")
    if not audiences.active_roles(context.actor_id, context.institution_id).intersection(
        configuration["publish_roles"]
    ):
        raise PermissionDenied("Su rol no publica en esta categoría.")
    audiences.validate_references(revision.payload["audience"], context.institution_id, scope)
    policy_scope = audiences.live_scope(
        context.actor_id,
        context.institution_id,
        "document.publish",
        roles=configuration["publish_roles"],
    )
    audiences.validate_references(
        revision.payload["audience"], context.institution_id, policy_scope
    )
    approval = DocumentApproval.objects.filter(revision=revision).first()
    if configuration["approval_required"]:
        if (
            not approval
            or approval.content_hash != revision.content_hash
            or draft.state not in {"APPROVED", "SCHEDULED"}
        ):
            raise DocumentConflict("Esta revisión requiere aprobación vigente.")
        approver_scope = audiences.live_scope(
            approval.approver_id, context.institution_id, "document.approve"
        )
        audiences.validate_references(
            revision.payload["audience"], context.institution_id, approver_scope
        )
        if configuration["separation_required"] and context.actor_id == approval.approver_id:
            raise PermissionDenied("Quien aprueba no puede publicar esta versión.")
    return revision, approval


def schedule(
    context: AccessContext, identifier: UUID, *, expected_revision: int, at: datetime
) -> DocumentDraft:
    if timezone.is_naive(at) or at <= timezone.now():
        raise ValidationError(
            "La publicación programada requiere una fecha futura con zona horaria."
        )
    with draft_transaction(context, identifier, "document.publish", expected_revision) as (
        draft,
        scope,
    ):
        publication_ready(context, draft, scope)
        if draft.state == "SCHEDULED":
            raise DocumentConflict("El borrador ya está programado.")
        draft.state, draft.scheduled_at, draft.scheduled_by_id = "SCHEDULED", at, context.actor_id
        draft.save(update_fields=["state", "scheduled_at", "scheduled_by", "updated_at"])
        lifecycle(context, "SCHEDULED", draft)
        return draft


def cancel_schedule(
    context: AccessContext, identifier: UUID, *, expected_revision: int, reason: str
) -> None:
    with draft_transaction(context, identifier, "document.publish", expected_revision) as (
        draft,
        _scope,
    ):
        if draft.state != "SCHEDULED":
            raise DocumentConflict("El borrador no tiene publicación programada.")
        draft.state = (
            "APPROVED"
            if DocumentApproval.objects.filter(revision=current_revision(draft)).exists()
            else "DRAFT"
        )
        draft.scheduled_at, draft.scheduled_by_id = None, None
        draft.save(update_fields=["state", "scheduled_at", "scheduled_by", "updated_at"])
        lifecycle(context, "SCHEDULE_CANCELLED", draft, reason=text(reason, 500))


def commit_publication(
    context: AccessContext, draft: DocumentDraft, scope: Scope
) -> DocumentVersion:
    from .files import verify_revision_files
    from .reading import snapshot_recipients
    from .search import rebuild_version

    revision, approval = publication_ready(context, draft, scope)
    files = verify_revision_files(revision, same_generation=True)
    now = timezone.now()
    start, end = (
        instant(revision.payload["valid_from"]) or now,
        instant(revision.payload["valid_until"]),
    )
    if end and end <= max(start, now):
        raise DocumentConflict("La vigencia terminó antes de la publicación efectiva.")
    previous = draft.document.versions.order_by("-number").first()
    if revision.payload["base_version_id"] != (str(previous.id) if previous else None):
        raise DocumentConflict("Se publicó otra versión después de preparar esta revisión.")
    if previous and start < previous.valid_from:
        raise DocumentConflict("La nueva versión no puede entrar en vigor antes de su predecesora.")
    version = DocumentVersion.objects.create(
        institution_id=context.institution_id,
        document=draft.document,
        number=previous.number + 1 if previous else 1,
        revision=revision,
        previous=previous,
        title=revision.payload["title"],
        description=revision.payload["description"],
        document_date=revision.payload["document_date"],
        published_at=now,
        valid_from=start,
        valid_until=end,
        publisher_id=context.actor_id,
        approval=approval,
        policy=revision.policy,
    )
    DocumentAudience.objects.create(
        institution_id=context.institution_id, version=version, groups=revision.payload["audience"]
    )
    DocumentReadingRequirement.objects.create(
        institution_id=context.institution_id,
        version=version,
        track=revision.payload["track"],
        acknowledge=revision.payload["acknowledge"],
    )
    for item in files:
        item.consumed_at = now
        item.save(update_fields=["consumed_at", "updated_at"])
        DocumentVersionFile.objects.create(
            institution_id=context.institution_id, version=version, file=item
        )
    draft.state = "PUBLISHED"
    draft.save(update_fields=["state", "updated_at"])
    lifecycle(context, "PUBLISHED", draft, version=version)
    if previous and start <= now:
        lifecycle(context, "SUPERSEDED", draft, version=previous)
    snapshot_recipients(version, original=True)
    rebuild_version(version)
    return version


def publish(context: AccessContext, identifier: UUID, *, expected_revision: int) -> DocumentVersion:
    from .files import verify_revision_files

    draft, scope = require_draft(context, identifier, "document.publish")
    revision, _ = publication_ready(context, draft, scope)
    verify_revision_files(revision, same_generation=True)
    with draft_transaction(context, identifier, "document.publish", expected_revision) as (
        draft,
        scope,
    ):
        if draft.state == "SCHEDULED":
            raise DocumentConflict("Use la ejecución programada o cancele su programación.")
        return commit_publication(context, draft, scope)


def revoke_or_restrict(
    context: AccessContext, version_id: UUID, *, restriction: bool, reason: str
) -> None:
    permission = "document.restrict" if restriction else "document.revoke"
    with identity_transaction(
        user_ids=[context.actor_id], institution_ids=[context.institution_id]
    ):
        scope = require_permission(context, permission, collection=True)
        version = (
            DocumentVersion.objects.select_related("policy", "revision__draft")
            .filter(id=version_id, institution_id=context.institution_id)
            .first()
        )
        if not version:
            raise PermissionDenied("El documento no está disponible.")
        audiences.validate_references(version.audience.groups, context.institution_id, scope)
        if not restriction and not audiences.active_roles(
            context.actor_id, context.institution_id
        ).intersection(version.policy.configuration["revoke_roles"]):
            raise PermissionDenied("Su rol no revoca en esta categoría.")
        if not restriction:
            policy_scope = audiences.live_scope(
                context.actor_id,
                context.institution_id,
                permission,
                roles=version.policy.configuration["revoke_roles"],
            )
            audiences.validate_references(
                version.audience.groups, context.institution_id, policy_scope
            )
        kind = "RESTRICTED" if restriction else "REVOKED"
        if version.events.filter(kind=kind).exists():
            raise DocumentConflict("La medida ya está registrada.")
        reason = text(reason, 500)
        if restriction:
            DocumentRestriction.objects.create(
                institution_id=context.institution_id,
                version=version,
                actor_id=context.actor_id,
                reason=reason,
            )
        lifecycle(context, kind, version.revision.draft, version=version, reason=reason)
