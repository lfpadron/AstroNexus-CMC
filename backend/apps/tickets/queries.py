"""Scoped queries retain complete histories after selecting distinct tickets."""

from collections import Counter
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime, time, timedelta
from statistics import mean
from typing import Any
from uuid import UUID

from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Exists, OuterRef, Prefetch, Q, QuerySet
from django.utils import timezone

from apps.identity.authorization import (
    AccessContext,
    current_period,
    require_permission,
)
from apps.identity.models import StaffAssignment

from .authorization import internal_visible, scope_filter, visible_tickets
from .models import (
    CLOSE_TYPES,
    PRIORITIES,
    STATES,
    ServiceTicket,
    TicketAssignment,
    TicketCycle,
    TicketNotification,
    TicketTransition,
)
from .services import MEXICO

DATE_MODES = {
    "created": "Creación",
    "last_transition": "Última transición",
    "closed": "Cierre",
    "any_transition": "Cualquier transición",
}
MAX_EXPORT_TICKETS = 5000
MAX_EXPORT_ROWS = 100000


@dataclass(frozen=True)
class TicketFilters:
    area: UUID | None = None
    state: str = ""
    priority: str = ""
    folio: str = ""
    floor: UUID | None = None
    office: UUID | None = None
    has_rebounds: bool | None = None
    close_type: str = ""
    date_mode: str = "created"
    date_from: date | None = None
    date_to: date | None = None

    def validate(self) -> None:
        if (
            self.state
            and self.state not in STATES
            or self.priority
            and self.priority not in PRIORITIES
            or self.close_type
            and self.close_type not in CLOSE_TYPES
            or self.date_mode not in DATE_MODES
            or len(self.folio) > 40
        ):
            raise ValidationError("Revise los filtros de estado, prioridad, cierre y fechas.")
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise ValidationError("La fecha inicial debe ser anterior o igual a la final.")

    def display(self) -> dict[str, Any]:
        return {
            key: value.isoformat()
            if isinstance(value, date)
            else str(value)
            if isinstance(value, UUID)
            else value
            for key, value in asdict(self).items()
        }


def select_tickets(
    context: AccessContext, filters: TicketFilters | None = None, *, permission: str | None = None
) -> QuerySet[ServiceTicket]:
    filters = filters or TicketFilters()
    filters.validate()
    query = visible_tickets(context)
    if permission:
        query = query.filter(scope_filter(require_permission(context, permission, collection=True)))
    for key, value in {
        "area_id": filters.area,
        "state": filters.state,
        "priority": filters.priority,
        "floor_id": filters.floor,
        "office_id": filters.office,
        "close_type": filters.close_type,
    }.items():
        if value:
            query = query.filter(**{key: value})
    if filters.folio:
        query = query.filter(folio__icontains=filters.folio)
    if filters.has_rebounds is not None:
        query = (
            query.filter(current_cycle_number__gt=0)
            if filters.has_rebounds
            else query.filter(current_cycle_number=0)
        )
    field = {
        "created": "opened_at",
        "last_transition": "last_transition_at",
        "closed": "closed_at",
        "any_transition": "occurred_at",
    }[filters.date_mode]
    bounds: dict[str, datetime] = {}
    if filters.date_from:
        bounds[field + "__gte"] = datetime.combine(filters.date_from, time.min, MEXICO)
    if filters.date_to:
        bounds[field + "__lt"] = datetime.combine(
            filters.date_to + timedelta(days=1), time.min, MEXICO
        )
    if filters.date_mode == "any_transition" and bounds:
        query = query.filter(
            Exists(TicketTransition.objects.filter(ticket_id=OuterRef("pk"), **bounds))
        )
    else:
        query = query.filter(**bounds)
    return query.order_by("opened_at", "folio", "id")


def histories(query: QuerySet[ServiceTicket]) -> QuerySet[ServiceTicket]:
    return query.prefetch_related(
        Prefetch(
            "cycles",
            queryset=TicketCycle.objects.select_related(
                "initial_area", "final_area", "rebound_actor__profile"
            ).order_by("number"),
        ),
        Prefetch(
            "transitions",
            queryset=TicketTransition.objects.select_related(
                "cycle", "actor__profile", "area"
            ).order_by("sequence"),
        ),
        Prefetch(
            "assignments",
            queryset=TicketAssignment.objects.select_related("membership__user__profile").order_by(
                "starts_at", "id"
            ),
        ),
    )


def active_primary() -> QuerySet[TicketAssignment]:
    staff = StaffAssignment.objects.filter(
        current_period(),
        membership_id=OuterRef("membership_id"),
        service_area_id=OuterRef("area_id"),
        company__is_active=True,
    )
    # Match the existing role scope as well as the person's temporal service assignment.
    from apps.identity.models import RoleAssignment

    roles = RoleAssignment.objects.filter(
        current_period(),
        membership_id=OuterRef("membership_id"),
        role__rolepermission__permission__code="ticket.claim",
        role__rolepermission__is_active=True,
    ).filter(
        Q(scope_type="institution")
        | Q(scope_type="service_area", scope_id=OuterRef("area_id"))
        | Q(scope_type="building", scope_id=OuterRef("ticket__building_id"))
    )
    return TicketAssignment.objects.filter(
        current_period("membership__"),
        ends_at__isnull=True,
        membership__user__is_active=True,
        membership__user__account_state="ACTIVE",
    ).filter(Exists(staff), Exists(roles))


