"""Administrative appointments and duty scheduling, serialized per institution."""

from datetime import datetime
from uuid import UUID

from django.core.exceptions import ValidationError
from django.utils import timezone

from .audit import identity_event
from .authorization import AccessContext, authorized
from .models import (
    AdministratorAppointment,
    AdministratorDutyPeriod,
    InstitutionMembership,
    MfaCredential,
)


def interval(start: datetime, end: datetime | None, *, future: bool = True) -> None:
    if timezone.is_naive(start) or (end and timezone.is_naive(end)):
        raise ValidationError("Las fechas deben incluir zona horaria.")
    if end is not None and end <= start:
        raise ValidationError("El término debe ser posterior al inicio.")
    if future and start < timezone.now():
        raise ValidationError("No se permiten cambios retroactivos de periodos.")


def reason_text(reason: str) -> str:
    value = reason.strip()
    if not 8 <= len(value) <= 240 or not value.isprintable():
        raise ValidationError("Indique un motivo de 8 a 240 caracteres, sin datos sensibles.")
    return value


def appoint(
    context: AccessContext,
    membership_id: UUID,
    *,
    reason: str,
    starts_at: datetime | None = None,
    ends_at: datetime | None = None,
) -> AdministratorAppointment:
    with authorized(context, "system_admin.manage_appointments"):
        membership = InstitutionMembership.objects.get(
            id=membership_id, institution_id=context.institution_id
        )
        if membership.user_id == context.actor_id:
            raise ValidationError("Otro administrador debe autorizar su nombramiento o ampliación.")
        start = starts_at or timezone.now()
        interval(start, ends_at, future=starts_at is not None)
        appointment = AdministratorAppointment(
            membership=membership,
            starts_at=start,
            ends_at=ends_at,
            authorized_by_id=context.actor_id,
            reason=reason_text(reason),
        )
        appointment.full_clean()
        appointment.save()
        identity_event(
            "admin.appointment_created", appointment, context.institution_id, context=context
        )
        return appointment


def schedule_duty(
    context: AccessContext,
    appointment_id: UUID,
    *,
    reason: str,
    starts_at: datetime | None = None,
    ends_at: datetime | None = None,
    substitute_for_id: UUID | None = None,
) -> AdministratorDutyPeriod:
    with authorized(context, "system_admin.manage_duty_periods"):
        appointment = AdministratorAppointment.objects.select_related("membership__user").get(
            id=appointment_id,
            membership__institution_id=context.institution_id,
            is_active=True,
        )
        user = appointment.membership.user
        if user.id == context.actor_id:
            raise ValidationError("Otro administrador debe autorizar su habilitación o ampliación.")
        if (
            not user.is_active
            or not MfaCredential.objects.filter(
                user=user, enabled_at__isnull=False, recovery_required=False
            ).exists()
        ):
            raise ValidationError(
                "La persona debe activar su cuenta y configurar MFA antes de habilitarse."
            )
        start = starts_at or timezone.now()
        interval(start, ends_at, future=starts_at is not None)
        duty = AdministratorDutyPeriod(
            appointment=appointment,
            starts_at=start,
            ends_at=ends_at,
            reason=reason_text(reason),
            authorized_by_id=context.actor_id,
            substitute_for_id=substitute_for_id,
        )
        duty.full_clean()
        duty.save()
        identity_event("admin.duty_scheduled", duty, context.institution_id, context=context)
        return duty


def change_duty(
    context: AccessContext,
    identifier: UUID,
    *,
    reason: str,
    ends_at: datetime | None,
    starts_at: datetime | None = None,
    cancel: bool = False,
) -> None:
    with authorized(context, "system_admin.manage_duty_periods"):
        duty = AdministratorDutyPeriod.objects.select_related("appointment__membership").get(
            id=identifier,
            appointment__membership__institution_id=context.institution_id,
        )
        now = timezone.now()
        if duty.ends_at and duty.ends_at <= now:
            raise ValidationError("Se conserva el periodo histórico sin modificaciones.")
        extending = (duty.ends_at is not None and (ends_at is None or ends_at > duty.ends_at)) or (
            starts_at is not None and starts_at < duty.starts_at
        )
        if duty.appointment.membership.user_id == context.actor_id and extending:
            raise ValidationError("No puede ampliar unilateralmente su propia habilitación.")
        if starts_at and starts_at != duty.starts_at:
            if duty.starts_at <= now:
                raise ValidationError("El inicio de un periodo en curso es histórico.")
            interval(starts_at, ends_at)
            duty.starts_at = starts_at
        if cancel:
            if duty.starts_at > now:
                duty.is_active = False
            else:
                duty.ends_at = now
        else:
            if ends_at and ends_at <= now:
                raise ValidationError("El término programado debe ser futuro.")
            duty.ends_at = ends_at
        duty.reason, duty.authorized_by_id = reason_text(reason), context.actor_id
        duty.full_clean()
        duty.save()
        identity_event(
            "admin.duty_cancelled" if cancel else "admin.duty_changed",
            duty,
            context.institution_id,
            context=context,
        )


