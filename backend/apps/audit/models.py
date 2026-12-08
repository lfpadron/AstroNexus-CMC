"""Append-only audit foundation with a PostgreSQL enforcement trigger."""

import json
import re
import uuid
from typing import Any

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

REAL_ESTATE_EVENTS = {
    *(
        f"real_estate.{kind}.created"
        for kind in ["institution", "campus", "building", "floor", "office"]
    ),
    "real_estate.entity.updated",
    "real_estate.entity.activated",
    "real_estate.entity.deactivated",
    "real_estate.office.renamed",
    "real_estate.office.moved",
    "real_estate.import.applied",
    "real_estate.export.completed",
    "real_estate.template.generated",
}
IDENTITY_EVENTS = {
    "identity." + value
    for value in [
        "invitation.issued",
        "invitation.revoked",
        "invitation.consumed",
        "account.activated",
        "account.suspended",
        "account.reactivated",
        "account.deactivated",
        "profile.updated",
        "contact.created",
        "contact.updated",
        "membership.updated",
        "role.assigned",
        "role.revoked",
        "password.changed",
        "password.recovered",
        "email.change_requested",
        "email.changed",
        "mfa.enabled",
        "mfa.disabled",
        "mfa.recovered",
        "mfa.codes_regenerated",
        "session.revoked",
        "admin.appointment_created",
        "admin.appointment_ended",
        "admin.duty_scheduled",
        "admin.duty_changed",
        "admin.duty_cancelled",
        "admin.emergency_recovery",
        "company.created",
        "company.updated",
        "service_area.created",
        "service_area.updated",
        "specialty.created",
        "specialty.updated",
        "staff.assigned",
        "staff.ended",
        "policy.seeded",
    ]
}
SECURITY_EVENTS = {
    "security.login.failed",
    "security.login.succeeded",
    "security.login.throttled",
    "security.mfa.failed",
    "security.recovery.requested",
    "security.token.rejected",
}
REGISTRY_EVENTS = {
    "registry." + name
    for name in [
        "person.created",
        "person.updated",
        "person.account_linked",
        "legal_entity.created",
        "legal_entity.updated",
        "ownership.created",
        "ownership.ended",
        "ownership.corrected",
        "representation.created",
        "representation.changed",
        "representation.ended",
        "occupancy.created",
        "occupancy.ended",
        "occupancy.corrected",
        "committee.appointment_created",
        "committee.appointment_ended",
        "committee.appointment_corrected",
        "import.applied",
        "export.completed",
        "template.generated",
        "directory.preferences_changed",
    ]
}
TICKET_EVENTS = {
    "ticket." + name
    for name in [
        "created",
        "cycle_created",
        "assigned",
        "transferred",
        "reclassified",
        "entry_added",
        "information_requested",
        "information_responded",
        "information_finished",
        "attachment_staged",
        "attachment_registered",
        "attachment_restricted",
        "resolved",
        "rebounded",
        "closed_manually",
        "closed_automatically",
        "cancelled",
        "related",
        "exported",
        "area_updated",
        "mandate_created",
        "mandate_ended",
        "policy_updated",
    ]
}
ENTITY_TYPES = [
    "documentcategory",
    "documentcategorypolicy",
    "document",
    "documentdraft",
    "documentdraftrevision",
    "documentfile",
    "documentapproval",
    "documentversion",
    "documentaudience",
    "documentreadingrequirement",
    "documentlifecycleevent",
    "documentrestriction",
    "documentaccessevent",
    "documentacknowledgement",
    "documentrecipientsnapshot",
    "documentsearchprojection",
    "filescanresult",
    "system",
    "user",
    "institution",
    "campus",
    "building",
    "floor",
    "office",
    "personprofile",
    "contactmethod",
    "institutionmembership",
    "roleassignment",
    "company",
    "servicearea",
    "specialty",
    "staffassignment",
    "professionalprofile",
    "invitation",
    "accounttoken",
    "mfacredential",
    "portalsession",
    "administratorappointment",
    "administratordutyperiod",
    "personrecord",
    "legalentity",
    "officeownership",
    "legalrepresentation",
    "officeassignment",
    "committeeappointment",
    "registryimportreview",
    "directoryvisibilitypreference",
    "serviceticket",
    "ticketcycle",
    "ticketentry",
    "ticketinformationrequest",
    "ticketrelation",
    "ticketattachment",
    "stagedattachment",
    "ticketmandate",
    "ticketpolicy",
]
ALLOWED_EVENTS = (
    {
        "foundation.checked",
        "security.access_denied",
        "identity.created",
    }
    | REAL_ESTATE_EVENTS
    | IDENTITY_EVENTS
    | SECURITY_EVENTS
    | REGISTRY_EVENTS
    | TICKET_EVENTS
    | {
        "document." + name
        for name in (
            "category_created",
            "category_changed",
            "policy_changed",
            "draft_created",
            "draft_edited",
            "file_staged",
            "file_rejected",
            "file_previewed",
            "submitted",
            "withdrawn",
            "approved",
            "rejected",
            "scheduled",
            "schedule_cancelled",
            "published",
            "superseded",
            "revoked",
            "restricted",
            "discarded",
            "accessed",
            "downloaded",
            "acknowledged",
            "exported",
            "search_rebuilt",
        )
    }
    | {"file.scan_completed"}
)
ALLOWED_METADATA = {
    "outcome": {"success", "failure", "denied"},
    "reason_code": {"baseline", "policy", "validation"},
}


