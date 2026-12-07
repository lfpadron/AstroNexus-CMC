"""Transactional ticket commands. All clocks and actor identities are server controlled."""

import re
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Model
from django.utils import timezone

from apps.audit.models import AuditEvent
from apps.identity.authorization import (
    AccessContext,
    authorized,
    identity_transaction,
    require_permission,
)
from apps.identity.models import InstitutionMembership, ServiceArea
from apps.real_estate.models import Building, Floor
from apps.real_estate.queries import EFFECTIVE_OFFICE, office_query
from apps.real_estate.services import digest
from apps.real_estate_relationships.authorization import resolve_offices

from .authorization import (
    TicketConflict,
    is_requester,
    mandate_valid,
    own_person,
    representation_valid,
    require_ticket,
    staff_member,
    ticket_transaction,
    visible_tickets,
)
from .models import (
    PRIORITIES,
    ServiceTicket,
    TicketAssignment,
    TicketCycle,
    TicketEntry,
    TicketInformationRequest,
    TicketNotification,
    TicketPolicy,
    TicketRelation,
    TicketSequence,
    TicketTransition,
)

MEXICO = ZoneInfo("America/Mexico_City")


def text(value: str, *, limit: int = 4000, required: bool = True) -> str:
    value = value.strip()
    if (
        len(value) > limit
        or (required and not value)
        or any(ord(c) < 32 and c not in "\n\t\r" for c in value)
    ):
        raise ValidationError(f"Indique texto válido de hasta {limit} caracteres.")
    return value


