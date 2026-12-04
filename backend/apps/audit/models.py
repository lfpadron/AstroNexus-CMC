"""Append-only audit foundation with a PostgreSQL enforcement trigger."""

import json
import uuid
from typing import Any

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

ALLOWED_EVENTS = {"foundation.checked", "security.access_denied", "identity.created"}
ALLOWED_METADATA = {
    "outcome": {"success", "failure", "denied"},
    "reason_code": {"baseline", "policy", "validation"},
}


def validate_metadata(value: Any) -> None:
    if not isinstance(value, dict) or len(json.dumps(value, default=str)) > 512:
        raise ValidationError("Audit metadata must be a bounded object")
    for key, item in value.items():
        if (
            key not in ALLOWED_METADATA
            or not isinstance(item, str)
            or item not in ALLOWED_METADATA[key]
        ):
            raise ValidationError("Audit metadata contains an unapproved key or value")


class AuditEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    timestamp = models.DateTimeField(default=timezone.now, editable=False)
    event_type = models.CharField(max_length=64)
    actor_id = models.UUIDField(null=True, blank=True)
    institution_id = models.UUIDField(null=True, blank=True)
    entity_type = models.CharField(max_length=32, choices=[("system", "System"), ("user", "User")])
    entity_id = models.UUIDField(null=True, blank=True)
    correlation_id = models.UUIDField(default=uuid.uuid4)
    channel = models.CharField(
        max_length=16, choices=[("web", "Web"), ("api", "API"), ("system", "System")]
    )
    metadata = models.JSONField(default=dict, blank=True, validators=[validate_metadata])

    class Meta:
        ordering = ["timestamp", "id"]
        default_permissions = ("add", "view")
        constraints = [
            models.CheckConstraint(
                condition=models.Q(event_type__in=sorted(ALLOWED_EVENTS)),
                name="audit_event_type_allowed",
            ),
            models.CheckConstraint(
                condition=models.Q(channel__in=["web", "api", "system"]),
                name="audit_channel_allowed",
            ),
            models.CheckConstraint(
                condition=models.Q(entity_type__in=["system", "user"]),
                name="audit_entity_type_allowed",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        if self.event_type not in ALLOWED_EVENTS:
            raise ValidationError("Unregistered audit event type")

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self._state.adding:
            raise ValidationError("Audit events are append-only")
        self.full_clean()
        super().save(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        raise ValidationError("Audit events are append-only")
