"""On-demand bounded scheduled publication. No daemon or persistent scheduler."""

from typing import Any
from uuid import UUID

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError
from django.utils import timezone

from apps.identity.authorization import AccessContext, identity_transaction

from .audiences import live_scope
from .files import verify_revision_files
from .models import DocumentDraft
from .services import commit_publication, current_revision, publication_ready


def publish_due(
    *, apply: bool = False, confirmed: bool = False, limit: int = 100
) -> list[dict[str, Any]]:
    if not 1 <= limit <= 500 or apply and not confirmed:
        raise ValidationError("La aplicación requiere confirmación y un límite entre 1 y 500.")
    due = DocumentDraft.objects.filter(
        state="SCHEDULED", scheduled_at__lte=timezone.now()
    ).order_by("scheduled_at", "id")[:limit]
    rows: list[dict[str, Any]] = []
    for candidate in list(due):
        row: dict[str, Any] = {"draft_id": str(candidate.id), "status": "NOT RUN", "applied": False}
        if candidate.scheduled_by_id is None:
            rows.append({**row, "status": "FAIL", "reason_code": "MISSING_PUBLISHER"})
            continue
        # Persisted publisher is reauthorized from current account/membership/role grants;
        # an expired interactive session is not forged or extended by this command.
        context = AccessContext(
            candidate.scheduled_by_id, candidate.institution_id, UUID(int=0), channel="system"
        )
        try:
            draft = DocumentDraft.objects.select_related("document__category__current_policy").get(
                id=candidate.id
            )
            scope = live_scope(context.actor_id, context.institution_id, "document.publish")
            revision, _ = publication_ready(context, draft, scope)
            verify_revision_files(revision, same_generation=True)
            with identity_transaction(
                user_ids=[context.actor_id], institution_ids=[context.institution_id]
            ):
                draft = DocumentDraft.objects.select_related(
                    "document__category__current_policy"
                ).get(id=candidate.id)
                if (
                    draft.state != "SCHEDULED"
                    or not draft.scheduled_at
                    or draft.scheduled_at > timezone.now()
                    or draft.scheduled_by_id != context.actor_id
                ):
                    rows.append({**row, "status": "PASS", "reason_code": "NO_LONGER_DUE"})
                    continue
                if draft.revision_number != revision.number:
                    raise ValidationError("La revisión programada cambió.")
                scope = live_scope(context.actor_id, context.institution_id, "document.publish")
                publication_ready(context, draft, scope)
                verify_revision_files(current_revision(draft), same_generation=True)
                if apply:
                    version = commit_publication(context, draft, scope)
                    row.update(version_id=str(version.id), applied=True)
                row.update(status="PASS", reason_code="PUBLISHED" if apply else "ELIGIBLE_DRY_RUN")
        except PermissionDenied:
            row.update(status="BLOCKED", reason_code="AUTHORIZATION_CHANGED")
        except ValidationError:
            row.update(status="BLOCKED", reason_code="PUBLICATION_PRECONDITION_FAILED")
        except DatabaseError:
            row.update(status="FAIL", reason_code="ATOMIC_DATABASE_FAILURE")
        rows.append(row)
    return rows