def unassigned(query: QuerySet[ServiceTicket]) -> QuerySet[ServiceTicket]:
    return query.filter(state__in=["OPEN", "IN_PROGRESS"]).filter(
        ~Exists(active_primary().filter(ticket_id=OuterRef("pk")))
    )


def hours(start: datetime | None, end: datetime | None) -> float | None:
    return (end - start).total_seconds() / 3600 if start and end else None


def metrics(context: AccessContext, filters: TicketFilters | None = None) -> dict[str, Any]:
    query = select_tickets(context, filters, permission="ticket.supervise")
    if query.count() > MAX_EXPORT_TICKETS:
        raise ValidationError(
            "Acote los filtros a un máximo de 5000 tickets para calcular indicadores."
        )
    now = timezone.now()
    rows = list(histories(query))
    states = {key: 0 for key in STATES}
    priorities = {key: 0 for key in PRIORITIES}
    areas: Counter[str] = Counter()
    first_wait, first_resolution, final_resolution, ages = [], [], [], []
    cycles_total = rebounds = manual = automatic = 0
    for item in rows:
        cycles = list(item.cycles.all())
        states[item.state] += 1
        priorities[item.priority] += 1
        areas[item.area.name] += 1
        cycles_total += len(cycles)
        rebounds += item.current_cycle_number
        if cycles:
            wait = hours(item.opened_at, cycles[0].in_progress_at)
            first = hours(item.opened_at, cycles[0].resolved_at)
            final = (
                hours(item.opened_at, cycles[-1].resolved_at) if item.state == "CLOSED" else None
            )
            if wait is not None:
                first_wait.append(wait)
            if first is not None:
                first_resolution.append(first)
            if final is not None:
                final_resolution.append(final)
        if item.state not in {"CLOSED", "CANCELLED"}:
            ages.append(hours(item.opened_at, now))
        manual += item.close_type == "MANUAL_ACCEPTANCE"
        automatic += item.close_type == "AUTO_TIMEOUT"

    def average(values: list[Any]) -> float | None:
        return mean(values) if values else None

    total = len(rows)
    closed = states["CLOSED"]
    return {
        "unique_tickets": total,
        "cycles": cycles_total,
        "rebounds": rebounds,
        "states": states,
        "priorities": priorities,
        "areas": dict(areas),
        "unassigned": unassigned(query).count(),
        "manual_closures": manual,
        "automatic_closures": automatic,
        "closed_share": closed / total if total else None,
        "manual_acceptance_share": manual / closed if closed else None,
        "average_wait_hours": average(first_wait),
        "average_first_resolution_hours": average(first_resolution),
        "average_final_resolution_hours": average(final_resolution),
        "average_pending_age_hours": average(ages),
        "definitions": {
            "closed_share": "Cerrados / tickets únicos. Cancelados permanecen en el denominador.",
            "manual_acceptance_share": (
                "Aceptaciones explícitas / cerrados. Vencimiento no equivale a satisfacción."
            ),
            "duration": "Horas transcurridas, sin SLA ni clasificación de empleados.",
            "missing": "Sin observaciones se informa null, no cero ni 100 %.",
        },
        "generated_at_utc": now.astimezone(UTC).isoformat(),
    }


def notifications(context: AccessContext) -> QuerySet[TicketNotification]:
    tickets = visible_tickets(context)
    return (
        TicketNotification.objects.filter(ticket__in=tickets)
        .exclude(kind="UNASSIGNED_REMINDER", ticket__in=tickets.exclude(id__in=unassigned(tickets)))
        .select_related("ticket", "cycle")
        .order_by("-occurred_at", "-id")
    )


def detail(context: AccessContext, identifier: UUID) -> dict[str, Any]:
    item = histories(visible_tickets(context)).filter(id=identifier).first()
    if not item:
        raise PermissionDenied("Ticket fuera del ámbito autorizado.")
    private = internal_visible(context, item)
    entries = item.entries.select_related("actor__profile", "cycle").order_by("occurred_at", "id")
    evidence = (
        item.attachments.select_related("upload", "entry", "cycle")
        .filter(restricted_at__isnull=True)
        .order_by("published_at", "id")
    )
    if not private:
        entries = entries.exclude(visibility="INTERNAL")
        evidence = evidence.exclude(visibility="INTERNAL")
    visible = visible_tickets(context)
    relations = (
        item.outgoing_relations.filter(target__in=visible)
        .select_related("target")
        .order_by("occurred_at", "id")
    )
    return {
        "ticket": item,
        "cycles": list(item.cycles.all()),
        "transitions": list(item.transitions.all()),
        "assignments": list(item.assignments.all()),
        "entries": entries,
        "attachments": evidence,
        "relations": relations,
        "information_requests": item.information_requests.select_related(
            "question", "response"
        ).order_by("created_at", "id"),
        "internal_visible": private,
    }
