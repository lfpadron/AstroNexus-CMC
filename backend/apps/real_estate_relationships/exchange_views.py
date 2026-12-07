"""Seven-mode exchange center, using the existing catalog gateway for offices."""

from typing import Any, cast
from uuid import UUID

from django import forms
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from apps.identity import real_estate as catalog_gateway
from apps.identity.authorization import request_context, require_permission
from apps.identity.forms import ConfirmForm
from apps.identity.portal import operation, page
from apps.real_estate.models import Building

from . import exports, imports
from .forms import identifiers
from .views import allowed
from .workbooks import LABELS, filename


@require_http_methods(["GET"])
def center(request: HttpRequest) -> HttpResponse:
    context = request_context(request)
    if not (
        allowed(context, "registry.import")
        or allowed(context, "registry.export")
        or allowed(context, "real_estate.import")
        or allowed(context, "real_estate.export")
    ):
        raise PermissionDenied("No tiene permisos de intercambio.")
    modes = []
    for mode, label in LABELS.items():
        permission = "real_estate.import" if mode == "offices" else "registry.import"
        export_permission = "real_estate.export" if mode == "offices" else "registry.export"
        if allowed(context, permission) or allowed(context, export_permission):
            modes.append({"label": label, "url": reverse("registry:exchange-mode", args=[mode])})
    return page(
        request,
        "Importaciones y exportaciones",
        template="registry/exchange.html",
        modes=modes,
        intro=(
            "Descarga una plantilla vacía, carga el archivo y revisa la simulación antes "
            "de confirmar. Las filas ausentes se conservan. Las invitaciones se tramitan "
            "individualmente después."
        ),
    )


@require_http_methods(["GET", "POST"])
def exchange(request: HttpRequest, mode: str) -> HttpResponse:
    context = request_context(request)
    permission = "real_estate.import" if mode == "offices" else "registry.import"
    export_permission = "real_estate.export" if mode == "offices" else "registry.export"
    import_allowed, export_allowed = (
        allowed(context, permission),
        allowed(context, export_permission),
    )
    if not import_allowed and not export_allowed:
        raise PermissionDenied("No tiene permisos para esta modalidad.")
    form = ConfirmForm(request.POST or None, request.FILES or None)
    actions = []
    if import_allowed:
        actions += [
            ("template", "Descargar plantilla vacía"),
            ("simulate", "Cargar y simular importación"),
        ]
    if export_allowed:
        actions += [
            ("compatible", "Exportar datos compatibles con importación"),
            ("current", "Exportar consulta de relaciones vigentes"),
            ("history", "Exportar consulta histórica"),
        ]
    form.fields["action"] = forms.ChoiceField(label="Operación", choices=actions)
    buildings = Building.objects.filter(
        campus__institution_id=context.institution_id
    ).select_related("campus")
    if mode == "offices":
        scope = require_permission(
            context,
            permission if import_allowed else export_permission,
            collection=True,
            recent=False,
        )
        if not scope.unrestricted:
            buildings = buildings.filter(id__in=scope.buildings)
    form.fields["building_id"] = identifiers(
        "Torre de los consultorios",
        [(str(item.id), item.campus.name + " · " + item.name) for item in buildings],
        required=mode in {"offices", "integral"},
    )
    if mode not in {"offices", "integral"}:
        del form.fields["building_id"]
    form.fields["file"] = forms.FileField(
        label="Archivo Excel (solo para simular)",
        required=False,
        widget=forms.FileInput(attrs={"accept": ".xlsx"}),
    )
    form.order_fields([key for key in form.fields if key != "confirm"] + ["confirm"])
    if request.method == "POST" and form.is_valid():
        action, building_id = form.cleaned_data["action"], form.cleaned_data.get("building_id")
        source = form.cleaned_data.get("file")
        if action == "simulate":
            if not source or not source.name.lower().endswith(".xlsx"):
                form.add_error("file", "Seleccione un archivo .xlsx.")
            elif source.size > 5 * 1024 * 1024:
                form.add_error("file", "El archivo excede 5 MiB.")
            else:
                success, result = operation(
                    form,
                    lambda: (
                        catalog_gateway.prepare_import(
                            context, cast(UUID, building_id), source.read()
                        )
                        if mode == "offices"
                        else imports.prepare_import(
                            context, mode, source.read(), building_id=building_id
                        )
                    ),
                )
                if success:
                    return redirect(
                        "portal:excel-review" if mode == "offices" else "registry:review",
                        identifier=result.id,
                    )
        else:
            success, data = operation(
                form,
                lambda: (
                    exports.template(context, mode, building_id=building_id)
                    if action == "template"
                    else exports.export(
                        context,
                        mode,
                        building_id=building_id,
                        compatible=action == "compatible",
                        history=action == "history",
                    )
                ),
            )
            if success:
                response = HttpResponse(
                    data,
                    content_type=(
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                    ),
                )
                name = (
                    filename(mode)
                    if action == "template"
                    else "exportacion-" + action + "-" + filename(mode)
                )
                response["Content-Disposition"] = f'attachment; filename="{name}"'
                response["Cache-Control"] = "no-store, private"
                return response
    return page(
        request,
        "Intercambio Excel · " + LABELS[mode],
        template="registry/exchange_form.html",
        form=form,
        multipart=True,
        submit="Continuar con la operación seleccionada",
        intro=(
            "Simular no modifica el padrón. La revisión privada vence en 30 minutos y solo"
            " puede aplicarse una vez, después de confirmar sus diferencias."
        ),
        mode=mode,
    )


@require_http_methods(["GET", "POST"])
def review(request: HttpRequest, identifier: UUID) -> HttpResponse:
    context = request_context(request)
    form = ConfirmForm(request.POST or None)
    success, result = operation(form, lambda: imports.readable_review(context, identifier))
    if not success:
        return page(
            request,
            "Revisión no disponible",
            form=form,
            direct_links=[(reverse("registry:exchange"), "Volver a cargar un archivo")],
        )
    receipt, differences = result
    if request.method == "POST" and form.is_valid():
        success, result = operation(
            form, lambda: imports.apply_review(context, identifier, confirmed=True)
        )
        if success:
            return redirect("registry:result", identifier=identifier)
    return page(
        request,
        "Revisión privada de importación",
        template="registry/review.html",
        form=form,
        receipt=receipt,
        differences=differences,
        submit="Confirmar aplicación atómica",
        direct_links=[
            (
                reverse("registry:exchange-mode", args=[receipt.mode]),
                "Corregir archivo y volver a simular",
            )
        ],
    )


@require_http_methods(["GET"])
def result(request: HttpRequest, identifier: UUID) -> HttpResponse:
    context = request_context(request)
    receipt = imports.reviewed_import(context, identifier, usable=False)
    if receipt.consumed_at is None:
        raise ValidationError("La importación no se ha aplicado.")
    cards: list[dict[str, Any]] = [
        {"title": label, "value": receipt.plan["counts"][key]}
        for key, label in [
            ("CREATE", "Altas"),
            ("UPDATE", "Actualizaciones"),
            ("UNCHANGED", "Sin cambios"),
        ]
    ]
    return page(
        request,
        "Importación aplicada",
        cards=cards,
        notice=(
            "Los cambios se aplicaron en una sola transacción. No se crearon cuentas ni se"
            " enviaron invitaciones."
        ),
        direct_links=[
            (reverse("registry:exchange"), "Volver al centro de intercambio"),
            (
                reverse("registry:list", args=["persons"]),
                "Revisar personas y gestionar invitaciones individuales",
            ),
        ],
    )