def event(
    context: AccessContext | None,
    name: str,
    entity: Model,
    *,
    institution_id: UUID,
    correlation: UUID | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    AuditEvent.objects.create(
        event_type="ticket." + name,
        actor_id=context.actor_id if context else None,
        institution_id=institution_id,
        entity_type=str(entity._meta.model_name),
        entity_id=entity.pk,
        correlation_id=context.correlation_id if context else correlation or uuid4(),
        channel=context.channel if context else "system",
        metadata={"outcome": "success", **(metadata or {})},
    )


def cycle_for(ticket: ServiceTicket) -> TicketCycle:
    return TicketCycle.objects.get(ticket=ticket, number=ticket.current_cycle_number)


def notify(ticket: ServiceTicket, kind: str, *, key: str | None = None) -> None:
    TicketNotification.objects.get_or_create(
        ticket=ticket,
        deduplication_key=key or f"{ticket.version}:{kind}",
        defaults={
            "institution_id": ticket.institution_id,
            "cycle": cycle_for(ticket),
            "kind": kind,
            "occurred_at": timezone.now(),
        },
    )


def entry(
    context: AccessContext | None,
    ticket: ServiceTicket,
    kind: str,
    content: str,
    *,
    visibility: str = "REQUESTER_VISIBLE",
    metadata: dict[str, Any] | None = None,
) -> TicketEntry:
    item = TicketEntry.objects.create(
        institution_id=ticket.institution_id,
        ticket=ticket,
        cycle=cycle_for(ticket),
        actor_id=context.actor_id if context else None,
        kind=kind,
        visibility=visibility,
        text=text(content, limit=8000),
        occurred_at=timezone.now(),
        metadata=metadata or {},
    )
    return item


def bump(ticket: ServiceTicket) -> None:
    ticket.version += 1
    ticket.save()


def transition(
    context: AccessContext | None,
    ticket: ServiceTicket,
    state: str,
    kind: str,
    reason: str,
    *,
    at: datetime,
) -> None:
    before = ticket.state
    ticket.state = state
    ticket.transition_sequence += 1
    ticket.last_transition_at = at
    bump(ticket)
    TicketTransition.objects.create(
        institution_id=ticket.institution_id,
        ticket=ticket,
        cycle=cycle_for(ticket),
        sequence=ticket.transition_sequence,
        occurred_at=at,
        before_state=before,
        after_state=state,
        kind=kind,
        actor_id=context.actor_id if context else None,
        actor_kind="HUMAN" if context else "SYSTEM",
        area=ticket.area,
        reason=reason,
        correlation_id=context.correlation_id if context else uuid4(),
    )


def location(
    context: AccessContext,
    kind: str,
    identifier: UUID | None,
    description: str,
    *,
    representation_id: UUID | None = None,
    mandate_id: UUID | None = None,
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "location_kind": kind,
        "office_id": None,
        "floor_id": None,
        "building_id": None,
    }
    snapshot: dict[str, Any] = {"kind": kind}
    building = None
    if kind in {"OFFICE", "FLOOR", "BUILDING", "COMMON"} and identifier is None:
        raise ValidationError("Seleccione una ubicación institucional.")
    if kind == "OFFICE":
        assert identifier is not None
        office = (
            office_query()
            .filter(
                EFFECTIVE_OFFICE,
                id=identifier,
                building__campus__institution_id=context.institution_id,
            )
            .first()
        )
        if not office:
            raise PermissionDenied("Consultorio no disponible para esta operación.")
        if representation_id:
            representation_valid(context, representation_id, office.id, "TICKET_CREATE")
        elif mandate_id:
            mandate_valid(context, mandate_id, office.id, "TICKET_CREATE")
        elif not any(
            access.office.id == office.id
            and any(reason.kind != "REPRESENTATIVE" for reason in access.reasons)
            for access in resolve_offices(context)
        ):
            raise PermissionDenied(
                "Se requiere titularidad, ocupación o facultad expresa de tickets."
            )
        building = office.building
        result.update(office_id=office.id, floor_id=office.floor_id, building_id=office.building_id)
        snapshot.update(
            office_id=str(office.id),
            identifier=office.identifier,
            office_description=office.description,
            floor_id=str(office.floor_id),
            floor=office.floor.name,
        )
    elif kind in {"FLOOR", "BUILDING", "COMMON"}:
        assert identifier is not None
        if kind == "FLOOR":
            floor = (
                Floor.objects.select_related("building__campus__institution")
                .filter(
                    id=identifier,
                    building__campus__institution_id=context.institution_id,
                    is_active=True,
                    building__is_active=True,
                    building__campus__is_active=True,
                )
                .first()
            )
            if not floor:
                raise ValidationError("Seleccione un piso activo de esta institución.")
            building = floor.building
            result["floor_id"] = floor.id
            snapshot.update(floor_id=str(floor.id), floor=floor.name)
        else:
            building = (
                Building.objects.select_related("campus__institution")
                .filter(
                    id=identifier,
                    campus__institution_id=context.institution_id,
                    is_active=True,
                    campus__is_active=True,
                )
                .first()
            )
            if not building:
                raise ValidationError("Seleccione una torre activa de esta institución.")
        result["building_id"] = building.id
        if kind == "COMMON":
            snapshot["description"] = text(description, limit=500)
    elif kind == "GENERAL":
        if identifier:
            raise ValidationError("La ubicación general no admite un identificador ajeno.")
        snapshot["description"] = text(description, limit=500)
    else:
        raise ValidationError("Seleccione un tipo de ubicación definido.")
    if building:
        snapshot.update(
            building_id=str(building.id),
            building=building.name,
            campus_id=str(building.campus_id),
            campus=building.campus.name,
        )
    result["location_snapshot"] = snapshot
    return result


def create_ticket(
    context: AccessContext,
    *,
    request_key: UUID,
    title: str,
    description: str,
    area_id: UUID,
    priority: str = "NORMAL",
    location_kind: str = "GENERAL",
    location_id: UUID | None = None,
    location_description: str = "",
    representation_id: UUID | None = None,
    mandate_id: UUID | None = None,
) -> ServiceTicket:
    title, description = text(title, limit=180), text(description, limit=8000)
    if priority not in PRIORITIES or representation_id and mandate_id:
        raise ValidationError("Revise prioridad y representación.")
    request_hash = digest(
        {
            "title": title,
            "description": description,
            "area": area_id,
            "priority": priority,
            "kind": location_kind,
            "location": location_id,
            "description_location": location_description,
            "representation": representation_id,
            "mandate": mandate_id,
        }
    )
    with authorized(context, "ticket.create", collection=True):
        existing = ServiceTicket.objects.filter(
            institution_id=context.institution_id,
            creator_id=context.actor_id,
            request_key=request_key,
        ).first()
        if existing:
            if existing.request_hash != request_hash:
                raise TicketConflict("El identificador de envío ya corresponde a otra solicitud.")
            return existing
        area = ServiceArea.objects.filter(
            id=area_id, institution_id=context.institution_id, is_active=True
        ).first()
        if not area:
            raise ValidationError("Seleccione un área activa de esta institución.")
        where = location(
            context,
            location_kind,
            location_id,
            location_description,
            representation_id=representation_id,
            mandate_id=mandate_id,
        )
        require_permission(
            context, "ticket.create", area_id=area_id, building_id=where["building_id"]
        )
        represented_entity_id = None
        requester = own_person(context)
        snapshot: dict[str, Any] = {"mode": "SELF"}
        if representation_id or mandate_id:
            require_permission(
                context,
                "ticket.create_on_behalf",
                area_id=area_id,
                building_id=where["building_id"],
            )
            if representation_id:
                rep = representation_valid(
                    context, representation_id, where["office_id"], "TICKET_CREATE"
                )
                represented_entity_id = rep.legal_entity_id
                requester = None
                snapshot = {
                    "mode": "LEGAL_ENTITY",
                    "relationship_id": str(rep.id),
                    "power": "TICKET_CREATE",
                }
            else:
                assert mandate_id is not None
                mandate = mandate_valid(context, mandate_id, where["office_id"], "TICKET_CREATE")
                requester = mandate.person
                snapshot = {
                    "mode": "PERSON",
                    "relationship_id": str(mandate.id),
                    "power": "TICKET_CREATE",
                }
        now = timezone.now()
        year = now.astimezone(MEXICO).year
        policy, _ = TicketPolicy.objects.get_or_create(institution_id=context.institution_id)
        if not re.fullmatch(r"[A-Z0-9-]{1,12}", policy.folio_prefix):
            raise ValidationError("Revise el prefijo institucional del folio.")
        seq, _ = TicketSequence.objects.get_or_create(
            institution_id=context.institution_id, year=year
        )
        seq.last_number += 1
        seq.save(update_fields=["last_number", "updated_at"])
        ticket = ServiceTicket.objects.create(
            institution_id=context.institution_id,
            creator_id=context.actor_id,
            requester=requester,
            represented_entity_id=represented_entity_id,
            representation_id=representation_id,
            mandate_id=mandate_id,
            authorization_snapshot=snapshot,
            request_key=request_key,
            request_hash=request_hash,
            title=title,
            description=description,
            area=area,
            requested_area=area,
            priority=priority,
            initial_priority=priority,
            opened_at=now,
            last_transition_at=now,
            folio_year=year,
            folio_number=seq.last_number,
            folio=f"{policy.folio_prefix}-{year}-{seq.last_number:06d}",
            **where,
        )
        cycle = TicketCycle.objects.create(
            institution_id=context.institution_id,
            ticket=ticket,
            number=0,
            started_at=now,
            initial_area=area,
            final_area=area,
        )
        TicketTransition.objects.create(
            institution_id=context.institution_id,
            ticket=ticket,
            cycle=cycle,
            sequence=1,
            occurred_at=now,
            before_state="",
            after_state="OPEN",
            kind="CREATED",
            actor_id=context.actor_id,
            actor_kind="HUMAN",
            area=area,
            correlation_id=context.correlation_id,
        )
        event(context, "created", ticket, institution_id=ticket.institution_id)
        event(context, "cycle_created", cycle, institution_id=ticket.institution_id)
        notify(ticket, "RECEIVED")
        return ticket


def assign_ticket(
    context: AccessContext,
    identifier: UUID,
    *,
    membership_id: UUID | None = None,
    reason: str = "",
    expected_version: int | None = None,
) -> ServiceTicket:
    with ticket_transaction(context, identifier, expected_version=expected_version) as ticket:
        claim = membership_id is None
        require_ticket(context, ticket, "ticket.claim" if claim else "ticket.assign")
        if ticket.state not in {"OPEN", "IN_PROGRESS"}:
            raise TicketConflict("Solo puede asignarse un ticket abierto o en atención.")
        if not ticket.area.is_active:
            raise ValidationError("El área receptora debe estar activa.")
        if claim:
            membership_id = InstitutionMembership.objects.get(
                institution_id=context.institution_id, user_id=context.actor_id
            ).id
            from .queries import active_primary

            if active_primary().filter(ticket=ticket).exists():
                raise TicketConflict("El ticket ya tiene responsable principal.")
            reason = "Toma por personal autorizado"
        assert membership_id is not None
        member = staff_member(context.institution_id, ticket.area_id, membership_id)
        reason = text(reason, limit=1000)
        now = timezone.now()
        ticket.assignments.filter(ends_at__isnull=True).update(ends_at=now)
        cycle = cycle_for(ticket)
        TicketAssignment.objects.create(
            institution_id=ticket.institution_id,
            ticket=ticket,
            cycle=cycle,
            area=ticket.area,
            membership=member,
            assigned_by_id=context.actor_id,
            starts_at=now,
            reason=reason,
        )
        if ticket.state == "OPEN":
            cycle.in_progress_at = now
            cycle.save(update_fields=["in_progress_at", "updated_at"])
            transition(context, ticket, "IN_PROGRESS", "CLAIMED", reason, at=now)
        else:
            bump(ticket)
        entry(context, ticket, "ASSIGNMENT", reason, metadata={"membership_id": str(member.id)})
        event(context, "assigned", ticket, institution_id=ticket.institution_id)
        notify(ticket, "CLAIMED")
        return ticket


def add_entry(
    context: AccessContext,
    identifier: UUID,
    *,
    content: str,
    internal: bool = False,
    expected_version: int | None = None,
) -> TicketEntry:
    with ticket_transaction(context, identifier, expected_version=expected_version) as ticket:
        if internal:
            require_ticket(context, ticket, "ticket.add_internal_note")
            kind = "INTERNAL_NOTE"
        elif is_requester(context, ticket):
            require_ticket(
                context, ticket, "ticket.add_information", own=True, power="TICKET_RESPOND"
            )
            kind = "ADDITIONAL"
        else:
            require_ticket(context, ticket, "ticket.add_progress")
            kind = "PROGRESS"
        if ticket.state not in {"OPEN", "IN_PROGRESS"}:
            raise TicketConflict("El estado actual no admite nuevas entradas de atención.")
        item = entry(
            context,
            ticket,
            kind,
            content,
            visibility="INTERNAL" if internal else "REQUESTER_VISIBLE",
        )
        bump(ticket)
        event(context, "entry_added", item, institution_id=ticket.institution_id)
        return item


def transfer(
    context: AccessContext,
    identifier: UUID,
    *,
    area_id: UUID,
    reason: str,
    expected_version: int | None = None,
) -> ServiceTicket:
    with ticket_transaction(context, identifier, expected_version=expected_version) as ticket:
        require_ticket(context, ticket, "ticket.transfer")
        if ticket.state not in {"OPEN", "IN_PROGRESS"}:
            raise TicketConflict("No puede transferirse un ticket atendido o terminal.")
        target = ServiceArea.objects.filter(
            id=area_id, institution_id=context.institution_id, is_active=True
        ).first()
        if not target or target.id == ticket.area_id:
            raise ValidationError("Seleccione otra área activa de esta institución.")
        # The same explicit capability must cover the receiving area as well.
        require_permission(
            context, "ticket.transfer", area_id=target.id, building_id=ticket.building_id
        )
        prior = ticket.area_id
        now = timezone.now()
        reason = text(reason, limit=1000)
        assignments = list(
            ticket.assignments.filter(ends_at__isnull=True).values_list("membership_id", flat=True)
        )
        ticket.assignments.filter(ends_at__isnull=True).update(ends_at=now)
        ticket.area = target
        cycle = cycle_for(ticket)
        cycle.final_area = target
        cycle.save(update_fields=["final_area", "updated_at"])
        bump(ticket)
        entry(
            context,
            ticket,
            "TRANSFER",
            reason,
            metadata={
                "from_area": str(prior),
                "to_area": str(target.id),
                "previous_assignees": [str(x) for x in assignments],
            },
        )
        event(context, "transferred", ticket, institution_id=ticket.institution_id)
        notify(ticket, "TRANSFERRED")
        notify(ticket, "UNASSIGNED")
        return ticket


def reclassify(
    context: AccessContext,
    identifier: UUID,
    *,
    priority: str,
    reason: str,
    expected_version: int | None = None,
) -> ServiceTicket:
    with ticket_transaction(context, identifier, expected_version=expected_version) as ticket:
        require_ticket(context, ticket, "ticket.reclassify")
        if (
            ticket.state in {"CLOSED", "CANCELLED"}
            or priority not in PRIORITIES
            or priority == ticket.priority
        ):
            raise ValidationError("Revise estado y nueva prioridad.")
        before = ticket.priority
        ticket.priority = priority
        bump(ticket)
        entry(
            context,
            ticket,
            "PRIORITY",
            text(reason, limit=1000),
            metadata={"before": before, "after": priority},
        )
        event(context, "reclassified", ticket, institution_id=ticket.institution_id)
        return ticket


def request_information(
    context: AccessContext,
    identifier: UUID,
    *,
    question: str,
    expires_at: datetime | None = None,
    expected_version: int | None = None,
) -> TicketInformationRequest:
    with ticket_transaction(context, identifier, expected_version=expected_version) as ticket:
        require_ticket(context, ticket, "ticket.request_information")
        if ticket.state != "IN_PROGRESS":
            raise TicketConflict("La solicitud de información requiere un ticket en atención.")
        if expires_at and (timezone.is_naive(expires_at) or expires_at <= timezone.now()):
            raise ValidationError("La vigencia debe ser futura y tener zona horaria.")
        item = TicketInformationRequest.objects.create(
            institution_id=ticket.institution_id,
            ticket=ticket,
            cycle=cycle_for(ticket),
            question=entry(context, ticket, "INFORMATION_REQUEST", question),
            expires_at=expires_at,
        )
        bump(ticket)
        event(context, "information_requested", item, institution_id=ticket.institution_id)
        notify(ticket, "INFORMATION_REQUESTED")
        return item


def respond_information(
    context: AccessContext,
    identifier: UUID,
    *,
    request_id: UUID,
    response: str,
    expected_version: int | None = None,
) -> TicketEntry:
    with ticket_transaction(context, identifier, expected_version=expected_version) as ticket:
        require_ticket(
            context, ticket, "ticket.respond_information", own=True, power="TICKET_RESPOND"
        )
        item = (
            TicketInformationRequest.objects.select_for_update()
            .filter(id=request_id, ticket=ticket, cycle__number=ticket.current_cycle_number)
            .first()
        )
        if (
            ticket.state != "IN_PROGRESS"
            or not item
            or item.response_id
            or item.closed_at
            or item.expires_at
            and timezone.now() >= item.expires_at
        ):
            raise TicketConflict("La solicitud de información ya no admite una respuesta.")
        answer = entry(context, ticket, "INFORMATION_RESPONSE", response)
        item.response = answer
        item.save(update_fields=["response", "updated_at"])
        bump(ticket)
        event(context, "information_responded", item, institution_id=ticket.institution_id)
        notify(ticket, "INFORMATION_RECEIVED")
        return answer


def finish_information(
    context: AccessContext, identifier: UUID, *, request_id: UUID, reason: str
) -> None:
    with ticket_transaction(context, identifier) as ticket:
        require_ticket(context, ticket, "ticket.request_information")
        item = (
            TicketInformationRequest.objects.select_for_update()
            .filter(id=request_id, ticket=ticket, closed_at__isnull=True)
            .first()
        )
        if ticket.state != "IN_PROGRESS" or not item:
            raise TicketConflict("La solicitud de información ya no está abierta.")
        item.closed_at = timezone.now()
        item.closed_by_id = context.actor_id
        item.save(update_fields=["closed_at", "closed_by", "updated_at"])
        entry(context, ticket, "INFORMATION_FINISHED", reason)
        bump(ticket)
        event(context, "information_finished", item, institution_id=ticket.institution_id)


def resolve(
    context: AccessContext, identifier: UUID, *, solution: str, expected_version: int | None = None
) -> ServiceTicket:
    with ticket_transaction(context, identifier, expected_version=expected_version) as ticket:
        require_ticket(context, ticket, "ticket.resolve")
        if ticket.state != "IN_PROGRESS":
            raise TicketConflict("Solo puede marcarse atendido un ticket en atención.")
        if ticket.information_requests.filter(closed_at__isnull=True).exists():
            raise ValidationError(
                "Cierre explícitamente las solicitudes de información antes de resolver."
            )
        solution = text(solution)
        now = timezone.now()
        deadline = (now.astimezone(MEXICO) + timedelta(days=5)).astimezone(ZoneInfo("UTC"))
        cycle = cycle_for(ticket)
        cycle.resolved_at = now
        cycle.close_deadline = deadline
        cycle.save(update_fields=["resolved_at", "close_deadline", "updated_at"])
        ticket.close_deadline = deadline
        transition(context, ticket, "RESOLVED", "RESOLVED", solution, at=now)
        entry(context, ticket, "RESOLUTION", solution)
        event(context, "resolved", ticket, institution_id=ticket.institution_id)
        notify(ticket, "RESOLVED")
        return ticket


def resolution_window(ticket: ServiceTicket, now: datetime) -> None:
    if ticket.state != "RESOLVED" or not ticket.close_deadline or now >= ticket.close_deadline:
        raise TicketConflict(
            "La resolución no está disponible para aceptación o rebote; "
            "revise el estado y el plazo."
        )


def rebound(
    context: AccessContext, identifier: UUID, *, reason: str, expected_version: int | None = None
) -> ServiceTicket:
    with ticket_transaction(context, identifier, expected_version=expected_version) as ticket:
        require_ticket(context, ticket, "ticket.rebound_own", own=True, power="TICKET_REBOUND")
        now = timezone.now()
        resolution_window(ticket, now)
        reason = text(reason)
        previous = cycle_for(ticket)
        previous.result = "REBOUNCED"
        previous.ended_at = now
        previous.save(update_fields=["result", "ended_at", "updated_at"])
        ticket.current_cycle_number += 1
        ticket.close_deadline = None
        cycle = TicketCycle.objects.create(
            institution_id=ticket.institution_id,
            ticket=ticket,
            number=ticket.current_cycle_number,
            previous=previous,
            started_at=now,
            in_progress_at=now,
            initial_area=ticket.area,
            final_area=ticket.area,
            rebound_reason=reason,
            rebound_actor_id=context.actor_id,
        )
        current = ticket.assignments.filter(ends_at__isnull=True).first()
        if current:
            try:
                staff_member(ticket.institution_id, ticket.area_id, current.membership_id)
            except ValidationError:
                current.ends_at = now
                current.save(update_fields=["ends_at", "updated_at"])
                notify(ticket, "UNASSIGNED")
        transition(context, ticket, "IN_PROGRESS", "REBOUNDED", reason, at=now)
        entry(context, ticket, "REBOUND", reason)
        event(context, "rebounded", ticket, institution_id=ticket.institution_id)
        event(context, "cycle_created", cycle, institution_id=ticket.institution_id)
        notify(ticket, "REBOUNDED")
        threshold = TicketPolicy.objects.get(
            institution_id=ticket.institution_id
        ).recurrence_threshold
        if ticket.current_cycle_number >= threshold:
            notify(ticket, "RECURRENT")
        return ticket


def close_ticket(
    context: AccessContext | None, ticket: ServiceTicket, *, automatic: bool, comment: str = ""
) -> None:
    now = timezone.now()
    if automatic:
        if ticket.state != "RESOLVED" or not ticket.close_deadline or now < ticket.close_deadline:
            raise TicketConflict("El ticket aún no cumple el cierre automático.")
    else:
        resolution_window(ticket, now)
    kind = "AUTO_TIMEOUT" if automatic else "MANUAL_ACCEPTANCE"
    reason = (
        "Cierre por vencimiento sin aceptación explícita"
        if automatic
        else text(comment, required=False) or "Solución aceptada por el solicitante"
    )
    cycle = cycle_for(ticket)
    cycle.result = "CLOSED"
    cycle.closed_at = now
    cycle.ended_at = now
    cycle.close_type = kind
    cycle.save(update_fields=["result", "closed_at", "ended_at", "close_type", "updated_at"])
    ticket.closed_at = now
    ticket.close_type = kind
    ticket.assignments.filter(ends_at__isnull=True).update(ends_at=now)
    transition(context, ticket, "CLOSED", kind, reason, at=now)
    entry(context, ticket, "CLOSURE", reason)
    event(
        context,
        "closed_automatically" if automatic else "closed_manually",
        ticket,
        institution_id=ticket.institution_id,
    )
    notify(ticket, "CLOSED")


def accept(
    context: AccessContext,
    identifier: UUID,
    *,
    comment: str = "",
    expected_version: int | None = None,
) -> ServiceTicket:
    with ticket_transaction(context, identifier, expected_version=expected_version) as ticket:
        require_ticket(context, ticket, "ticket.close_own", own=True, power="TICKET_ACCEPT")
        close_ticket(context, ticket, automatic=False, comment=comment)
        return ticket


def cancel(
    context: AccessContext, identifier: UUID, *, reason: str, expected_version: int | None = None
) -> ServiceTicket:
    with ticket_transaction(context, identifier, expected_version=expected_version) as ticket:
        own = ticket.state == "OPEN" and is_requester(context, ticket)
        require_ticket(
            context,
            ticket,
            "ticket.cancel_own" if own else "ticket.cancel_authorized",
            own=own,
            power="TICKET_CANCEL" if own else None,
        )
        if ticket.state in {"CLOSED", "CANCELLED"}:
            raise TicketConflict("Un ticket terminal no puede cancelarse.")
        now = timezone.now()
        reason = text(reason)
        cycle = cycle_for(ticket)
        cycle.cancelled_at = now
        cycle.ended_at = now
        cycle.result = "CANCELLED"
        cycle.save(update_fields=["cancelled_at", "ended_at", "result", "updated_at"])
        ticket.cancelled_at = now
        ticket.close_deadline = None
        ticket.assignments.filter(ends_at__isnull=True).update(ends_at=now)
        transition(context, ticket, "CANCELLED", "CANCELLED", reason, at=now)
        entry(context, ticket, "CANCELLATION", reason)
        event(context, "cancelled", ticket, institution_id=ticket.institution_id)
        notify(ticket, "CANCELLED")
        return ticket


def relate(
    context: AccessContext, identifier: UUID, *, target_id: UUID, kind: str, reason: str
) -> TicketRelation:
    with ticket_transaction(context, identifier) as ticket:
        require_ticket(context, ticket, "ticket.link_related")
        if ticket.state in {"CLOSED", "CANCELLED"}:
            raise TicketConflict(
                "Cree una solicitud nueva para relacionarla con el ticket terminado."
            )
        target = visible_tickets(context).filter(id=target_id).first()
        if (
            not target
            or target.id == ticket.id
            or kind not in {"DUPLICATE_OF", "RELATED_TO", "RECURRENCE_OF"}
        ):
            raise ValidationError("Revise el ticket relacionado y el tipo de relación.")
        require_ticket(context, target, "ticket.link_related")
        if (
            TicketRelation.objects.filter(source=ticket, target=target, kind=kind).exists()
            or kind == "RELATED_TO"
            and TicketRelation.objects.filter(source=target, target=ticket, kind=kind).exists()
        ):
            raise TicketConflict("La relación ya existe.")
        if kind == "DUPLICATE_OF":
            pending = {target.id}
            seen = set()
            while pending:
                if ticket.id in pending:
                    raise ValidationError("La relación de duplicados produciría un ciclo.")
                seen |= pending
                pending = (
                    set(
                        TicketRelation.objects.filter(source_id__in=pending, kind=kind).values_list(
                            "target_id", flat=True
                        )
                    )
                    - seen
                )
        item = TicketRelation.objects.create(
            institution_id=ticket.institution_id,
            source=ticket,
            target=target,
            kind=kind,
            actor_id=context.actor_id,
            reason=text(reason, limit=1000),
            occurred_at=timezone.now(),
        )
        bump(ticket)
        event(context, "related", item, institution_id=ticket.institution_id)
        return item


def automatic_close(
    *, apply: bool, confirmed: bool = False, limit: int = 100, institution_id: UUID | None = None
) -> dict[str, Any]:
    if apply and not confirmed:
        raise ValidationError("La aplicación requiere confirmación explícita.")
    if not 1 <= limit <= 1000:
        raise ValidationError("El lote debe contener entre 1 y 1000 tickets.")
    query = ServiceTicket.objects.filter(
        state="RESOLVED", close_deadline__lte=timezone.now()
    ).order_by("close_deadline", "id")
    if institution_id:
        query = query.filter(institution_id=institution_id)
    candidates = list(query.values_list("institution_id", "id")[:limit])
    closed = 0
    skipped = 0
    if apply:
        for owner, identifier in candidates:
            with identity_transaction(institution_ids=[owner]):
                ticket = ServiceTicket.objects.select_for_update().get(id=identifier)
                if (
                    ticket.state != "RESOLVED"
                    or not ticket.close_deadline
                    or timezone.now() < ticket.close_deadline
                ):
                    skipped += 1
                    continue
                close_ticket(None, ticket, automatic=True)
                closed += 1
    return {
        "mode": "APPLY" if apply else "DRY_RUN",
        "candidates": len(candidates),
        "closed": closed,
        "skipped": skipped,
        "limit": limit,
        "timestamp_utc": timezone.now().isoformat(),
    }
