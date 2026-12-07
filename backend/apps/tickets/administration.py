"""Explicit business administration independent of technical account management."""

import re
from datetime import datetime, timedelta
from uuid import UUID

from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from apps.identity.authorization import (
    AccessContext,
    authorized,
    current_period,
    identity_transaction,
)
from apps.identity.models import InstitutionMembership, ServiceArea
from apps.real_estate.models import Office
from apps.real_estate_relationships.models import PersonRecord

from .authorization import person_office
from .models import ServiceTicket, TicketMandate, TicketPolicy
from .policy import TICKET_POWERS
from .services import event, notify, text


def save_area(
    context: AccessContext,
    *,
    code: str,
    name: str,
    description: str = "",
    active: bool = True,
    sort_order: int = 0,
    identifier: UUID | None = None,
) -> ServiceArea:
    with authorized(context, "ticket.manage_service_areas", collection=True) as scope:
        if not scope.unrestricted:
            raise PermissionDenied("Se requiere un permiso institucional para configurar áreas.")
        code = code.strip().upper()
        if not re.fullmatch(r"[A-Z0-9_-]{1,32}", code) or not 0 <= sort_order <= 10000:
            raise ValidationError("Revise código y orden del área.")
        item = ServiceArea(institution_id=context.institution_id)
        if identifier:
            item = ServiceArea.objects.get(id=identifier, institution_id=context.institution_id)
        if (
            not active
            and ServiceTicket.objects.filter(area=item)
            .exclude(state__in=["CLOSED", "CANCELLED"])
            .exists()
        ):
            raise ValidationError("Transfiera los tickets pendientes antes de desactivar el área.")
        if (
            ServiceArea.objects.filter(institution_id=context.institution_id, code=code)
            .exclude(id=item.id)
            .exists()
        ):
            raise ValidationError("El código de área ya está registrado.")
        item.code, item.name = code, text(name, limit=120)
        item.description = text(description, limit=500, required=False)
        item.is_active, item.sort_order = active, sort_order
        item.save()
        event(context, "area_updated", item, institution_id=context.institution_id)
        return item


def save_policy(
    context: AccessContext,
    *,
    prefix: str,
    reminder_hours: int,
    recurrence_threshold: int,
    attachment_total_bytes: int,
) -> TicketPolicy:
    with authorized(context, "ticket.manage_service_areas", collection=True) as scope:
        if not scope.unrestricted:
            raise PermissionDenied("Se requiere un permiso institucional para configurar tickets.")
        if (
            not re.fullmatch(r"[A-Z0-9-]{1,12}", prefix)
            or not 1 <= reminder_hours <= 720
            or not 1 <= recurrence_threshold <= 100
            or not 1024 <= attachment_total_bytes <= 1024 * 1024 * 1024
        ):
            raise ValidationError("Revise los límites configurados.")
        item, _ = TicketPolicy.objects.get_or_create(institution_id=context.institution_id)
        item.folio_prefix, item.reminder_hours = prefix, reminder_hours
        item.recurrence_threshold, item.attachment_total_bytes = (
            recurrence_threshold,
            attachment_total_bytes,
        )
        item.save()
        event(context, "policy_updated", item, institution_id=context.institution_id)
        return item


def create_mandate(
    context: AccessContext,
    *,
    membership_id: UUID,
    person_id: UUID,
    office_id: UUID | None,
    powers: list[str],
    starts_at: datetime,
    ends_at: datetime | None,
    reason: str,
) -> TicketMandate:
    with authorized(context, "ticket.manage_mandates", collection=True) as scope:
        if not scope.unrestricted:
            raise PermissionDenied(
                "Se requiere autorización institucional para conceder facultades."
            )
        member = InstitutionMembership.objects.filter(
            current_period(),
            id=membership_id,
            institution_id=context.institution_id,
            user__is_active=True,
            user__account_state="ACTIVE",
        ).first()
        person = PersonRecord.objects.filter(
            id=person_id, institution_id=context.institution_id, is_active=True
        ).first()
        if not member or not person or member.user_id in {context.actor_id, person.profile.user_id}:
            raise ValidationError(
                "Seleccione una persona representada y un representante distintos del otorgante."
            )
        if not powers or set(powers) - TICKET_POWERS.keys() or len(set(powers)) != len(powers):
            raise ValidationError("Seleccione facultades expresas sin duplicados.")
        if (
            timezone.is_naive(starts_at)
            or ends_at
            and (timezone.is_naive(ends_at) or ends_at <= starts_at)
        ):
            raise ValidationError("La vigencia debe tener fechas con zona horaria y orden válido.")
        if office_id and (
            not Office.objects.filter(
                id=office_id,
                building__campus__institution_id=context.institution_id,
                is_active=True,
            ).exists()
            or not person_office(person_id, office_id)
        ):
            raise ValidationError(
                "La persona necesita una relación vigente con el consultorio indicado."
            )
        item = TicketMandate.objects.create(
            institution_id=context.institution_id,
            membership=member,
            person=person,
            office_id=office_id,
            powers=sorted(powers),
            starts_at=starts_at,
            ends_at=ends_at,
            granted_by_id=context.actor_id,
            reason=text(reason, limit=1000),
        )
        event(context, "mandate_created", item, institution_id=context.institution_id)
        return item


def end_mandate(context: AccessContext, identifier: UUID) -> None:
    with authorized(context, "ticket.manage_mandates", collection=True) as scope:
        if not scope.unrestricted:
            raise PermissionDenied(
                "Se requiere autorización institucional para revocar facultades."
            )
        item = TicketMandate.objects.select_for_update().get(
            id=identifier, institution_id=context.institution_id, is_active=True
        )
        item.is_active = False
        item.save(update_fields=["is_active", "updated_at"])
        event(context, "mandate_ended", item, institution_id=context.institution_id)


def refresh_reminders(
    *, apply: bool, confirmed: bool = False, limit: int = 100
) -> dict[str, int | str]:
    from .queries import active_primary

    if apply and not confirmed or not 1 <= limit <= 1000:
        raise ValidationError("Confirme la aplicación y use un lote entre 1 y 1000.")
    candidates = list(
        ServiceTicket.objects.filter(state__in=["OPEN", "IN_PROGRESS"])
        .order_by("opened_at", "id")
        .values_list("institution_id", "id")[:limit]
    )
    generated = 0
    for owner, identifier in candidates:
        with identity_transaction(institution_ids=[owner]):
            item = ServiceTicket.objects.select_for_update().get(id=identifier)
            policy = TicketPolicy.objects.get(institution_id=owner)
            if (
                item.state not in {"OPEN", "IN_PROGRESS"}
                or active_primary().filter(ticket=item).exists()
                or timezone.now() < item.last_transition_at + timedelta(hours=policy.reminder_hours)
            ):
                continue
            key = f"unassigned:{item.current_cycle_number}:{item.area_id}"
            if not item.notifications.filter(deduplication_key=key).exists():
                if apply:
                    notify(item, "UNASSIGNED_REMINDER", key=key)
                generated += 1
    return {
        "mode": "APPLY" if apply else "DRY_RUN",
        "examined": len(candidates),
        "reminders": generated,
    }
