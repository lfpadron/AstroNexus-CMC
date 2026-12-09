"""Private, accessible ticket portal with explicit confirmed command forms."""

from uuid import UUID

from django import forms as django_forms
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.http import content_disposition_header
from django.views.decorators.http import require_http_methods

from apps.identity.authorization import request_context, require_permission
from apps.identity.forms import ConfirmForm
from apps.identity.models import InstitutionMembership, ServiceArea
from apps.identity.portal import operation, page
from apps.identity.views import clean
from apps.real_estate.queries import EFFECTIVE_OFFICE, office_query
from apps.real_estate.widgets import office_field
from apps.real_estate_relationships.models import PersonRecord

from . import administration, attachments, forms, queries, services, workbooks
from .authorization import permission_scope, visible_tickets
from .commands import action_allowed, execute
from .models import PRIORITIES, STATES, TicketMandate, TicketPolicy
from .policy import TICKET_POWERS

EMERGENCY = (
    "Este portal no sustituye los protocolos de emergencia. "
    "Ante riesgo inmediato, use los canales de emergencia del CMC."
)


def private(response: HttpResponse) -> HttpResponse:
    response["Cache-Control"] = "no-store, private"
    response["Referrer-Policy"] = "no-referrer"
    response["X-Content-Type-Options"] = "nosniff"
    return response


def filter_values(request: HttpRequest) -> tuple[forms.FilterForm, queries.TicketFilters | None]:
    context = request_context(request)
    form = forms.FilterForm(context, request.GET or None)
    if not request.GET:
        return form, queries.TicketFilters()
    try:
        return form, form.filters()
    except ValidationError as exc:
        form.add_error(None, exc)
        return form, None


def invalid_filters(request: HttpRequest, form: forms.FilterForm) -> HttpResponse:
    response = private(
        page(
            request, "Revise los filtros", template="tickets/invalid-filters.html", filter_form=form
        )
    )
    response.status_code = 400
    return response


@require_http_methods(["GET"])
def index(request: HttpRequest) -> HttpResponse:
    context = request_context(request)
    form, filters = filter_values(request)
    if filters is None:
        return invalid_filters(request, form)
    query = queries.select_tickets(context, filters)
    mode = request.GET.get("view", "mine")
    if mode == "mine":
        query = query.filter(creator_id=context.actor_id)
    elif mode == "unassigned":
        if not (
            permission_scope(context, "ticket.view_area")
            or permission_scope(context, "ticket.view_all")
        ):
            raise PermissionDenied("La cola requiere acceso vigente de atención o coordinación.")
        query = queries.unassigned(query)
    elif mode != "all":
        form.add_error(None, "Vista no reconocida.")
        return invalid_filters(request, form)
    pagination = Paginator(query.order_by("-opened_at", "-id"), 25).get_page(
        request.GET.get("page", "1")
    )
    rest = request.GET.copy()
    rest.pop("page", None)
    rows = [
        {"ticket": item, "state": STATES[item.state], "priority": PRIORITIES[item.priority]}
        for item in pagination
    ]
    return private(
        page(
            request,
            "Mis tickets" if mode == "mine" else "Tickets autorizados",
            template="tickets/list.html",
            filter_form=form,
            ticket_rows=rows,
            pagination=pagination,
            query_string=rest.urlencode(),
            mode=mode,
            emergency=EMERGENCY,
            can_create=permission_scope(context, "ticket.create") is not None,
            can_queue=bool(
                permission_scope(context, "ticket.view_area")
                or permission_scope(context, "ticket.view_all")
            ),
        )
    )


@require_http_methods(["GET", "POST"])
def create(request: HttpRequest) -> HttpResponse:
    context = request_context(request)
    form = forms.CreateTicketForm(context, request.POST or None)
    if request.method == "POST" and form.is_valid():
        success, item = operation(form, lambda: services.create_ticket(context, **form.command()))
        if success:
            return private(redirect("tickets:detail", identifier=item.id))
    return private(
        page(request, "Nuevo ticket", form=form, submit="Registrar ticket", intro=EMERGENCY)
    )


@require_http_methods(["GET"])
def detail(request: HttpRequest, identifier: UUID) -> HttpResponse:
    context = request_context(request)
    data = queries.detail(context, identifier)
    ticket = data["ticket"]
    actions = [
        (reverse("tickets:action", args=[identifier, key]), label)
        for key, label in forms.ACTION_LABELS.items()
        if action_allowed(context, ticket, key)
    ]
    return private(
        page(
            request,
            ticket.folio,
            template="tickets/detail.html",
            **data,
            action_links=actions,
            state_label=STATES[ticket.state],
            priority_label=PRIORITIES[ticket.priority],
            location_label=workbooks.location_text(ticket),
            emergency=EMERGENCY,
            window_expired=ticket.state == "RESOLVED" and timezone.now() >= ticket.close_deadline,
        )
    )


