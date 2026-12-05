from typing import Any
from uuid import UUID

from django import forms as django_forms
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from apps.real_estate.models import Floor, Office
from apps.real_estate.queries import effectively_active

from . import forms, real_estate
from .authorization import request_context, require_permission
from .portal import operation, page
from .views import clean

KINDS = {
    "institution": "Instituciones",
    "campus": "Sedes",
    "building": "Edificios",
    "floor": "Pisos",
    "office": "Consultorios",
}
PARENTS = {"campus": "institution", "building": "campus", "floor": "building", "office": "floor"}


@require_http_methods(["GET"])
def catalog(request: HttpRequest, kind: str = "building") -> HttpResponse:
    context = request_context(request)
    query = real_estate.scoped_query(context, kind)
    if kind in {"floor", "office"} and request.GET.get("building"):
        try:
            building_id = UUID(request.GET["building"])
        except ValueError as exc:
            raise ValidationError("Edificio inválido.") from exc
        query = query.filter(building_id=building_id)
    pagination = Paginator(query.order_by("id"), 25).get_page(request.GET.get("page"))
    rows = []
    for item in pagination:
        actions = [(reverse("portal:real-estate-edit", args=[kind, item.id]), "Editar")]
        actions.append(
            (reverse("portal:real-estate-status", args=[kind, item.id]), "Cambiar estado")
        )
        if kind == "building":
            actions.extend(
                [
                    (reverse("portal:excel-upload", args=[item.id]), "Importar Excel"),
                    (reverse("portal:excel-export", args=[item.id]), "Exportar / plantilla"),
                ]
            )
        if kind == "office":
            actions.extend(
                [
                    (reverse("portal:office-rename", args=[item.id]), "Renombrar"),
                    (reverse("portal:office-move", args=[item.id]), "Mover de piso"),
                ]
            )
        rows.append(
            {
                "cells": [
                    getattr(item, "identifier", getattr(item, "code", "")),
                    getattr(item, "name", getattr(item, "description", "")),
                    str(item.id),
                    "Activo" if item.is_active else "Inactivo",
                    "Disponible" if effectively_active(item) else "No disponible",
                ],
                "actions": actions,
            }
        )
    links = [
        (reverse("portal:real-estate-kind", args=[key]), label) for key, label in KINDS.items()
    ]
    if kind in PARENTS:
        links.append(
            (reverse("portal:real-estate-create", args=[kind]), "Crear " + KINDS[kind].lower())
        )
    return page(
        request,
        "Catálogo inmobiliario · " + KINDS[kind],
        columns=["Código", "Nombre o descripción", "UUID", "Estado individual", "Estado efectivo"],
        rows=rows,
        pagination=pagination,
        direct_links=links,
        intro=(
            "Administración institucional con permisos explícitos. La indisponibilidad de un "
            "ancestro no modifica el estado individual ni el UUID de sus descendientes."
        ),
    )


def entity_form(
    kind: str, data: Any, initial: dict[str, Any], *, creating: bool
) -> forms.ConfirmForm:
    form = forms.ConfirmForm(data, initial=initial)
    if creating:
        form.fields["identifier" if kind == "office" else "code"] = django_forms.CharField(
            label="Identificador" if kind == "office" else "Código", max_length=32
        )
    if kind == "office":
        form.fields["description"] = django_forms.CharField(
            label="Descripción",
            max_length=500,
            required=False,
            widget=django_forms.Textarea(attrs={"rows": 3}),
        )
    else:
        form.fields["name"] = django_forms.CharField(label="Nombre", max_length=120)
    if kind == "campus":
        form.fields["address"] = django_forms.CharField(
            label="Dirección", max_length=300, required=False
        )
    if kind == "floor":
        form.fields["sort_order"] = django_forms.IntegerField(
            label="Orden de piso", min_value=-1000, max_value=1000
        )
    return form


@require_http_methods(["GET", "POST"])
def create(request: HttpRequest, kind: str) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "real_estate.create", collection=True, recent=False)
    parent_kind = PARENTS[kind]
    parents = real_estate.scoped_query(context, parent_kind)
    form = entity_form(kind, request.POST or None, {}, creating=True)
    form.fields["parent_id"] = django_forms.ChoiceField(
        label="Entidad superior",
        choices=[(str(item.id), f"{item.code} · {item.name}") for item in parents],
    )
    if request.method == "POST" and form.is_valid():
        success, _ = operation(
            form, lambda: real_estate.create(context, kind, parent_kind, **clean(form))
        )
        if success:
            return redirect("portal:real-estate-kind", kind=kind)
    return page(request, "Crear · " + KINDS[kind], form=form)


@require_http_methods(["GET", "POST"])
def edit(request: HttpRequest, kind: str, identifier: UUID) -> HttpResponse:
    context = request_context(request)
    target = get_object_or_404(real_estate.scoped_query(context, kind), id=identifier)
    initial = {
        key: getattr(target, key)
        for key in ["name", "description", "address", "sort_order"]
        if hasattr(target, key)
    }
    form = entity_form(kind, request.POST or None, initial, creating=False)
    if request.method == "POST" and form.is_valid():
        success, _ = operation(
            form, lambda: real_estate.modify(context, kind, identifier, "update", **clean(form))
        )
        if success:
            return redirect("portal:real-estate-kind", kind=kind)
    return page(
        request,
        "Editar · " + KINDS[kind],
        form=form,
        intro=(
            "El UUID, código y ubicación se conservan. Renombrar, mover o cambiar estado requiere "
            "una operación explícita."
        ),
    )


