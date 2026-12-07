"""Bounded audit metadata; profile/contact/administrative text is never copied."""

from typing import Any

from django.db.models import Model

from apps.audit.models import AuditEvent
from apps.identity.authorization import AccessContext
from apps.real_estate.services import digest


def fingerprint(entity: Model) -> str:
    return digest({field.name: getattr(entity, field.attname) for field in entity._meta.fields})


def registry_event(context: AccessContext, name: str, entity: Model, **metadata: Any) -> None:
    AuditEvent.objects.create(
        event_type="registry." + name,
        entity_type=str(entity._meta.model_name),
        entity_id=entity.pk,
        institution_id=context.institution_id,
        actor_id=context.actor_id,
        channel=context.channel,
        correlation_id=context.correlation_id,
        metadata={"outcome": "success", **metadata},
    )