@require_http_methods(["GET", "POST"])
def action(request: HttpRequest, identifier: UUID, action: str) -> HttpResponse:
    context = request_context(request)
    ticket = visible_tickets(context).filter(id=identifier).first()
    if not ticket or not action_allowed(context, ticket, action):
        raise PermissionDenied("La operación no está disponible en su ámbito o estado actual.")
    form = forms.action_form(context, ticket, action, request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        success, _ = operation(form, lambda: execute(context, ticket, action, form.cleaned_data))
        if success:
            return private(redirect("tickets:detail", identifier=ticket.id))
    intro = f"{ticket.folio}: {ticket.title}. "
    if action == "internal-note":
        intro += "Esta nota es interna. El solicitante no podrá verla."
    elif action == "accept":
        intro += (
            "Al aceptar la solución, el ticket queda cerrado. "
            "Una incidencia posterior requiere un ticket nuevo."
        )
    elif action == "rebound":
        intro += "La solución anterior se conserva y se abre un ciclo nuevo de atención."
    elif action == "resolve":
        intro += (
            "El solicitante tendrá cinco días naturales de México "
            "para aceptar o rechazar la solución."
        )
    elif action == "cancel":
        intro += "La cancelación es definitiva y conserva el historial."
    return private(
        page(
            request,
            forms.ACTION_LABELS[action],
            form=form,
            multipart=action == "upload",
            submit=forms.ACTION_LABELS[action],
            intro=intro,
            direct_links=[(reverse("tickets:detail", args=[identifier]), "Volver al ticket")],
        )
    )


@require_http_methods(["GET"])
def download(request: HttpRequest, identifier: UUID, attachment_id: UUID) -> HttpResponse:
    content, media, name = attachments.download(request_context(request), identifier, attachment_id)
    response = HttpResponse(content, content_type=media)
    response["Content-Disposition"] = content_disposition_header(True, name) or "attachment"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return private(response)


@require_http_methods(["GET"])
def dashboard(request: HttpRequest) -> HttpResponse:
    form, filters = filter_values(request)
    if filters is None:
        return invalid_filters(request, form)
    data = queries.metrics(request_context(request), filters)
    titles = {
        "unique_tickets": "Tickets únicos",
        "cycles": "Ciclos de atención",
        "rebounds": "Rebotes",
        "unassigned": "Pendientes sin responsable vigente",
        "manual_closures": "Cierres aceptados",
        "automatic_closures": "Cierres por vencimiento",
        "average_wait_hours": "Espera media inicial (horas)",
        "average_first_resolution_hours": "Primera resolución media (horas)",
        "average_final_resolution_hours": "Resolución definitiva media (horas)",
        "average_pending_age_hours": "Antigüedad media pendiente (horas)",
    }
    cards = [
        {
            "title": label,
            "value": "Sin observaciones"
            if data[key] is None
            else round(data[key], 2)
            if isinstance(data[key], float)
            else data[key],
        }
        for key, label in titles.items()
    ]
    return private(
        page(
            request,
            "Supervisión de tickets",
            template="tickets/dashboard.html",
            filter_form=form,
            cards=cards,
            state_counts=[(STATES[key], value) for key, value in data["states"].items()],
            area_counts=data["areas"].items(),
            priority_counts=[
                (PRIORITIES[key], data["priorities"][key]) for key in reversed(PRIORITIES)
            ],
            intro=(
                "Los cierres por vencimiento no representan satisfacción. "
                "Las duraciones son descriptivas; no se aplica un SLA ni se clasifican empleados."
            ),
        )
    )


@require_http_methods(["GET", "POST"])
def export(request: HttpRequest) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "ticket.export", collection=True, recent=False)
    filter_form, filters = filter_values(request)
    if filters is None:
        return invalid_filters(request, filter_form)
    form = ConfirmForm(request.POST or None)
    if permission_scope(context, "ticket.export_internal"):
        form.fields["include_internal"] = django_forms.BooleanField(
            label="Incluir notas internas confidenciales con permiso separado", required=False
        )
    if request.method == "POST" and form.is_valid():
        success, content = operation(
            form,
            lambda: workbooks.export_tickets(
                context, filters, include_internal=form.cleaned_data.get("include_internal", False)
            ),
        )
        if success:
            response = HttpResponse(
                content,
                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
            response["Content-Disposition"] = 'attachment; filename="CMC-incidentes-y-rebotes.xlsx"'
            return private(response)
    return private(
        page(
            request,
            "Exportar incidentes y rebotes",
            template="tickets/export.html",
            filter_form=filter_form,
            form=form,
            submit="Generar Excel privado",
            intro=(
                "El filtro selecciona tickets. El archivo contiene todos sus ciclos "
                "y transiciones, "
                "incluso fuera del intervalo elegido. "
                "La exportación ordinaria excluye notas internas."
            ),
        )
    )


@require_http_methods(["GET"])
def alerts(request: HttpRequest) -> HttpResponse:
    context = request_context(request)
    pagination = Paginator(queries.notifications(context), 25).get_page(
        request.GET.get("page", "1")
    )
    labels = {
        "RECEIVED": "Ticket recibido",
        "CLAIMED": "Responsable asignado",
        "TRANSFERRED": "Área actualizada",
        "UNASSIGNED": "Pendiente de asignación",
        "UNASSIGNED_REMINDER": "Recordatorio de asignación pendiente",
        "RESOLVED": "Solución disponible",
        "REBOUNDED": "Nuevo ciclo de atención",
        "RECURRENCE": "Rebotes reiterados",
        "INFORMATION_REQUESTED": "Información solicitada",
        "INFORMATION_RECEIVED": "Información recibida",
        "CLOSED": "Ticket cerrado",
        "CANCELLED": "Ticket cancelado",
    }
    rows = [
        {
            "cells": [
                item.ticket.folio,
                labels.get(item.kind, "Actividad del ticket"),
                item.occurred_at.astimezone(services.MEXICO).strftime("%d/%m/%Y %H:%M"),
            ],
            "actions": [(reverse("tickets:detail", args=[item.ticket_id]), "Consultar ticket")],
        }
        for item in pagination
    ]
    return private(
        page(
            request,
            "Avisos de tickets",
            columns=["Folio", "Aviso", "Fecha local"],
            rows=rows,
            pagination=pagination,
            intro=(
                "Avisos internos sujetos a su acceso vigente. "
                "No se envían correos ni se muestra contenido de notas internas."
            ),
        )
    )


@require_http_methods(["GET", "POST"])
def areas(request: HttpRequest) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "ticket.manage_service_areas", collection=True, recent=False)
    form = ConfirmForm(request.POST or None)
    form.fields.update(
        identifier=forms.choice(
            "Área a modificar (vacío para crear)",
            ServiceArea.objects.filter(institution_id=context.institution_id).values_list(
                "id", "name"
            ),
            required=False,
        ),
        code=django_forms.CharField(label="Código", max_length=32),
        name=django_forms.CharField(label="Nombre", max_length=120),
        description=django_forms.CharField(label="Descripción", max_length=500, required=False),
        sort_order=django_forms.IntegerField(
            label="Orden", min_value=0, max_value=10000, initial=0
        ),
        active=django_forms.BooleanField(label="Área activa", required=False, initial=True),
    )
    if request.method == "POST" and form.is_valid():
        success, _ = operation(form, lambda: administration.save_area(context, **clean(form)))
        if success:
            return private(redirect("tickets:areas"))
    return private(
        page(
            request,
            "Configurar áreas de tickets",
            form=form,
            intro=(
                "Para desactivar un área, primero transfiera sus tickets pendientes. "
                "El historial conserva sus referencias."
            ),
        )
    )


