"""Structured audit metadata only; no profile or authentication material."""

from typing import Any
from uuid import UUID, uuid4

from django.db import models

from apps.audit.models import AuditEvent
from apps.core.middleware import correlation_id as request_correlation_id

from .authorization import AccessContext


def identity_event(
    name: str,
    entity: models.Model,
    institution_id: UUID | None,
    *,
    context: AccessContext | None = None,
    actor_id: UUID | None = None,
    metadata: dict[str, Any] | None = None,
    correlation_id: UUID | None = None,
) -> AuditEvent:
    return AuditEvent.objects.create(
        event_type="identity." + name,
        entity_type=str(entity._meta.model_name),
        entity_id=entity.pk,
        institution_id=institution_id,
        actor_id=context.actor_id if context else actor_id,
        channel=context.channel if context else "web" if actor_id else "local_admin",
        correlation_id=(
            context.correlation_id
            if context
            else correlation_id
            or (UUID(request_correlation_id.get()) if request_correlation_id.get() else uuid4())
        ),
        metadata={"outcome": "success", **(metadata or {})},
    )


def security_event(
    name: str,
    *,
    successful: bool = False,
    actor_id: UUID | None = None,
    institution_id: UUID | None = None,
) -> None:
    # Called outside a failed business transaction; no account identifier is exposed.
    AuditEvent.objects.create(
        event_type="security." + name,
        entity_type="user" if actor_id else "system",
        entity_id=actor_id,
        actor_id=actor_id,
        institution_id=institution_id,
        correlation_id=UUID(request_correlation_id.get())
        if request_correlation_id.get()
        else uuid4(),
        channel="web",
        metadata={"outcome": "success" if successful else "failure", "reason_code": "policy"},
    )
