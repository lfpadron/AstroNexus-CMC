"""Internal v1 contracts with explicit commands and session CSRF enforcement."""

from collections.abc import Mapping
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError as DomainValidationError
from django.core.paginator import EmptyPage, Paginator
from django.db import IntegrityError
from django.http import HttpResponse
from django.urls import path, reverse
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.identity.authorization import request_context

from . import forms, queries, services, views
from .authorization import TicketConflict, visible_tickets
from .commands import execute
from .models import ServiceTicket


def ticket_data(item: ServiceTicket) -> dict[str, Any]:
    return {
        "id": str(item.id),
        "folio": item.folio,
        "title": item.title,
        "description": item.description,
        "state": item.state,
        "version": item.version,
        "area": {"id": str(item.area_id), "name": item.area.name},
        "priority": item.priority,
        "location": item.location_snapshot,
        "current_cycle": item.current_cycle_number,
        "opened_at": item.opened_at,
        "last_transition_at": item.last_transition_at,
        "close_deadline": item.close_deadline,
        "closed_at": item.closed_at,
        "cancelled_at": item.cancelled_at,
        "close_type": item.close_type,
    }


def check_fields(data: Any, allowed: set[str]) -> None:
    if not isinstance(data, Mapping) or set(data) - allowed:
        raise ValidationError("La solicitud contiene campos no definidos en el contrato.")


def paginate(request: Request, items: Any) -> tuple[Any, dict[str, int | None]]:
    try:
        size = int(request.query_params.get("limit", "25"))
        number = int(request.query_params.get("page", "1"))
        if not 1 <= size <= 100 or number < 1:
            raise ValueError
        page = Paginator(items, size).page(number)
    except (ValueError, EmptyPage) as exc:
        raise ValidationError("Use una página válida y un límite entre 1 y 100.") from exc
    return page, {
        "count": page.paginator.count,
        "page": number,
        "limit": size,
        "next_page": page.next_page_number() if page.has_next() else None,
    }


class TicketPermission(BasePermission):
    def has_permission(self, request: Request, view: Any) -> bool:
        visible_tickets(request_context(request._request))
        return request.method in {"GET", "POST", "HEAD", "OPTIONS"}


class TicketAPI(APIView):
    permission_classes = [TicketPermission]
    authentication_classes = [SessionAuthentication]

    def handle_exception(self, exc: Exception) -> Response:
        if isinstance(exc, TicketConflict):
            return Response({"code": "ticket_conflict", "detail": exc.messages}, status=409)
        if isinstance(exc, DomainValidationError):
            return Response({"code": "invalid_request", "detail": exc.messages}, status=400)
        if isinstance(exc, IntegrityError):
            return Response(
                {
                    "code": "ticket_conflict",
                    "detail": (
                        "El estado cambió o existe un conflicto de integridad. Revise el ticket."
                    ),
                },
                status=409,
            )
        return super().handle_exception(exc)

    def finalize_response(self, request: Request, response: Any, *args: Any, **kwargs: Any) -> Any:
        return views.private(super().finalize_response(request, response, *args, **kwargs))


class Tickets(TicketAPI):
    def get(self, request: Request) -> Response:
        context = request_context(request._request)
        form = forms.FilterForm(context, request.query_params)
        check_fields(request.query_params, set(form.fields) | {"page", "limit"})
        filters = form.filters()
        page, meta = paginate(request, queries.select_tickets(context, filters))
        return Response({**meta, "results": [ticket_data(item) for item in page]})

    def post(self, request: Request) -> Response:
        context = request_context(request._request)
        form = forms.CreateTicketForm(context, request.data)
        check_fields(request.data, set(form.fields))
        if not form.is_valid():
            raise ValidationError(form.errors.get_json_data())
        item = services.create_ticket(context, **form.command())
        return Response(ticket_data(item), status=201)


class TicketDetail(TicketAPI):
    def get(self, request: Request, identifier: UUID) -> Response:
        check_fields(request.query_params, set())
        data = queries.detail(request_context(request._request), identifier)
        return Response(
            {
                **ticket_data(data["ticket"]),
                "history": {
                    "cycles": len(data["cycles"]),
                    "transitions": len(data["transitions"]),
                    "entries": data["entries"].count(),
                    "attachments": data["attachments"].count(),
                },
                "portal_url": reverse("tickets:detail", args=[identifier]),
            }
        )


