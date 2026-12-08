"""Closed /api/v1/documents contracts sharing portal authorization and atomic services."""

from collections.abc import Mapping
from datetime import date
from functools import wraps
from typing import Any, cast
from uuid import UUID

from django.core.exceptions import ValidationError as DomainValidationError
from django.db import IntegrityError
from django.http import HttpResponse
from django.urls import path
from django.utils.http import content_disposition_header
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.identity.authorization import identity_transaction, request_context, require_permission
from apps.tickets.api import paginate
from apps.tickets.views import private

from . import audiences, files, queries, reading, search, services, workbooks
from .models import DocumentCategory, DocumentDraft, DocumentVersion
from .validation import instant


def fields(data: Any, allowed: set[str], required: set[str] | None = None) -> None:
    if not isinstance(data, Mapping) or set(data) - allowed or required and required - set(data):
        raise ValidationError("La solicitud contiene campos ausentes o no definidos.")


def boolean(data: Any, name: str, default: bool = False) -> bool:
    value = data.get(name, default)
    if type(value) is not bool:
        raise ValidationError("Las opciones deben ser booleanas.")
    return value


def revision_number(data: Any) -> int:
    value = data.get("expected_revision")
    if type(value) is not int or value < 1:
        raise ValidationError("Indique la revisión esperada como número entero positivo.")
    return value


def identifier(value: Any) -> UUID:
    try:
        return UUID(str(value))
    except (ValueError, TypeError, AttributeError) as exc:
        raise ValidationError("El identificador no es válido.") from exc


def history_flag(request: Request) -> bool:
    value = request.query_params.get("history", "0")
    if value not in {"0", "1"}:
        raise ValidationError("Use 0 o 1 para historial.")
    return value == "1"


def consistent_read(method: Any) -> Any:
    @wraps(method)
    def checked(self: Any, request: Request, *args: Any, **kwargs: Any) -> Response:
        context = request_context(request._request)
        with identity_transaction(
            user_ids=[context.actor_id], institution_ids=[context.institution_id]
        ):
            return cast(Response, method(self, request, *args, **kwargs))

    return checked


def version_data(item: DocumentVersion) -> dict[str, Any]:
    return {
        "id": str(item.id),
        "document_id": str(item.document_id),
        "identifier": item.document.identifier,
        "number": item.number,
        "title": item.title,
        "description": item.description,
        "category": {"id": str(item.document.category_id), "name": item.document.category.name},
        "period": {
            "kind": item.document.period_kind,
            "start": item.document.period_start,
            "end": item.document.period_end,
        },
        "document_date": item.document_date,
        "published_at": item.published_at,
        "valid_from": item.valid_from,
        "valid_until": item.valid_until,
        "state": queries.state(item),
        "tracking": item.reading.track,
        "acknowledgement_required": item.reading.acknowledge,
    }


def draft_data(item: DocumentDraft) -> dict[str, Any]:
    revision = services.current_revision(item)
    return {
        "id": str(item.id),
        "document_id": str(item.document_id),
        "identifier": item.document.identifier,
        "state": item.state,
        "revision": item.revision_number,
        "payload": revision.payload,
        "scheduled_at": item.scheduled_at,
    }


class DocumentPermission(BasePermission):
    def has_permission(self, request: Request, view: Any) -> bool:
        require_permission(
            request_context(request._request), "document.view", collection=True, recent=False
        )
        return request.method in {"GET", "HEAD", "OPTIONS", "POST"}


class DocumentAPI(APIView):
    permission_classes = [DocumentPermission]
    authentication_classes = [SessionAuthentication]

    def handle_exception(self, exc: Exception) -> Response:
        if isinstance(exc, services.DocumentConflict):
            return Response({"code": "document_conflict", "detail": exc.messages}, status=409)
        if isinstance(exc, DomainValidationError):
            return Response(
                {"code": "invalid_document_request", "detail": exc.messages}, status=400
            )
        if isinstance(exc, IntegrityError):
            return Response(
                {
                    "code": "document_conflict",
                    "detail": "El documento cambió o existe un conflicto de integridad.",
                },
                status=409,
            )
        return super().handle_exception(exc)

    def finalize_response(self, request: Request, response: Any, *args: Any, **kwargs: Any) -> Any:
        return private(super().finalize_response(request, response, *args, **kwargs))


