"""Permanent tickets, temporal cycles and private append-only business history."""

import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.identity.models import Record

STATES = {
    "OPEN": "Abierto",
    "IN_PROGRESS": "En atención",
    "RESOLVED": "Atendido",
    "CLOSED": "Cerrado",
    "CANCELLED": "Cancelado",
}
PRIORITIES = {"LOW": "Baja", "NORMAL": "Normal", "HIGH": "Alta", "CRITICAL": "Crítica"}
VISIBILITY = {"REQUESTER_VISIBLE": "Visible para participantes", "INTERNAL": "Nota interna"}
LOCATION_KINDS = {
    "OFFICE": "Consultorio",
    "FLOOR": "Piso",
    "COMMON": "Área común",
    "BUILDING": "Torre",
    "GENERAL": "General",
}
CLOSE_TYPES = {
    "MANUAL_ACCEPTANCE": "Aceptación del solicitante",
    "AUTO_TIMEOUT": "Vencimiento sin aceptación explícita",
}
ENTRY_TYPES = (
    "ADDITIONAL",
    "PROGRESS",
    "INTERNAL_NOTE",
    "INFORMATION_REQUEST",
    "INFORMATION_RESPONSE",
    "INFORMATION_FINISHED",
    "ASSIGNMENT",
    "TRANSFER",
    "PRIORITY",
    "RESOLUTION",
    "REBOUND",
    "CLOSURE",
    "CANCELLATION",
    "ATTACHMENT",
    "RESTRICTION",
    "RELATION",
)
TRANSITIONS = (
    "CREATED",
    "CLAIMED",
    "RESOLVED",
    "REBOUNDED",
    "MANUAL_ACCEPTANCE",
    "AUTO_TIMEOUT",
    "CANCELLED",
)
TRANSITION_LABELS = {
    "CREATED": "Creación",
    "CLAIMED": "Entrada a atención",
    "RESOLVED": "Solución registrada",
    "REBOUNDED": "Rebote",
    "MANUAL_ACCEPTANCE": "Aceptación explícita",
    "AUTO_TIMEOUT": "Vencimiento sin aceptación explícita",
    "CANCELLED": "Cancelación",
}
CYCLE_RESULTS = {
    "ACTIVE": "Activo",
    "REBOUNCED": "Rebotado",
    "CLOSED": "Cerrado",
    "CANCELLED": "Cancelado",
}


def choice_check(field: str, values: object, name: str) -> models.CheckConstraint:
    return models.CheckConstraint(condition=models.Q(**{field + "__in": values}), name=name)


class InstitutionalRecord(Record):
    institution = models.ForeignKey("real_estate.Institution", on_delete=models.PROTECT)

    class Meta(Record.Meta):
        abstract = True


class TicketPolicy(InstitutionalRecord):
    folio_prefix = models.CharField(max_length=12, default="CMC")
    reminder_hours = models.PositiveIntegerField(default=24)
    recurrence_threshold = models.PositiveIntegerField(default=2)
    attachment_total_bytes = models.PositiveBigIntegerField(default=100 * 1024 * 1024)

    class Meta(InstitutionalRecord.Meta):
        constraints = [
            models.UniqueConstraint(fields=["institution"], name="ticket_policy_institution")
        ]


class TicketSequence(InstitutionalRecord):
    year = models.PositiveIntegerField()
    last_number = models.PositiveBigIntegerField(default=0)

    class Meta(InstitutionalRecord.Meta):
        constraints = [
            models.UniqueConstraint(fields=["institution", "year"], name="ticket_sequence_year")
        ]