def end_appointment(
    context: AccessContext, identifier: UUID, *, reason: str, ends_at: datetime | None = None
) -> None:
    with authorized(context, "system_admin.manage_appointments"):
        appointment = AdministratorAppointment.objects.get(
            id=identifier, membership__institution_id=context.institution_id
        )
        end = ends_at or timezone.now()
        if ends_at and ends_at < timezone.now():
            raise ValidationError("No se permite terminar retroactivamente un nombramiento.")
        if appointment.ends_at and end > appointment.ends_at:
            raise ValidationError("Esta operación no amplía nombramientos.")
        if appointment.starts_at >= end:
            appointment.is_active = False
        else:
            appointment.ends_at = end
        appointment.reason, appointment.authorized_by_id = reason_text(reason), context.actor_id
        for duty in appointment.duty_periods.filter(is_active=True):
            if duty.starts_at >= end:
                duty.is_active = False
            elif duty.ends_at is None or duty.ends_at > end:
                duty.ends_at = end
            else:
                continue
            duty.save(update_fields=["is_active", "ends_at", "updated_at"])
            identity_event("admin.duty_cancelled", duty, context.institution_id, context=context)
        appointment.full_clean()
        appointment.save()
        identity_event(
            "admin.appointment_ended", appointment, context.institution_id, context=context
        )


def schedule_vacation(
    context: AccessContext,
    duty_id: UUID,
    substitute_id: UUID,
    *,
    starts_at: datetime,
    ends_at: datetime,
    reason: str,
) -> AdministratorDutyPeriod:
    """Split the existing duty without extending it; replacement and return commit together."""
    with authorized(context, "system_admin.manage_duty_periods"):
        interval(starts_at, ends_at)
        duty = AdministratorDutyPeriod.objects.select_related("appointment__membership").get(
            id=duty_id,
            appointment__membership__institution_id=context.institution_id,
            is_active=True,
        )
        if starts_at <= duty.starts_at or (duty.ends_at and ends_at >= duty.ends_at):
            raise ValidationError("Las vacaciones deben quedar dentro del periodo habilitado.")
        original_end = duty.ends_at
        duty.ends_at = starts_at
        duty.reason, duty.authorized_by_id = reason_text(reason), context.actor_id
        duty.save(update_fields=["ends_at", "reason", "authorized_by", "updated_at"])
        identity_event("admin.duty_changed", duty, context.institution_id, context=context)
        # No intermediate forced constraints: validate the final coordinated schedule.
        substitute = AdministratorAppointment.objects.select_related("membership__user").get(
            id=substitute_id,
            membership__institution_id=context.institution_id,
            is_active=True,
        )
        if substitute.membership.user_id == duty.appointment.membership.user_id:
            raise ValidationError("La persona suplente debe ser distinta.")
        if not MfaCredential.objects.filter(
            user_id=substitute.membership.user_id, enabled_at__isnull=False, recovery_required=False
        ).exists():
            raise ValidationError("La persona suplente debe configurar MFA.")
        replacement = AdministratorDutyPeriod.objects.create(
            appointment=substitute,
            starts_at=starts_at,
            ends_at=ends_at,
            reason=reason_text(reason),
            authorized_by_id=context.actor_id,
            substitute_for=duty.appointment,
        )
        returning = AdministratorDutyPeriod.objects.create(
            appointment=duty.appointment,
            starts_at=ends_at,
            ends_at=original_end,
            reason=reason_text(reason),
            authorized_by_id=context.actor_id,
        )
        for item in [replacement, returning]:
            identity_event("admin.duty_scheduled", item, context.institution_id, context=context)
        return replacement