class Documents(DocumentAPI):
    @consistent_read
    def get(self, request: Request) -> Response:
        fields(request.query_params, {"q", "history", "category", "page", "limit"})
        if request.query_params.get("history", "0") not in {"0", "1"}:
            raise ValidationError("Use 0 o 1 para historial.")
        try:
            number, size = (
                int(request.query_params.get("page", "1")),
                int(request.query_params.get("limit", "20")),
            )
        except ValueError as exc:
            raise ValidationError("La paginación no es válida.") from exc
        result = search.search(
            request_context(request._request),
            request.query_params.get("q", ""),
            history=history_flag(request),
            category=request.query_params.get("category", ""),
            page=number,
            page_size=size,
        )
        return Response(
            {
                "count": result["count"],
                "page": number,
                "limit": size,
                "results": [
                    {
                        **version_data(row["version"]),
                        "snippet": row["snippet"],
                        "extraction": row["extraction"],
                    }
                    for row in result["rows"]
                ],
            }
        )


class DocumentDetail(DocumentAPI):
    @consistent_read
    def get(self, request: Request, pk: UUID) -> Response:
        fields(request.query_params, {"history"})
        context = request_context(request._request)
        with identity_transaction(
            user_ids=[context.actor_id], institution_ids=[context.institution_id]
        ):
            version = queries.require_version(context, pk, history=history_flag(request))
            result = version_data(version)
            result["files"] = [
                {
                    "id": str(link.file_id),
                    "name": link.file.original_name,
                    "media_type": link.file.media_type,
                    "bytes": link.file.byte_count,
                }
                for link in version.files.select_related("file")
            ]
            result["acknowledged"] = version.acknowledgements.filter(
                actor_id=context.actor_id
            ).exists()
            return Response(result)