class ServiceTicket(InstitutionalRecord):
    folio = models.CharField(max_length=40)
    folio_year = models.PositiveIntegerField()
    folio_number = models.PositiveBigIntegerField()
    creator = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_tickets"
    )
    requester = models.ForeignKey(
        "real_estate_relationships.PersonRecord", null=True, blank=True, on_delete=models.PROTECT
    )
    represented_entity = models.ForeignKey(
        "real_estate_relationships.LegalEntity", null=True, blank=True, on_delete=models.PROTECT
    )
    representation = models.ForeignKey(
        "real_estate_relationships.LegalRepresentation",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
    )
    mandate = models.ForeignKey("TicketMandate", null=True, blank=True, on_delete=models.PROTECT)
    authorization_snapshot = models.JSONField(default=dict)
    request_key = models.UUIDField(default=uuid.uuid4)
    request_hash = models.CharField(max_length=64)
    title = models.CharField(max_length=180)
    description = models.TextField(max_length=8000)
    requested_area = models.ForeignKey(
        "identity.ServiceArea", on_delete=models.PROTECT, related_name="requested_tickets"
    )
    area = models.ForeignKey(
        "identity.ServiceArea", on_delete=models.PROTECT, related_name="tickets"
    )
    initial_priority = models.CharField(
        max_length=8, choices=list(PRIORITIES.items()), default="NORMAL"
    )
    priority = models.CharField(max_length=8, choices=list(PRIORITIES.items()), default="NORMAL")
    location_kind = models.CharField(max_length=8, choices=list(LOCATION_KINDS.items()))
    office = models.ForeignKey(
        "real_estate.Office", null=True, blank=True, on_delete=models.PROTECT
    )
    floor = models.ForeignKey("real_estate.Floor", null=True, blank=True, on_delete=models.PROTECT)
    building = models.ForeignKey(
        "real_estate.Building", null=True, blank=True, on_delete=models.PROTECT
    )
    location_snapshot = models.JSONField()
    state = models.CharField(max_length=16, choices=list(STATES.items()), default="OPEN")
    current_cycle_number = models.PositiveIntegerField(default=0)
    transition_sequence = models.PositiveIntegerField(default=1)
    version = models.PositiveIntegerField(default=1)
    opened_at = models.DateTimeField(default=timezone.now)
    last_transition_at = models.DateTimeField(default=timezone.now)
    close_deadline = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    close_type = models.CharField(max_length=20, blank=True, choices=list(CLOSE_TYPES.items()))

    class Meta(InstitutionalRecord.Meta):
        constraints = [
            models.UniqueConstraint(fields=["institution", "folio"], name="ticket_folio_unique"),
            models.UniqueConstraint(
                fields=["institution", "folio_year", "folio_number"],
                name="ticket_folio_sequence_unique",
            ),
            models.UniqueConstraint(
                fields=["institution", "creator", "request_key"], name="ticket_request_idempotent"
            ),
            choice_check("state", list(STATES), "ticket_state_allowed"),
            choice_check("priority", list(PRIORITIES), "ticket_priority_allowed"),
            choice_check("initial_priority", list(PRIORITIES), "ticket_initial_priority"),
            choice_check("location_kind", list(LOCATION_KINDS), "ticket_location_allowed"),
            models.CheckConstraint(
                condition=models.Q(representation__isnull=True, represented_entity__isnull=True)
                | models.Q(representation__isnull=False, represented_entity__isnull=False),
                name="ticket_representation_pair",
            ),
        ]
        indexes = [
            models.Index(fields=["institution", "area", "state", "opened_at"]),
            models.Index(fields=["institution", "creator", "opened_at"]),
            models.Index(fields=["state", "close_deadline"]),
        ]
        ordering = ["-opened_at", "id"]


class TicketCycle(InstitutionalRecord):
    ticket = models.ForeignKey(ServiceTicket, on_delete=models.PROTECT, related_name="cycles")
    number = models.PositiveIntegerField()
    previous = models.OneToOneField("self", null=True, blank=True, on_delete=models.PROTECT)
    started_at = models.DateTimeField()
    in_progress_at = models.DateTimeField(null=True, blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    close_deadline = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    close_type = models.CharField(max_length=20, blank=True, choices=list(CLOSE_TYPES.items()))
    result = models.CharField(
        max_length=12,
        default="ACTIVE",
        choices=list(CYCLE_RESULTS.items()),
    )
    initial_area = models.ForeignKey(
        "identity.ServiceArea", on_delete=models.PROTECT, related_name="initial_ticket_cycles"
    )
    final_area = models.ForeignKey(
        "identity.ServiceArea", on_delete=models.PROTECT, related_name="final_ticket_cycles"
    )
    rebound_reason = models.TextField(max_length=4000, blank=True)
    rebound_actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT
    )

    class Meta(InstitutionalRecord.Meta):
        ordering = ["ticket_id", "number"]
        constraints = [
            models.UniqueConstraint(fields=["ticket", "number"], name="ticket_cycle_number"),
            models.UniqueConstraint(
                fields=["ticket"],
                condition=models.Q(result="ACTIVE"),
                name="ticket_one_active_cycle",
            ),
            choice_check(
                "result", ["ACTIVE", "REBOUNCED", "CLOSED", "CANCELLED"], "ticket_cycle_result"
            ),
        ]


