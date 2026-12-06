from typing import Any
from uuid import UUID

from django import forms as django_forms
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from . import administrators, directory, forms
from .authorization import request_context, require_permission
from .models import (
    AdministratorAppointment,
    AdministratorDutyPeriod,
    Company,
    ServiceArea,
    Specialty,
    StaffAssignment,
)
from .portal import operation, page
from .views import can, choices, clean, member_choices, moment, person


@require_http_methods(["GET", "POST"])
def administrator_list(request: HttpRequest) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "system_admin.manage_appointments", recent=False)
    form = forms.AppointmentForm(request.POST or None)
    choices(form, "membership_id", member_choices(context))
    if request.method == "POST" and form.is_valid():
        success, _ = operation(form, lambda: administrators.appoint(context, **clean(form)))
        if success:
            return redirect("portal:administrators")
    appointments = (
        AdministratorAppointment.objects.filter(membership__institution_id=context.institution_id)
        .select_related("membership__user__profile")
        .order_by("starts_at", "id")
    )
    rows = [
        {
            "cells": [
                person(item.membership.user),
                moment(item.starts_at),
                moment(item.ends_at),
                "Activo" if item.is_active else "Cancelado",
                item.reason,
            ],
            "actions": [
                (reverse("portal:appointment-end", args=[item.id]), "Terminar nombramiento")
            ],
        }
        for item in appointments
    ]
    return page(
        request,
        "Nombramientos administrativos",
        **administrators.administrative_status(context),
        form=form,
        submit="Registrar nombramiento",
        columns=["Persona", "Inicio", "Término", "Estado", "Motivo"],
        rows=rows,
        links=[
            ("portal:duties", "Calendario de habilitaciones"),
            ("portal:vacation", "Programar vacaciones y suplencia"),
        ],
        intro=(
            "Máximo cuatro personas nombradas y tres habilitadas simultáneamente. Un "
            "nombramiento no habilita por sí solo: también se requieren rol, cuenta, membresía "
            "y MFA vigentes."
        ),
    )


def appointment_choices(institution_id: UUID) -> list[tuple[str, str]]:
    return [
        (str(item.id), person(item.membership.user) + " · " + moment(item.starts_at))
        for item in AdministratorAppointment.objects.filter(
            membership__institution_id=institution_id, is_active=True
        )
        .select_related("membership__user__profile")
        .order_by("starts_at")
    ]


@require_http_methods(["GET", "POST"])
def duties(request: HttpRequest) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "system_admin.manage_duty_periods", recent=False)
    form = forms.DutyForm(request.POST or None)
    choices(form, "appointment_id", appointment_choices(context.institution_id))
    if request.method == "POST" and form.is_valid():
        success, _ = operation(form, lambda: administrators.schedule_duty(context, **clean(form)))
        if success:
            return redirect("portal:duties")
    periods = (
        AdministratorDutyPeriod.objects.filter(
            appointment__membership__institution_id=context.institution_id
        )
        .select_related(
            "appointment__membership__user__profile", "substitute_for__membership__user__profile"
        )
        .order_by("starts_at", "id")
    )
    rows = [
        {
            "cells": [
                person(item.appointment.membership.user),
                moment(item.starts_at),
                moment(item.ends_at),
                "Cancelado"
                if not item.is_active
                else "Suplencia"
                if item.substitute_for_id
                else "Habilitación",
                person(item.substitute_for.membership.user) if item.substitute_for else "—",
            ],
            "actions": [(reverse("portal:duty-edit", args=[item.id]), "Modificar periodo")],
        }
        for item in periods
    ]
    return page(
        request,
        "Calendario de habilitaciones",
        **administrators.administrative_status(context),
        form=form,
        submit="Programar habilitación",
        table_title="Calendario accesible por inicio y término",
        columns=[
            "Persona",
            "Inicio · Ciudad de México",
            "Término · Ciudad de México",
            "Tipo",
            "Suplencia de",
        ],
        rows=rows,
        links=[
            ("portal:vacation", "Programar vacaciones y suplencia"),
            ("portal:administrators", "Ver nombramientos"),
        ],
        intro=(
            "Los intervalos incluyen el inicio y excluyen el término. Se revisan también todos "
            "los conflictos futuros y la cobertura del último administrador; no se cuentan "
            "sesiones abiertas."
        ),
    )


