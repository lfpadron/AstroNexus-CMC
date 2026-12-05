import json

from django.core.paginator import Paginator
from django.http import HttpRequest, HttpResponse
from django.views.decorators.http import require_http_methods

from apps.audit.models import AuditEvent

from .authorization import request_context, require_permission
from .forms import ConfirmForm
from .portal import page
from .views import moment


@require_http_methods(["GET", "POST"])
def audit(request: HttpRequest) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "audit.view_administrative_events")
    query = AuditEvent.objects.filter(institution_id=context.institution_id).order_by(
        "-timestamp", "id"
    )
    form = ConfirmForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        require_permission(context, "audit.export_administrative_events")
        fields = [
            "id",
            "timestamp",
            "event_type",
            "actor_id",
            "entity_type",
            "entity_id",
            "correlation_id",
            "channel",
            "metadata",
        ]
        data = list(query.values(*fields)[:5000])
        response = HttpResponse(
            json.dumps(data, ensure_ascii=False, default=str), content_type="application/json"
        )
        response["Content-Disposition"] = 'attachment; filename="eventos-administrativos.json"'
        return response
    pagination = Paginator(query, 25).get_page(request.GET.get("page"))
    rows = [
        {
            "cells": [
                moment(item.timestamp),
                item.event_type,
                str(item.actor_id or "Administración local"),
                item.entity_type,
                str(item.entity_id or "—"),
                str(item.correlation_id),
            ],
            "actions": [],
        }
        for item in pagination
    ]
    return page(
        request,
        "Auditoría administrativa",
        form=form,
        submit="Exportar hasta 5000 eventos autorizados",
        columns=["Momento", "Evento", "Actor", "Entidad", "Referencia", "Correlación"],
        rows=rows,
        pagination=pagination,
        intro=(
            "Registro de solo adición. No incluye contraseñas, factores, tokens ni contenido de "
            "documentos. Los operadores privilegiados requieren controles de custodia "
            "independientes."
        ),
    )