def valid_export_filters(value: Any) -> bool:
    """Closed, bounded filter vocabulary; never persist arbitrary search text."""
    if not isinstance(value, dict) or not value:
        return False
    patterns = {
        **dict.fromkeys(
            ["area", "floor", "office"],
            r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}",
        ),
        "folio_hash": r"[0-9a-f]{64}",
        "state": r"OPEN|IN_PROGRESS|RESOLVED|CLOSED|CANCELLED",
        "priority": r"LOW|NORMAL|HIGH|CRITICAL",
        "close_type": r"MANUAL_ACCEPTANCE|AUTO_TIMEOUT",
        "date_mode": r"created|last_transition|closed|any_transition",
        "date_from": r"[0-9]{4}-[0-9]{2}-[0-9]{2}",
        "date_to": r"[0-9]{4}-[0-9]{2}-[0-9]{2}",
    }
    return all(
        type(item) is bool
        if key == "has_rebounds"
        else key in patterns and isinstance(item, str) and bool(re.fullmatch(patterns[key], item))
        for key, item in value.items()
    )


def valid_document_export_filters(value: Any) -> bool:
    if not isinstance(value, dict) or not value:
        return False
    patterns = {
        **dict.fromkeys(
            ["category", "document", "version", "user", "office", "building", "floor"],
            r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}",
        ),
        **dict.fromkeys(
            ["date_from", "date_to", "period_start", "period_end"], r"[0-9]{4}-[0-9]{2}-[0-9]{2}"
        ),
        "status": r"ACKNOWLEDGED|PENDING|HISTORICAL",
        "event": r"DOCUMENT_ACCESSED|DOCUMENT_DOWNLOADED|ACKNOWLEDGED",
    }
    return all(
        type(item) is bool
        if key in {"nominal", "history"}
        else key in patterns and isinstance(item, str) and bool(re.fullmatch(patterns[key], item))
        for key, item in value.items()
    )


def validate_metadata(value: Any) -> None:
    if (
        not isinstance(value, dict)
        or len(json.dumps(value, ensure_ascii=False, default=str).encode()) > 512
    ):
        raise ValidationError("Audit metadata must be a bounded object")
    for key, item in value.items():
        valid = key in ALLOWED_METADATA and isinstance(item, str) and item in ALLOWED_METADATA[key]
        if key in {"before_hash", "after_hash", "file_hash", "plan_hash"}:
            valid = isinstance(item, str) and bool(re.fullmatch("[0-9a-f]{64}", item))
        elif key in {"old_code", "new_code"}:
            valid = isinstance(item, str) and 1 <= len(item) <= 32 and item.isprintable()
        elif key in {"old_floor", "new_floor"}:
            valid = isinstance(item, str) and bool(
                re.fullmatch("[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", item)
            )
        elif key in {"old_active", "new_active"}:
            valid = type(item) is bool
        elif key in {"created", "updated", "unchanged"}:
            valid = type(item) is int and 0 <= item <= 5000
        elif key == "fields":
            valid = (
                isinstance(item, list)
                and 1 <= len(item) <= 4
                and all(
                    isinstance(field, str)
                    and field in {"name", "address", "sort_order", "description"}
                    for field in item
                )
            )
        elif key in {"cycles", "transitions", "relationships"}:
            valid = type(item) is int and 0 <= item <= 100000
        elif key == "filters":
            valid = valid_export_filters(item)
        elif key == "doc_filters":
            valid = valid_document_export_filters(item)
        if not valid:
            raise ValidationError("Audit metadata contains an unapproved key or value")


class AuditEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    timestamp = models.DateTimeField(default=timezone.now, editable=False)
    event_type = models.CharField(max_length=64)
    actor_id = models.UUIDField(null=True, blank=True)
    institution_id = models.UUIDField(null=True, blank=True)
    entity_type = models.CharField(
        max_length=32,
        choices=[(kind, kind) for kind in ENTITY_TYPES],
    )
    entity_id = models.UUIDField(null=True, blank=True)
    correlation_id = models.UUIDField(default=uuid.uuid4)
    channel = models.CharField(
        max_length=16,
        choices=[
            ("web", "Web"),
            ("api", "API"),
            ("system", "System"),
            ("local_admin", "Administración local"),
        ],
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
                condition=models.Q(channel__in=["web", "api", "system", "local_admin"]),
                name="audit_channel_allowed",
            ),
            models.CheckConstraint(
                condition=models.Q(entity_type__in=ENTITY_TYPES),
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