class TicketTransition(InstitutionalRecord):
    ticket = models.ForeignKey(ServiceTicket, on_delete=models.PROTECT, related_name="transitions")
    cycle = models.ForeignKey(TicketCycle, on_delete=models.PROTECT, related_name="transitions")
    sequence = models.PositiveIntegerField()
    occurred_at = models.DateTimeField()
    before_state = models.CharField(max_length=16, blank=True)
    after_state = models.CharField(max_length=16, choices=list(STATES.items()))
    kind = models.CharField(max_length=20, choices=list(TRANSITION_LABELS.items()))
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT
    )
    actor_kind = models.CharField(
        max_length=6, choices=[("HUMAN", "Persona"), ("SYSTEM", "Sistema")]
    )
    area = models.ForeignKey("identity.ServiceArea", on_delete=models.PROTECT)
    reason = models.TextField(max_length=4000, blank=True)
    correlation_id = models.UUIDField(default=uuid.uuid4)

    class Meta(InstitutionalRecord.Meta):
        ordering = ["ticket_id", "sequence"]
        constraints = [
            models.UniqueConstraint(
                fields=["ticket", "sequence"], name="ticket_transition_sequence"
            ),
            choice_check("kind", TRANSITIONS, "ticket_transition_kind"),
            models.CheckConstraint(
                condition=models.Q(actor_kind="HUMAN", actor__isnull=False)
                | models.Q(actor_kind="SYSTEM", actor__isnull=True, kind="AUTO_TIMEOUT"),
                name="ticket_transition_actor",
            ),
        ]


class TicketAssignment(InstitutionalRecord):
    ticket = models.ForeignKey(ServiceTicket, on_delete=models.PROTECT, related_name="assignments")
    cycle = models.ForeignKey(TicketCycle, on_delete=models.PROTECT)
    area = models.ForeignKey("identity.ServiceArea", on_delete=models.PROTECT)
    membership = models.ForeignKey("identity.InstitutionMembership", on_delete=models.PROTECT)
    assigned_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField(null=True, blank=True)
    reason = models.CharField(max_length=1000)

    class Meta(InstitutionalRecord.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["ticket"],
                condition=models.Q(ends_at__isnull=True),
                name="ticket_one_primary_assignment",
            ),
            models.CheckConstraint(
                condition=models.Q(ends_at__isnull=True)
                | models.Q(ends_at__gte=models.F("starts_at")),
                name="ticket_assignment_interval",
            ),
        ]


class TicketEntry(InstitutionalRecord):
    ticket = models.ForeignKey(ServiceTicket, on_delete=models.PROTECT, related_name="entries")
    cycle = models.ForeignKey(TicketCycle, on_delete=models.PROTECT, related_name="entries")
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT
    )
    kind = models.CharField(max_length=24, choices=[(x, x) for x in ENTRY_TYPES])
    visibility = models.CharField(
        max_length=20, choices=list(VISIBILITY.items()), default="REQUESTER_VISIBLE"
    )
    text = models.TextField(max_length=8000)
    occurred_at = models.DateTimeField()
    metadata = models.JSONField(default=dict)

    class Meta(InstitutionalRecord.Meta):
        ordering = ["occurred_at", "id"]
        constraints = [
            choice_check("kind", ENTRY_TYPES, "ticket_entry_kind"),
            choice_check("visibility", list(VISIBILITY), "ticket_entry_visibility"),
        ]


