"""Document audit contains references, hashes and controlled counts, never file content."""

from typing import Any

from apps.audit.service import record_event
from apps.identity.authorization import AccessContext
from apps.identity.models import Record


def event(
    context: AccessContext, kind: str, entity: Record, *, metadata: dict[str, Any] | None = None
) -> None:
    record_event(
        event_type="document." + kind,
        entity_type=str(entity._meta.model_name),
        entity_id=entity.pk,
        actor_id=context.actor_id,
        institution_id=context.institution_id,
        correlation_id=context.correlation_id,
        channel=context.channel,
        metadata=metadata or {"outcome": "success"},
    )
