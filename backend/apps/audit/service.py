import uuid

from apps.audit.models import AuditEvent
from apps.core.middleware import correlation_id as current_correlation


def record_event(
    event_type: str,
    *,
    entity_type: str = "system",
    entity_id: uuid.UUID | None = None,
    actor_id: uuid.UUID | None = None,
    institution_id: uuid.UUID | None = None,
    correlation_id: uuid.UUID | None = None,
    channel: str = "system",
    metadata: dict[str, str] | None = None,
) -> AuditEvent:
    current = current_correlation.get()
    event = AuditEvent.objects.create(
        event_type=event_type,
        entity_type=entity_type,
        entity_id=entity_id,
        actor_id=actor_id,
        institution_id=institution_id,
        correlation_id=correlation_id or (uuid.UUID(current) if current else uuid.uuid4()),
        channel=channel,
        metadata=metadata or {},
    )
    event.refresh_from_db()
    return event