class TicketInformationRequest(InstitutionalRecord):
    ticket = models.ForeignKey(
        ServiceTicket, on_delete=models.PROTECT, related_name="information_requests"
    )
    cycle = models.ForeignKey(TicketCycle, on_delete=models.PROTECT)
    question = models.OneToOneField(
        TicketEntry, on_delete=models.PROTECT, related_name="information_question"
    )
    response = models.OneToOneField(
        TicketEntry,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="information_response",
    )
    expires_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT
    )


class TicketRelation(InstitutionalRecord):
    source = models.ForeignKey(
        ServiceTicket, on_delete=models.PROTECT, related_name="outgoing_relations"
    )
    target = models.ForeignKey(
        ServiceTicket, on_delete=models.PROTECT, related_name="incoming_relations"
    )
    kind = models.CharField(
        max_length=16, choices=[(x, x) for x in ["DUPLICATE_OF", "RELATED_TO", "RECURRENCE_OF"]]
    )
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    reason = models.CharField(max_length=1000)
    occurred_at = models.DateTimeField()

    class Meta(InstitutionalRecord.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["source", "target", "kind"], name="ticket_relation_unique"
            ),
            models.CheckConstraint(
                condition=~models.Q(source=models.F("target")), name="ticket_relation_not_self"
            ),
            choice_check(
                "kind", ["DUPLICATE_OF", "RELATED_TO", "RECURRENCE_OF"], "ticket_relation_kind"
            ),
        ]


class TicketNotification(InstitutionalRecord):
    ticket = models.ForeignKey(
        ServiceTicket, on_delete=models.PROTECT, related_name="notifications"
    )
    cycle = models.ForeignKey(TicketCycle, on_delete=models.PROTECT)
    kind = models.CharField(max_length=24)
    deduplication_key = models.CharField(max_length=100)
    occurred_at = models.DateTimeField()

    class Meta(InstitutionalRecord.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["ticket", "deduplication_key"], name="ticket_notification_once"
            )
        ]


class StagedAttachment(InstitutionalRecord):
    ticket = models.ForeignKey(ServiceTicket, on_delete=models.PROTECT)
    cycle = models.ForeignKey(TicketCycle, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    visibility = models.CharField(max_length=20, choices=list(VISIBILITY.items()))
    original_name = models.CharField(max_length=150)
    media_type = models.CharField(max_length=40)
    original_bytes = models.PositiveIntegerField()
    sanitized_bytes = models.PositiveIntegerField()
    original_hash = models.CharField(max_length=64)
    sanitized_hash = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    consumed_at = models.DateTimeField(null=True, blank=True)
    validation_state = models.CharField(max_length=16, default="SYNTHETIC_ONLY")


class TicketAttachment(InstitutionalRecord):
    ticket = models.ForeignKey(ServiceTicket, on_delete=models.PROTECT, related_name="attachments")
    cycle = models.ForeignKey(TicketCycle, on_delete=models.PROTECT)
    entry = models.ForeignKey(TicketEntry, on_delete=models.PROTECT, related_name="attachments")
    upload = models.OneToOneField(StagedAttachment, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    visibility = models.CharField(max_length=20, choices=list(VISIBILITY.items()))
    published_at = models.DateTimeField()
    restricted_at = models.DateTimeField(null=True, blank=True)
    restricted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="restricted_ticket_attachments",
    )
    restriction_reason = models.CharField(max_length=1000, blank=True)


class TicketMandate(InstitutionalRecord):
    """Explicit person-specific delegation; no existing personal equivalent is available."""

    membership = models.ForeignKey("identity.InstitutionMembership", on_delete=models.PROTECT)
    person = models.ForeignKey("real_estate_relationships.PersonRecord", on_delete=models.PROTECT)
    office = models.ForeignKey(
        "real_estate.Office", null=True, blank=True, on_delete=models.PROTECT
    )
    powers = models.JSONField()
    starts_at = models.DateTimeField(default=timezone.now)
    ends_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    granted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    reason = models.CharField(max_length=1000)

    class Meta(InstitutionalRecord.Meta):
        constraints = [
            models.CheckConstraint(
                condition=models.Q(ends_at__isnull=True)
                | models.Q(ends_at__gt=models.F("starts_at")),
                name="ticket_mandate_interval",
            )
        ]