@require_http_methods(["GET", "POST"])
def duty_edit(request: HttpRequest, identifier: UUID) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "system_admin.manage_duty_periods", recent=False)
    duty = get_object_or_404(
        AdministratorDutyPeriod,
        id=identifier,
        appointment__membership__institution_id=context.institution_id,
    )
    form = forms.ConfirmForm(
        request.POST or None, initial={"starts_at": duty.starts_at, "ends_at": duty.ends_at}
    )
    form.fields.update(
        {
            "starts_at": forms.date_field("Inicio (solo periodos futuros)"),
            "ends_at": forms.date_field("Nuevo término (vacío: abierto)"),
            "reason": django_forms.CharField(label="Motivo", min_length=8, max_length=240),
            "cancel": django_forms.BooleanField(
                label="Cancelar el periodo o terminarlo ahora", required=False
            ),
        }
    )
    if duty.starts_at <= timezone.now():
        form.fields["starts_at"].disabled = True
    if request.method == "POST" and form.is_valid():
        success, _ = operation(
            form, lambda: administrators.change_duty(context, identifier, **clean(form))
        )
        if success:
            return redirect("portal:duties")
    return page(
        request,
        "Modificar habilitación",
        form=form,
        intro=(
            "Se preserva el historial. No se permiten cambios retroactivos ni ampliaciones "
            "propias sin otro autorizador."
        ),
    )


@require_http_methods(["GET", "POST"])
def appointment_end(request: HttpRequest, identifier: UUID) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "system_admin.manage_appointments", recent=False)
    get_object_or_404(
        AdministratorAppointment, id=identifier, membership__institution_id=context.institution_id
    )
    form = forms.ConfirmForm(request.POST or None)
    form.fields.update(
        {
            "ends_at": forms.date_field("Término (vacío: ahora)"),
            "reason": django_forms.CharField(label="Motivo", min_length=8, max_length=240),
        }
    )
    if request.method == "POST" and form.is_valid():
        success, _ = operation(
            form, lambda: administrators.end_appointment(context, identifier, **clean(form))
        )
        if success:
            return redirect("portal:administrators")
    return page(
        request,
        "Terminar nombramiento",
        form=form,
        submit="Confirmar término",
        intro=(
            "Los periodos posteriores se cancelan y los que exceden el término se acortan. Se "
            "rechazará cualquier pérdida de cobertura administrativa."
        ),
    )


@require_http_methods(["GET", "POST"])
def vacation(request: HttpRequest) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "system_admin.manage_duty_periods", recent=False)
    form = forms.VacationForm(request.POST or None)
    periods = AdministratorDutyPeriod.objects.filter(
        appointment__membership__institution_id=context.institution_id, is_active=True
    ).select_related("appointment__membership__user__profile")
    choices(
        form,
        "duty_id",
        [
            (
                str(item.id),
                person(item.appointment.membership.user)
                + " · "
                + moment(item.starts_at)
                + " → "
                + moment(item.ends_at),
            )
            for item in periods
        ],
    )
    choices(form, "substitute_id", appointment_choices(context.institution_id))
    if request.method == "POST" and form.is_valid():
        success, _ = operation(
            form, lambda: administrators.schedule_vacation(context, **clean(form))
        )
        if success:
            return redirect("portal:duties")
    return page(
        request,
        "Vacaciones y suplencia",
        form=form,
        submit="Programar salida, suplencia y regreso",
        intro=(
            "La salida, la habilitación del suplente y el regreso se aplican juntos. Las "
            "vacaciones no cancelan otros roles institucionales ni amplían el periodo original."
        ),
    )


CATALOG_MODELS: dict[str, type[Company] | type[ServiceArea] | type[Specialty]] = {
    "company": Company,
    "service_area": ServiceArea,
    "specialty": Specialty,
}
CATALOG_TITLES = {
    "company": "Empresas",
    "service_area": "Áreas de trabajo",
    "specialty": "Especialidades",
}
CATALOG_ROUTES = {
    "company": "companies",
    "service_area": "service-areas",
    "specialty": "specialties",
}