class TicketHistory(TicketAPI):
    def get(self, request: Request, identifier: UUID, kind: str) -> Response:
        if kind not in {
            "cycles",
            "transitions",
            "entries",
            "attachments",
            "information_requests",
            "relations",
            "assignments",
        }:
            raise ValidationError("Colección de historial no definida.")
        check_fields(request.query_params, {"page", "limit"})
        data = queries.detail(request_context(request._request), identifier)
        page, meta = paginate(request, data[kind])
        rows = []
        for item in page:
            if kind == "cycles":
                row = {
                    "id": str(item.id),
                    "number": item.number,
                    "previous_id": str(item.previous_id) if item.previous_id else None,
                    "started_at": item.started_at,
                    "in_progress_at": item.in_progress_at,
                    "resolved_at": item.resolved_at,
                    "close_deadline": item.close_deadline,
                    "closed_at": item.closed_at,
                    "cancelled_at": item.cancelled_at,
                    "result": item.result,
                    "close_type": item.close_type,
                    "rebound_reason": item.rebound_reason,
                    "initial_area": item.initial_area.name,
                    "final_area": item.final_area.name,
                }
            elif kind == "transitions":
                row = {
                    "id": str(item.id),
                    "cycle": item.cycle.number,
                    "sequence": item.sequence,
                    "occurred_at": item.occurred_at,
                    "before_state": item.before_state,
                    "after_state": item.after_state,
                    "kind": item.kind,
                    "actor_kind": item.actor_kind,
                    "reason": item.reason,
                    "area": item.area.name,
                    "correlation_id": str(item.correlation_id),
                }
            elif kind == "entries":
                row = {
                    "id": str(item.id),
                    "cycle": item.cycle.number,
                    "kind": item.kind,
                    "visibility": item.visibility,
                    "text": item.text,
                    "occurred_at": item.occurred_at,
                }
            elif kind == "attachments":
                row = {
                    "id": str(item.id),
                    "cycle": item.cycle.number,
                    "name": item.upload.original_name,
                    "media_type": item.upload.media_type,
                    "bytes": item.upload.sanitized_bytes,
                    "visibility": item.visibility,
                    "validation_state": item.upload.validation_state,
                    "download_url": reverse("tickets:download", args=[identifier, item.id]),
                }
            elif kind == "information_requests":
                row = {
                    "id": str(item.id),
                    "question": item.question.text,
                    "response": item.response.text if item.response else None,
                    "expires_at": item.expires_at,
                    "closed_at": item.closed_at,
                }
            elif kind == "relations":
                row = {
                    "id": str(item.id),
                    "kind": item.kind,
                    "target_id": str(item.target_id),
                    "target_folio": item.target.folio,
                }
            else:
                row = {
                    "id": str(item.id),
                    "membership_id": str(item.membership_id),
                    "area_id": str(item.area_id),
                    "starts_at": item.starts_at,
                    "ends_at": item.ends_at,
                    "reason": item.reason,
                }
            rows.append(row)
        return Response({**meta, "results": rows})


class TicketCommand(TicketAPI):
    def post(self, request: Request, identifier: UUID, action: str) -> Response:
        if action not in forms.ACTION_LABELS:
            raise ValidationError("Comando no definido.")
        context = request_context(request._request)
        ticket = queries.detail(context, identifier)["ticket"]
        form = forms.action_form(context, ticket, action, request.data, request.FILES)
        check_fields(request.data, set(form.fields))
        if not form.is_valid():
            raise ValidationError(form.errors.get_json_data())
        execute(context, ticket, action, form.cleaned_data)
        ticket.refresh_from_db()
        return Response(ticket_data(ticket))


class TicketMetrics(TicketAPI):
    def get(self, request: Request) -> Response:
        context = request_context(request._request)
        form = forms.FilterForm(context, request.query_params)
        check_fields(request.query_params, set(form.fields))
        return Response(queries.metrics(context, form.filters()))


class TicketAlerts(TicketAPI):
    def get(self, request: Request) -> Response:
        check_fields(request.query_params, {"page", "limit"})
        page, meta = paginate(request, queries.notifications(request_context(request._request)))
        return Response(
            {
                **meta,
                "results": [
                    {
                        "id": str(item.id),
                        "ticket_id": str(item.ticket_id),
                        "folio": item.ticket.folio,
                        "kind": item.kind,
                        "occurred_at": item.occurred_at,
                    }
                    for item in page
                ],
            }
        )


class TicketEvidence(TicketAPI):
    def get(self, request: Request, identifier: UUID, attachment_id: UUID) -> HttpResponse:
        check_fields(request.query_params, set())
        return views.download(request._request, identifier, attachment_id)


class TicketExport(TicketAPI):
    def post(self, request: Request) -> HttpResponse:
        # The same confirmed form and domain service apply authorization and audit.
        check_fields(
            request.data,
            set(forms.FilterForm(request_context(request._request)).fields)
            | {"confirm", "include_internal"},
        )
        from . import workbooks

        if request.data.get("confirm") is not True:
            raise ValidationError("Confirme explícitamente la exportación.")
        internal = request.data.get("include_internal", False)
        if type(internal) is not bool:
            raise ValidationError("La opción de notas internas debe ser booleana.")
        context = request_context(request._request)
        filters = forms.FilterForm(context, request.data).filters()
        response = HttpResponse(
            workbooks.export_tickets(context, filters, include_internal=internal),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = 'attachment; filename="AstroNexus-CMC-tickets.xlsx"'
        return response


urlpatterns = [
    path("", Tickets.as_view()),
    path("metrics/", TicketMetrics.as_view()),
    path("alerts/", TicketAlerts.as_view()),
    path("export/", TicketExport.as_view()),
    path("<uuid:identifier>/", TicketDetail.as_view()),
    path("<uuid:identifier>/history/<slug:kind>/", TicketHistory.as_view()),
    path("<uuid:identifier>/commands/<slug:action>/", TicketCommand.as_view()),
    path("<uuid:identifier>/evidence/<uuid:attachment_id>/", TicketEvidence.as_view()),
]