@require_http_methods(["GET", "POST"])
def policy(request: HttpRequest) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "ticket.manage_service_areas", collection=True, recent=False)
    item = TicketPolicy.objects.filter(institution_id=context.institution_id).first()
    form = ConfirmForm(
        request.POST or None,
        initial={
            "prefix": item.folio_prefix if item else "CMC",
            "reminder_hours": item.reminder_hours if item else 24,
            "recurrence_threshold": item.recurrence_threshold if item else 2,
            "attachment_total_bytes": item.attachment_total_bytes if item else 104857600,
        },
    )
    form.fields.update(
        prefix=django_forms.CharField(label="Prefijo de folio", max_length=12),
        reminder_hours=django_forms.IntegerField(
            label="Recordatorio sin responsable (horas)", min_value=1, max_value=720
        ),
        recurrence_threshold=django_forms.IntegerField(
            label="Rebotes para aviso de recurrencia", min_value=1, max_value=100
        ),
        attachment_total_bytes=django_forms.IntegerField(
            label="Límite acumulado de adjuntos (bytes)", min_value=1024, max_value=1073741824
        ),
    )
    if request.method == "POST" and form.is_valid():
        success, _ = operation(form, lambda: administration.save_policy(context, **clean(form)))
        if success:
            return private(redirect("tickets:policy"))
    return private(
        page(
            request,
            "Política de tickets",
            form=form,
            intro=(
                "Los cambios se aplican a operaciones nuevas. "
                "Los folios y plazos ya registrados conservan sus valores."
            ),
        )
    )