@require_http_methods(["GET", "POST"])
def catalog(request: HttpRequest, kind: str, identifier: UUID | None = None) -> HttpResponse:
    context = request_context(request)
    scope = require_permission(context, kind + ".view", collection=True)
    model = CATALOG_MODELS[kind]
    query: Any = model.objects.filter(institution_id=context.institution_id)
    if kind == "service_area" and not scope.unrestricted:
        query = query.filter(id__in=scope.service_areas)
    item = get_object_or_404(query, id=identifier) if identifier else None
    editable = can(
        context, kind + ".manage", area_id=identifier if kind == "service_area" else None
    )
    initial = {key: getattr(item, key) for key in ["code", "name", "description"]} if item else {}
    if item:
        initial["active"] = item.is_active
    form = forms.CatalogForm(request.POST or None, initial=initial) if editable else None
    if request.method == "POST":
        if form is None:
            raise PermissionDenied
        if form.is_valid():
            success, _ = operation(
                form,
                lambda: directory.save_catalog(context, kind, identifier=identifier, **clean(form)),
            )
            if success:
                return redirect("portal:" + CATALOG_ROUTES[kind])
    pagination = Paginator(query, 25).get_page(request.GET.get("page"))
    rows = [
        {
            "cells": [
                entry.code,
                entry.name,
                entry.description,
                "Activo" if entry.is_active else "Inactivo",
            ],
            "actions": [
                (reverse("portal:" + CATALOG_ROUTES[kind] + "-edit", args=[entry.id]), "Editar")
            ],
        }
        for entry in pagination
    ]
    return page(
        request,
        CATALOG_TITLES[kind],
        form=form,
        columns=["Código", "Nombre", "Descripción", "Estado"],
        rows=rows,
        pagination=pagination,
        links=[("portal:staff", "Asignaciones de personal")]
        if kind != "specialty" and can(context, "service_area.manage")
        else [],
        intro="Catálogo institucional. Las inactivaciones conservan las referencias históricas.",
    )


@require_http_methods(["GET", "POST"])
def staff(request: HttpRequest) -> HttpResponse:
    context = request_context(request)
    scope = require_permission(context, "service_area.manage", collection=True, recent=False)
    areas = ServiceArea.objects.filter(institution_id=context.institution_id, is_active=True)
    if not scope.unrestricted:
        areas = areas.filter(id__in=scope.service_areas)
    form = forms.StaffForm(request.POST or None)
    choices(form, "membership_id", member_choices(context))
    choices(
        form,
        "company_id",
        [
            (str(item.id), item.name)
            for item in Company.objects.filter(
                institution_id=context.institution_id, is_active=True
            )
        ],
    )
    choices(form, "area_id", [(str(item.id), item.name) for item in areas])
    if request.method == "POST" and form.is_valid():
        success, _ = operation(form, lambda: directory.assign_staff(context, **clean(form)))
        if success:
            return redirect("portal:staff")
    records = (
        StaffAssignment.objects.filter(
            membership__institution_id=context.institution_id, service_area__in=areas
        )
        .select_related("membership__user__profile", "company", "service_area")
        .order_by("-starts_at")
    )
    rows = [
        {
            "cells": [
                person(item.membership.user),
                item.company.name,
                item.service_area.name,
                "Responsable" if item.is_manager else "Personal",
                moment(item.starts_at),
                moment(item.ends_at),
            ],
            "actions": [(reverse("portal:staff-end", args=[item.id]), "Terminar asignación")],
        }
        for item in records[:100]
    ]
    return page(
        request,
        "Personal y responsables de área",
        form=form,
        columns=["Persona", "Empresa", "Área", "Función", "Inicio", "Término"],
        rows=rows,
    )


@require_http_methods(["GET", "POST"])
def staff_end(request: HttpRequest, identifier: UUID) -> HttpResponse:
    context = request_context(request)
    item = get_object_or_404(
        StaffAssignment, id=identifier, membership__institution_id=context.institution_id
    )
    require_permission(context, "service_area.manage", area_id=item.service_area_id, recent=False)
    form = forms.ConfirmForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        success, _ = operation(form, lambda: directory.end_staff(context, identifier))
        if success:
            return redirect("portal:staff")
    return page(request, "Terminar asignación de personal", form=form)