class DocumentContent(DocumentAPI):
    def post(self, request: Request, pk: UUID, file_id: UUID) -> HttpResponse:
        fields(request.data, {"download", "history"}, {"download"})
        download, history = boolean(request.data, "download"), boolean(request.data, "history")
        data, media_type, name = reading.deliver(
            request_context(request._request), pk, file_id, download=download, history=history
        )
        response = HttpResponse(data, content_type=media_type)
        response["Content-Disposition"] = (
            content_disposition_header(download or media_type != "application/pdf", name)
            or "attachment"
        )
        response["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'; sandbox"
        return response


class Acknowledge(DocumentAPI):
    def post(self, request: Request, pk: UUID) -> Response:
        fields(request.data, {"confirmed"}, {"confirmed"})
        record = reading.acknowledge(
            request_context(request._request), pk, confirmed=boolean(request.data, "confirmed")
        )
        return Response(
            {
                "id": str(record.id),
                "version_id": str(record.version_id),
                "acknowledged_at": record.created_at,
            }
        )


class Pending(DocumentAPI):
    @consistent_read
    def get(self, request: Request) -> Response:
        fields(request.query_params, {"page", "limit"})
        rows = reading.pending_versions(request_context(request._request))
        selected, meta = paginate(request, rows)
        return Response({**meta, "results": [version_data(item) for item in selected]})


class Drafts(DocumentAPI):
    @consistent_read
    def get(self, request: Request) -> Response:
        from apps.tickets.api import paginate

        fields(request.query_params, {"page", "limit"})
        context = request_context(request._request)
        require_permission(context, "document.manage_drafts", collection=True, recent=False)
        rows = []
        for item in DocumentDraft.objects.filter(institution_id=context.institution_id).order_by(
            "-created_at"
        ):
            from django.core.exceptions import PermissionDenied

            try:
                services.require_draft(context, item.id, "document.manage_drafts")
            except PermissionDenied:
                continue
            rows.append(item)
        page, meta = paginate(request, rows)
        return Response({**meta, "results": [draft_data(item) for item in page]})

    def post(self, request: Request) -> Response:
        fields(
            request.data,
            {
                "category_id",
                "document_id",
                "payload",
                "series",
                "period_kind",
                "period_start",
                "period_end",
            },
            {"category_id", "payload"},
        )
        try:
            start = (
                date.fromisoformat(request.data["period_start"])
                if request.data.get("period_start")
                else None
            )
            end = (
                date.fromisoformat(request.data["period_end"])
                if request.data.get("period_end")
                else None
            )
        except (ValueError, TypeError) as exc:
            raise ValidationError("El periodo no es válido.") from exc
        item = services.create_draft(
            request_context(request._request),
            category_id=identifier(request.data["category_id"]),
            document_id=identifier(request.data["document_id"])
            if request.data.get("document_id")
            else None,
            payload=request.data["payload"],
            series=request.data.get("series", "GENERAL"),
            period_kind=request.data.get("period_kind", ""),
            period_start=start,
            period_end=end,
        )
        return Response(draft_data(item), status=201)


class DraftDetail(DocumentAPI):
    @consistent_read
    def get(self, request: Request, pk: UUID) -> Response:
        fields(request.query_params, set())
        item, _ = services.require_draft(
            request_context(request._request), pk, "document.manage_drafts"
        )
        return Response(draft_data(item))

    def post(self, request: Request, pk: UUID) -> Response:
        fields(request.data, {"expected_revision", "payload"}, {"expected_revision", "payload"})
        item = services.edit_draft(
            request_context(request._request),
            pk,
            expected_revision=revision_number(request.data),
            payload=request.data["payload"],
        )
        return Response(draft_data(item))


class DraftFile(DocumentAPI):
    def post(self, request: Request, pk: UUID) -> Response:
        fields(request.data, {"file", "expected_revision"}, {"file", "expected_revision"})
        if len(request.FILES.getlist("file")) != 1:
            raise ValidationError("Envíe exactamente un archivo por verificación.")
        item = request.FILES["file"]
        try:
            expected = int(request.data["expected_revision"])
            if expected < 1:
                raise ValueError
        except (ValueError, TypeError) as exc:
            raise ValidationError("La revisión esperada no es válida.") from exc
        record = files.stage_file(
            request_context(request._request),
            pk,
            expected_revision=expected,
            name=item.name,
            content=item.read(),
            claimed_type=item.content_type or "",
        )
        return Response(
            {
                "id": str(record.id),
                "validation": record.validation_state,
                "diagnostic": record.diagnostic,
                "scan_result": record.scan.result,
                "synthetic_only": record.scan.synthetic_only,
            },
            status=201,
        )


class DraftAction(DocumentAPI):
    def post(self, request: Request, pk: UUID, action: str) -> Response:
        extras = {
            "publish": set(),
            "schedule": {"at"},
            "cancel-schedule": {"reason"},
            "submit": set(),
            "withdraw": set(),
            "approve": set(),
            "reject": {"reason"},
            "discard": {"reason"},
        }
        if action not in extras:
            raise ValidationError("La acción de revisión no está definida.")
        fields(
            request.data,
            {"expected_revision", "confirmed"} | extras[action],
            {"expected_revision", "confirmed"} | extras[action],
        )
        if not boolean(request.data, "confirmed"):
            raise ValidationError("Confirme expresamente la operación.")
        context, expected = request_context(request._request), revision_number(request.data)
        if action == "publish":
            return Response(
                version_data(services.publish(context, pk, expected_revision=expected)), status=201
            )
        if action == "schedule":
            at = instant(request.data.get("at"))
            if at is None:
                raise ValidationError("Indique la fecha programada con zona horaria.")
            return Response(
                draft_data(services.schedule(context, pk, expected_revision=expected, at=at))
            )
        if action == "cancel-schedule":
            services.cancel_schedule(
                context, pk, expected_revision=expected, reason=request.data.get("reason", "")
            )
            return Response({"cancelled": True})
        return Response(
            draft_data(
                services.review_action(
                    context,
                    pk,
                    action,
                    expected_revision=expected,
                    reason=request.data.get("reason", ""),
                )
            )
        )


class AudiencePreview(DocumentAPI):
    @consistent_read
    def get(self, request: Request, pk: UUID) -> Response:
        fields(request.query_params, set())
        context = request_context(request._request)
        with identity_transaction(
            user_ids=[context.actor_id], institution_ids=[context.institution_id]
        ):
            draft, scope = services.require_draft(context, pk, "document.preview_audience")
            groups = services.current_revision(draft).payload["audience"]
            audiences.validate_references(groups, context.institution_id, scope)
            return Response(
                {
                    "revision": draft.revision_number,
                    "current_users": len(
                        audiences.current_recipients(context.institution_id, groups)
                    ),
                    "people_without_accounts": len(
                        audiences.people_without_accounts(context.institution_id, groups)
                    ),
                }
            )


class Measure(DocumentAPI):
    def post(self, request: Request, pk: UUID, action: str) -> Response:
        fields(request.data, {"confirmed", "reason"}, {"confirmed", "reason"})
        if action not in {"revoke", "restrict"} or not boolean(request.data, "confirmed"):
            raise ValidationError("Seleccione y confirme una medida definida.")
        services.revoke_or_restrict(
            request_context(request._request),
            pk,
            restriction=action == "restrict",
            reason=request.data["reason"],
        )
        return Response({"applied": True})


class Metrics(DocumentAPI):
    @consistent_read
    def get(self, request: Request, pk: UUID) -> Response:
        fields(request.query_params, {"history"})
        return Response(
            reading.metrics(
                request_context(request._request),
                pk,
                history=history_flag(request),
            )
        )


class Export(DocumentAPI):
    def post(self, request: Request) -> HttpResponse:
        fields(
            request.data,
            {"filters", "nominal", "history", "confirmed"},
            {"filters", "nominal", "confirmed"},
        )
        if not boolean(request.data, "confirmed") or not isinstance(request.data["filters"], dict):
            raise ValidationError("Confirme el reporte y sus filtros.")
        content = workbooks.export(
            request_context(request._request),
            request.data["filters"],
            nominal=boolean(request.data, "nominal"),
            history=boolean(request.data, "history"),
        )
        response = HttpResponse(
            content,
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = 'attachment; filename="lectura-documental.xlsx"'
        return response


class Categories(DocumentAPI):
    @consistent_read
    def get(self, request: Request) -> Response:
        fields(request.query_params, {"page", "limit"})
        context = request_context(request._request)
        require_permission(context, "document.manage_categories")
        selected, meta = paginate(
            request,
            list(
                DocumentCategory.objects.filter(institution_id=context.institution_id)
                .select_related("current_policy")
                .order_by("order", "code")
            ),
        )
        return Response(
            {
                **meta,
                "results": [
                    {
                        "id": str(item.id),
                        "code": item.code,
                        "name": item.name,
                        "active": item.is_active,
                        "order": item.order,
                        "policy": item.current_policy.configuration
                        if item.current_policy
                        else None,
                    }
                    for item in selected
                ],
            }
        )

    def post(self, request: Request) -> Response:
        fields(
            request.data,
            {"id", "code", "name", "active", "order", "configuration"},
            {"code", "name", "configuration"},
        )
        item = services.configure_category(
            request_context(request._request),
            identifier=identifier(request.data["id"]) if request.data.get("id") else None,
            code=request.data["code"],
            name=request.data["name"],
            configuration=request.data["configuration"],
            active=boolean(request.data, "active", True),
            order=request.data.get("order", 0),
        )
        return Response({"id": str(item.id), "policy_id": str(item.current_policy_id)}, status=201)


class Rescan(DocumentAPI):
    def post(self, request: Request, pk: UUID, file_id: UUID) -> Response:
        fields(request.data, {"expected_revision", "confirmed"}, {"expected_revision", "confirmed"})
        if not boolean(request.data, "confirmed"):
            raise ValidationError("Confirme la nueva verificación.")
        result = files.rescan_file(
            request_context(request._request),
            pk,
            file_id,
            expected_revision=revision_number(request.data),
        )
        return Response(
            {
                "result": result.result,
                "synthetic_only": result.synthetic_only,
                "scanned_at": result.scanned_at,
            },
            status=201,
        )


class DraftPreview(DocumentAPI):
    def post(self, request: Request, pk: UUID, file_id: UUID) -> HttpResponse:
        fields(request.data, {"expected_revision"}, {"expected_revision"})
        data, media_type, name = files.preview_file(
            request_context(request._request),
            pk,
            file_id,
            expected_revision=revision_number(request.data),
        )
        response = HttpResponse(data, content_type=media_type)
        response["Content-Disposition"] = content_disposition_header(True, name) or "attachment"
        response["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'; sandbox"
        return response


urlpatterns = [
    path("", Documents.as_view(), name="list"),
    path("pending/", Pending.as_view(), name="pending"),
    path("categories/", Categories.as_view(), name="categories"),
    path("drafts/", Drafts.as_view(), name="drafts"),
    path("drafts/<uuid:pk>/", DraftDetail.as_view(), name="draft"),
    path("drafts/<uuid:pk>/files/", DraftFile.as_view(), name="draft-file"),
    path("drafts/<uuid:pk>/files/<uuid:file_id>/rescan/", Rescan.as_view(), name="rescan"),
    path(
        "drafts/<uuid:pk>/files/<uuid:file_id>/preview/",
        DraftPreview.as_view(),
        name="draft-preview",
    ),
    path("drafts/<uuid:pk>/audience/", AudiencePreview.as_view(), name="audience"),
    path("drafts/<uuid:pk>/actions/<slug:action>/", DraftAction.as_view(), name="draft-action"),
    path("export/", Export.as_view(), name="export"),
    path("<uuid:pk>/", DocumentDetail.as_view(), name="detail"),
    path("<uuid:pk>/files/<uuid:file_id>/", DocumentContent.as_view(), name="content"),
    path("<uuid:pk>/acknowledge/", Acknowledge.as_view(), name="acknowledge"),
    path("<uuid:pk>/measures/<slug:action>/", Measure.as_view(), name="measure"),
    path("<uuid:pk>/metrics/", Metrics.as_view(), name="metrics"),
]