@require_http_methods(["GET", "POST"])
def mandates(request: HttpRequest, identifier: UUID | None = None) -> HttpResponse:
    context = request_context(request)
    scope = require_permission(context, "ticket.manage_mandates", collection=True, recent=False)
    if not scope.unrestricted:
        raise PermissionDenied("Se requiere permiso institucional para administrar mandatos.")
    form = ConfirmForm(request.POST or None)
    if identifier:
        item = TicketMandate.objects.filter(
            id=identifier, institution_id=context.institution_id, is_active=True
        ).first()
        if not item:
            raise PermissionDenied("Mandato no disponible.")
        if request.method == "POST" and form.is_valid():
            success, _ = operation(form, lambda: administration.end_mandate(context, identifier))
            if success:
                return private(redirect("tickets:mandates"))
        return private(
            page(
                request,
                "Revocar mandato de tickets",
                form=form,
                submit="Revocar facultades",
                intro=(
                    "Las facultades se retiran de inmediato. "
                    "Se conserva el mandato y el historial de tickets."
                ),
            )
        )
    members = (
        InstitutionMembership.objects.filter(
            institution_id=context.institution_id, is_active=True, user__is_active=True
        )
        .exclude(user_id=context.actor_id)
        .select_related("user__profile")
    )
    persons = PersonRecord.objects.filter(
        institution_id=context.institution_id, is_active=True
    ).select_related("profile")
    form.fields.update(
        membership_id=forms.choice(
            "Representante con cuenta",
            [(item.id, workbooks.actor_name(item.user)) for item in members],
        ),
        person_id=forms.choice(
            "Persona representada del padrón",
            [(item.id, f"{item.profile.first_name} {item.profile.last_name}") for item in persons],
        ),
        office_id=office_field(
            office_query().filter(
                EFFECTIVE_OFFICE, building__campus__institution_id=context.institution_id
            ),
            "Consultorio del mandato (opcional)",
            required=False,
        ),
        powers=django_forms.MultipleChoiceField(
            label="Facultades expresas",
            choices=TICKET_POWERS.items(),
            widget=django_forms.CheckboxSelectMultiple,
        ),
        starts_at=django_forms.DateTimeField(
            label="Inicio (México)",
            widget=django_forms.DateTimeInput(attrs={"type": "datetime-local"}),
        ),
        ends_at=django_forms.DateTimeField(
            label="Fin opcional (México)",
            required=False,
            widget=django_forms.DateTimeInput(attrs={"type": "datetime-local"}),
        ),
        reason=django_forms.CharField(
            label="Motivo de la autorización", max_length=1000, widget=django_forms.Textarea
        ),
    )
    form.order_fields([key for key in form.fields if key != "confirm"] + ["confirm"])
    if request.method == "POST" and form.is_valid():
        success, _ = operation(form, lambda: administration.create_mandate(context, **clean(form)))
        if success:
            return private(redirect("tickets:mandates"))
    pagination = Paginator(
        TicketMandate.objects.filter(institution_id=context.institution_id)
        .select_related("person__profile", "membership__user__profile")
        .order_by("-created_at", "id"),
        25,
    ).get_page(request.GET.get("page", "1"))
    now = timezone.now()
    rows = [
        {
            "cells": [
                item.person.profile.first_name + " " + item.person.profile.last_name,
                workbooks.actor_name(item.membership.user),
                "Revocada"
                if not item.is_active
                else "Programada"
                if item.starts_at > now
                else "Finalizada"
                if item.ends_at and item.ends_at <= now
                else "Vigente",
            ],
            "actions": [(reverse("tickets:end-mandate", args=[item.id]), "Revocar facultades")]
            if item.is_active
            else [],
        }
        for item in pagination
    ]
    return private(
        page(
            request,
            "Mandatos personales para tickets",
            form=form,
            columns=["Persona representada", "Representante", "Facultades"],
            rows=rows,
            pagination=pagination,
            intro=(
                "La persona representada puede no tener cuenta. "
                "Cada mandato exige facultades, vigencia y motivo; "
                "no concede permisos generales del padrón."
            ),
        )
    )