@require_http_methods(["GET", "POST"])
def explicit_change(request: HttpRequest, kind: str, identifier: UUID, action: str) -> HttpResponse:
    context = request_context(request)
    target = get_object_or_404(real_estate.scoped_query(context, kind), id=identifier)
    form = forms.ConfirmForm(request.POST or None)
    titles = {
        "status": "Cambiar estado",
        "rename": "Renombrar consultorio",
        "move": "Mover consultorio",
    }
    if action == "status":
        form.fields["active"] = django_forms.BooleanField(
            label="Estado individual activo", required=False, initial=target.is_active
        )
    elif action == "rename":
        form.fields["identifier"] = django_forms.CharField(
            label="Nuevo identificador", max_length=32
        )
    else:
        office = Office.objects.get(id=target.id)
        form.fields["floor_id"] = django_forms.ChoiceField(
            label="Piso destino",
            choices=[
                (str(item.id), item.code + " · " + item.name)
                for item in Floor.objects.filter(building_id=office.building_id)
            ],
        )
    if request.method == "POST" and form.is_valid():
        success, _ = operation(
            form, lambda: real_estate.modify(context, kind, identifier, action, **clean(form))
        )
        if success:
            return redirect("portal:real-estate-kind", kind=kind)
    return page(
        request,
        titles[action],
        form=form,
        submit="Confirmar operación explícita",
        intro=(
            "El cambio se audita con su actor y contexto institucional. El UUID permanente se "
            "conserva."
        ),
    )


@require_http_methods(["GET", "POST"])
def upload(request: HttpRequest, building_id: UUID) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "real_estate.import", building_id=building_id, recent=False)
    building = get_object_or_404(
        real_estate.scoped_query(context, "building", permission="real_estate.import"),
        id=building_id,
    )
    form = forms.ConfirmForm(request.POST or None, request.FILES or None)
    form.fields["file"] = django_forms.FileField(
        label="Archivo Excel (.xlsx, máximo 5 MiB)", allow_empty_file=False
    )
    form.fields["clear_blank"] = django_forms.BooleanField(
        label="Borrar las descripciones cuando la celda esté vacía", required=False
    )
    if request.method == "POST" and form.is_valid():
        source = form.cleaned_data["file"]
        if not source.name.lower().endswith(".xlsx"):
            form.add_error("file", "Se requiere un archivo .xlsx.")
        elif source.size > 5 * 1024 * 1024:
            form.add_error("file", "El archivo excede 5 MiB.")
        else:
            success, review = operation(
                form,
                lambda: real_estate.prepare_import(
                    context,
                    building_id,
                    source.read(),
                    clear_blank=form.cleaned_data["clear_blank"],
                ),
            )
            if success:
                return redirect("portal:excel-review", identifier=review.id)
    return page(
        request,
        "Importar Excel · " + building.name,
        form=form,
        multipart=True,
        submit="Validar y generar dry-run",
        intro=(
            "Esta carga no aplica cambios. La revisión queda ligada a su usuario, institución, "
            "edificio y contenido durante 30 minutos."
        ),
    )


@require_http_methods(["GET", "POST"])
def review(request: HttpRequest, identifier: UUID) -> HttpResponse:
    context = request_context(request)
    form = forms.ConfirmForm(request.POST or None)
    success, result = operation(form, lambda: real_estate.readable_review(context, identifier))
    if not success:
        return page(request, "Revisión no disponible", form=form)
    receipt, differences = result
    if request.method == "POST" and form.is_valid():
        success, applied = operation(form, lambda: real_estate.apply_review(context, identifier))
        if success:
            return page(
                request,
                "Importación aplicada",
                notice=(
                    f"Se aplicó una sola transacción: {applied['counts']['CREATE']} altas "
                    f"y {applied['counts']['UPDATE']} actualizaciones."
                ),
                links=[("portal:real-estate", "Volver al catálogo")],
            )
    return page(
        request,
        "Revisión de importación Excel",
        template="identity/excel_review.html",
        form=form,
        receipt=receipt,
        differences=differences,
        submit="Aplicar exactamente esta revisión",
        intro=(
            "Revise los valores anteriores y posteriores. Si el archivo o catálogo cambian, la "
            "revisión se rechaza. No se aplican filas parciales."
        ),
    )


@require_http_methods(["GET", "POST"])
def export(request: HttpRequest, building_id: UUID) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "real_estate.export", building_id=building_id, recent=False)
    get_object_or_404(
        real_estate.scoped_query(context, "building", permission="real_estate.export"),
        id=building_id,
    )
    form = forms.ConfirmForm(request.POST or None)
    form.fields["format"] = django_forms.ChoiceField(
        label="Formato",
        choices=[
            ("compatible", "Excel compatible para reimportar"),
            ("report", "Excel de consulta con UUID"),
            ("template", "Plantilla vacía con pisos permitidos"),
        ],
    )
    if request.method == "POST" and form.is_valid():
        mode = form.cleaned_data["format"]
        success, data = operation(
            form,
            lambda: real_estate.export(
                context, building_id, template=mode == "template", compatible=mode == "compatible"
            ),
        )
        if success:
            response = HttpResponse(
                data,
                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
            response["Content-Disposition"] = 'attachment; filename="consultorios.xlsx"'
            return response
    return page(
        request,
        "Exportar catálogo autorizado",
        form=form,
        submit="Generar descarga",
        intro=(
            "La descarga incluye exclusivamente el edificio autorizado y queda registrada en "
            "auditoría."
        ),
    )
