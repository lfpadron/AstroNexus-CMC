"""Private document portal. Metadata GETs never create reading events."""

import hashlib
import json
from functools import wraps
from typing import Any, cast
from uuid import UUID

from django import forms as django_forms
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.http import content_disposition_header
from django.views.decorators.http import require_http_methods

from apps.core.models import User
from apps.identity.authorization import (
    AccessContext,
    identity_transaction,
    request_context,
    require_permission,
)
from apps.identity.forms import ConfirmForm
from apps.identity.policy import ROLE_LABELS
from apps.identity.portal import operation, page
from apps.real_estate.models import Building, Campus, Floor, Office
from apps.tickets.views import private

from . import audiences, files, forms, queries, reading, search, services
from .models import (
    DocumentApproval,
    DocumentCategory,
    DocumentDraft,
    DocumentFile,
    DocumentLifecycleEvent,
    DocumentVersion,
)
from .validation import instant

STATE_LABELS = {
    "DRAFT": "Borrador",
    "IN_REVIEW": "En revisión",
    "APPROVED": "Aprobado",
    "SCHEDULED": "Programado",
    "PUBLISHED": "Vigente",
    "SUPERSEDED": "Sustituido",
    "EXPIRED": "Vencido",
    "REVOKED": "Revocado",
    "RESTRICTED": "Restringido",
    "DISCARDED": "Descartado",
}
ACTIONS = {
    "submit": ("Enviar a revisión", "document.edit", {"DRAFT"}),
    "withdraw": ("Retirar de revisión", "document.edit", {"IN_REVIEW"}),
    "approve": ("Aprobar revisión", "document.approve", {"IN_REVIEW"}),
    "reject": ("Solicitar correcciones", "document.approve", {"IN_REVIEW"}),
    "publish": ("Publicar versión", "document.publish", {"DRAFT", "APPROVED"}),
    "schedule": ("Programar publicación", "document.publish", {"DRAFT", "APPROVED"}),
    "cancel-schedule": ("Cancelar programación", "document.publish", {"SCHEDULED"}),
    "discard": ("Descartar borrador", "document.edit", {"DRAFT", "IN_REVIEW", "APPROVED"}),
}


def permits(context: AccessContext, permission: str) -> bool:
    try:
        require_permission(context, permission, collection=True, recent=False)
        return True
    except PermissionDenied:
        return False


def consistent_page(view: Any) -> Any:
    @wraps(view)
    def checked(request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
        if request.method != "GET":
            return cast(HttpResponse, view(request, *args, **kwargs))
        context = request_context(request)
        with identity_transaction(
            user_ids=[context.actor_id], institution_ids=[context.institution_id]
        ):
            return cast(HttpResponse, view(request, *args, **kwargs))

    return checked


def period_label(version: DocumentVersion) -> str:
    document = version.document
    if not document.period_start or not document.period_end:
        return "Sin periodo documental"
    return f"{document.period_start:%d/%m/%Y} al {document.period_end:%d/%m/%Y}"


def audience_labels(groups: list[dict[str, Any]]) -> list[str]:
    labels = []
    relationships = {
        "OWNER": "propietarios",
        "OCCUPANT": "ocupantes",
        "REPRESENTATIVE": "representantes con facultad documental",
    }
    for group in groups:
        parts = []
        for key, label in (
            ("institution", "Institución"),
            ("committee", "Comité vigente"),
            ("administrative", "Habilitación administrativa vigente"),
        ):
            if group.get(key):
                parts.append(label)
        if group.get("roles"):
            parts.append(
                "Roles: " + ", ".join(ROLE_LABELS.get(role, role) for role in group["roles"])
            )
        if group.get("relationships"):
            parts.append(
                "Relaciones: " + ", ".join(relationships[value] for value in group["relationships"])
            )
        for key, model, label in (
            ("campuses", Campus, "Campus"),
            ("buildings", Building, "Torres"),
            ("floors", Floor, "Pisos"),
            ("offices", Office, "Consultorios"),
        ):
            if group.get(key):
                field = "identifier" if key == "offices" else "name"
                parts.append(
                    label
                    + ": "
                    + ", ".join(
                        str(getattr(item, field))
                        for item in model.objects.filter(id__in=group[key])
                    )
                )
        labels.append("; ".join(parts))
    return labels


def can_review_action(context: AccessContext, draft: DocumentDraft, action: str) -> bool:
    label, permission, states = ACTIONS[action]
    if draft.state not in states or not permits(context, permission):
        return False
    revision = services.current_revision(draft)
    if action in {"publish", "schedule"}:
        try:
            _, scope = services.require_draft(context, draft.id, permission)
            services.publication_ready(context, draft, scope)
        except PermissionDenied, ValidationError:
            return False
    if action in {"submit", "approve"} and (
        not revision.payload["files"]
        or revision.policy_id != draft.document.category.current_policy_id
        or not draft.document.category.is_active
    ):
        return False
    if action == "approve":
        submitted = (
            DocumentLifecycleEvent.objects.filter(
                draft=draft, kind="SUBMITTED", revision_number=revision.number
            )
            .order_by("-created_at")
            .first()
        )
        if revision.policy.configuration["separation_required"] and context.actor_id in {
            draft.preparer_id,
            revision.actor_id,
            submitted.actor_id if submitted else None,
        }:
            return False
        if DocumentApproval.objects.filter(revision=revision).exists():
            return False
    return True


def report_choices(context: AccessContext) -> dict[str, list[tuple[str, str]]]:
    nominal = permits(context, "document.export_nominal")
    permission = "document.export_nominal" if nominal else "document.export_aggregate"
    scope = require_permission(context, permission, collection=True, recent=False)
    versions = list(
        queries.visible_versions(
            context, permission=permission, history=permits(context, "document.history")
        )
    )
    choices: dict[str, list[tuple[str, str]]] = {
        "version": [
            (str(item.id), f"{item.document.identifier}, versión {item.number}: {item.title}")
            for item in versions
        ],
        "document": sorted(
            {str(item.document_id): item.document.identifier for item in versions}.items()
        ),
        "category": sorted(
            {(str(item.document.category_id), item.document.category.name) for item in versions}
        ),
    }
    if nominal:
        groups = {json.dumps(item.audience.groups, sort_keys=True) for item in versions}
        users = {
            user_id
            for group in groups
            for user_id in audiences.current_recipients(context.institution_id, json.loads(group))
        }
        for item in versions:
            users.update(item.acknowledgements.values_list("actor_id", flat=True))
        choices["user"] = [
            (str(user.id), f"{user.profile.first_name} {user.profile.last_name}")
            for user in User.objects.filter(id__in=users)
            .select_related("profile")
            .order_by("profile__last_name", "id")
        ]
    for key, model, institution_field in (
        ("office", Office, "building__campus__institution_id"),
        ("building", Building, "campus__institution_id"),
        ("floor", Floor, "building__campus__institution_id"),
    ):
        query = model.objects.filter(**{institution_field: context.institution_id})
        if not scope.unrestricted:
            query = query.filter(
                **{("id__in" if key == "building" else "building_id__in"): scope.buildings}
            )
        choices[key] = [
            (str(item.id), str(getattr(item, "identifier" if key == "office" else "name")))
            for item in query
        ]
    return choices


@consistent_page
@require_http_methods(["GET"])
def index(request: HttpRequest) -> HttpResponse:
    context = request_context(request)
    filter_form = django_forms.Form(request.GET or None)
    filter_form.fields["q"] = django_forms.CharField(
        label="Buscar documentos autorizados", required=False, max_length=120
    )
    filter_form.fields["history"] = django_forms.BooleanField(
        label="Incluir historial autorizado", required=False
    )
    values: dict[str, Any] = {"q": "", "history": False}
    if request.GET and filter_form.is_valid():
        values = filter_form.cleaned_data
    try:
        number = int(request.GET.get("page", "1"))
        result = search.search(context, values["q"], history=values["history"], page=number)
    except (ValueError, ValidationError) as exc:
        filter_form.add_error(
            None, exc if isinstance(exc, ValidationError) else "La página no es válida."
        )
        result = {"rows": [], "count": 0, "page": 1, "page_size": 20}
    for item in result["rows"]:
        item["period"] = period_label(item["version"])
        item["state"] = STATE_LABELS[queries.state(item["version"])]
    return private(
        page(
            request,
            "Documentos",
            template="documents/list.html",
            result=result,
            filter_form=filter_form,
            history=values["history"],
            can_history=permits(context, "document.history"),
            can_prepare=permits(context, "document.edit"),
            can_manage=permits(context, "document.manage_drafts"),
            next_page=result["page"] + 1
            if result["count"] > result["page"] * result["page_size"]
            else None,
            previous_page=result["page"] - 1 if result["page"] > 1 else None,
            search_term=values["q"],
        )
    )


@consistent_page
@require_http_methods(["GET"])
def detail(request: HttpRequest, identifier: UUID) -> HttpResponse:
    context = request_context(request)
    historical = request.GET.get("history") == "1"
    with identity_transaction(
        user_ids=[context.actor_id], institution_ids=[context.institution_id]
    ):
        version = queries.require_version(context, identifier, history=historical)
        history = (
            list(
                queries.visible_versions(context, history=True)
                .filter(document=version.document)
                .exclude(id=version.id)
            )
            if permits(context, "document.history")
            else []
        )
        acknowledged = version.acknowledgements.filter(actor_id=context.actor_id).first()
        return private(
            page(
                request,
                version.title,
                template="documents/detail.html",
                version=version,
                file_rows=list(version.files.select_related("file__scan")),
                state=STATE_LABELS[queries.state(version)],
                period=period_label(version),
                history_versions=history,
                history_mode=historical,
                acknowledgement=acknowledged,
                can_ack=version.reading.acknowledge
                and queries.state(version) == "PUBLISHED"
                and permits(context, "document.acknowledge"),
                can_metrics=permits(context, "document.metrics"),
                can_revoke=permits(context, "document.revoke"),
                can_restrict=permits(context, "document.restrict"),
                can_correct=queries.state(version) == "PUBLISHED"
                and permits(context, "document.edit"),
            )
        )


@consistent_page
@require_http_methods(["POST"])
def content(request: HttpRequest, identifier: UUID, file_id: UUID, action: str) -> HttpResponse:
    if action not in {"open", "download"}:
        raise PermissionDenied("La entrega solicitada no está definida.")
    context = request_context(request)
    form = django_forms.Form()
    success, result = operation(
        form,
        lambda: reading.deliver(
            context,
            identifier,
            file_id,
            download=action == "download",
            history=request.POST.get("history") == "1",
        ),
    )
    if not success:
        response = private(
            page(request, "Archivo no disponible", form=form, submit="Volver a comprobar")
        )
        response.status_code = 409
        return response
    data, media_type, name = result
    response = HttpResponse(data, content_type=media_type)
    response["Content-Disposition"] = (
        content_disposition_header(action == "download" or media_type != "application/pdf", name)
        or "attachment"
    )
    response["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'; sandbox"
    return private(response)


@consistent_page
@require_http_methods(["GET", "POST"])
def acknowledge(request: HttpRequest, identifier: UUID) -> HttpResponse:
    context = request_context(request)
    version = queries.require_version(context, identifier)
    form = forms.AcknowledgeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        success, _ = operation(
            form,
            lambda: reading.acknowledge(
                context, identifier, confirmed=form.cleaned_data["confirmed"]
            ),
        )
        if success:
            return private(redirect("documents:detail", identifier=identifier))
    return private(
        page(
            request,
            "Confirmar lectura",
            form=form,
            submit="Confirmar lectura de esta versión",
            intro=(
                f"{version.title}. Versión {version.number}. {period_label(version)}. "
                "Primero abra o descargue el archivo."
            ),
        )
    )


@consistent_page
@require_http_methods(["GET"])
def pending(request: HttpRequest) -> HttpResponse:
    versions = reading.pending_versions(request_context(request))
    result = {
        "count": len(versions),
        "rows": [
            {"version": item, "period": period_label(item), "state": "Pendiente de confirmación"}
            for item in versions
        ],
    }
    return private(
        page(
            request,
            "Lecturas pendientes",
            template="documents/list.html",
            result=result,
            pending=True,
        )
    )


@consistent_page
@require_http_methods(["GET"])
def drafts(request: HttpRequest) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "document.manage_drafts", collection=True, recent=False)
    rows = []
    for draft in DocumentDraft.objects.filter(institution_id=context.institution_id).order_by(
        "-created_at"
    ):
        try:
            services.require_draft(context, draft.id, "document.manage_drafts")
        except PermissionDenied:
            continue
        rows.append(
            {
                "cells": [
                    draft.document.identifier,
                    services.current_revision(draft).payload["title"],
                    STATE_LABELS[draft.state],
                    draft.revision_number,
                ],
                "actions": [
                    (reverse("documents:draft-detail", args=[draft.id]), "Revisar borrador")
                ],
            }
        )
    pagination = Paginator(rows, 25).get_page(request.GET.get("page", "1"))
    return private(
        page(
            request,
            "Gestión documental",
            columns=["Documento", "Título", "Estado", "Revisión"],
            rows=pagination,
            pagination=pagination,
            links=[("documents:create", "Preparar documento")]
            if permits(context, "document.edit")
            else [],
        )
    )


@consistent_page
@require_http_methods(["GET", "POST"])
def edit(request: HttpRequest, identifier: UUID | None = None) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "document.edit", collection=True)
    draft = services.require_draft(context, identifier, "document.edit")[0] if identifier else None
    initial_groups = services.current_revision(draft).payload["audience"] if draft else []
    formset_class = django_forms.formset_factory(
        forms.AudienceForm, extra=1, can_delete=True, max_num=20, validate_max=True, absolute_max=21
    )
    groups = formset_class(
        request.POST or None,
        initial=initial_groups,
        prefix="audience",
        form_kwargs={"context": context},
    )
    form = forms.DraftForm(context, request.POST or None, draft=draft)
    if request.method == "POST":
        valid_form, valid_groups = form.is_valid(), groups.is_valid()
        if valid_form and valid_groups:
            audience = [
                item.group()
                for item in groups
                if item.cleaned_data and not item.cleaned_data.get("DELETE") and item.group()
            ]
            # Formset management flags never belong in an audience definition.
            audience = [
                {key: value for key, value in group.items() if key != "DELETE"}
                for group in audience
            ]
            if draft:
                success, result = operation(
                    form,
                    lambda: services.edit_draft(
                        context,
                        draft.id,
                        expected_revision=form.cleaned_data["expected_revision"],
                        payload=form.payload(audience),
                    ),
                )
            else:
                success, result = operation(
                    form,
                    lambda: services.create_draft(
                        context,
                        category_id=form.cleaned_data["category"].id,
                        payload=form.payload(audience),
                        series=form.cleaned_data["series"],
                        period_kind=form.cleaned_data["period_kind"],
                        period_start=form.cleaned_data["period_start"],
                        period_end=form.cleaned_data["period_end"],
                    ),
                )
            if success:
                return private(redirect("documents:draft-detail", identifier=result.id))
    return private(
        page(
            request,
            "Editar borrador" if draft else "Preparar documento",
            template="documents/draft-form.html",
            form=form,
            audience_forms=groups,
            draft=draft,
        )
    )


@consistent_page
@require_http_methods(["GET", "POST"])
def new_version(request: HttpRequest, identifier: UUID) -> HttpResponse:
    context = request_context(request)
    version = queries.require_version(context, identifier)
    require_permission(context, "document.edit", collection=True)
    form = ConfirmForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        payload = {
            key: value
            for key, value in version.revision.payload.items()
            if key not in {"files", "base_version_id"}
        }
        payload.update(file_ids=[], valid_from=None, valid_until=None)
        success, draft = operation(
            form,
            lambda: services.create_draft(
                context,
                category_id=version.document.category_id,
                document_id=version.document_id,
                payload=payload,
            ),
        )
        if success:
            return private(redirect("documents:draft-detail", identifier=draft.id))
    return private(
        page(
            request,
            "Preparar versión correctiva",
            form=form,
            submit="Crear borrador de corrección",
            intro=(
                f"Se conserva {version.document.identifier} y su periodo: "
                f"{period_label(version)}. Agregue los archivos de la nueva versión."
            ),
        )
    )


@consistent_page
@require_http_methods(["GET"])
def draft_detail(request: HttpRequest, identifier: UUID) -> HttpResponse:
    context = request_context(request)
    draft, _ = services.require_draft(context, identifier, "document.manage_drafts")
    revision = services.current_revision(draft)
    actions = [
        (reverse("documents:draft-action", args=[identifier, key]), label)
        for key, (label, permission, states) in ACTIONS.items()
        if can_review_action(context, draft, key)
    ]
    if draft.state not in {"PUBLISHED", "DISCARDED"} and permits(context, "document.edit"):
        actions.insert(
            0, (reverse("documents:edit", args=[identifier]), "Editar borrador y audiencia")
        )
        if draft.state != "SCHEDULED":
            actions.insert(1, (reverse("documents:upload", args=[identifier]), "Agregar archivo"))
    return private(
        page(
            request,
            revision.payload["title"],
            template="documents/draft-detail.html",
            draft=draft,
            revision=revision,
            state="Publicado" if draft.state == "PUBLISHED" else STATE_LABELS[draft.state],
            audience_labels=audience_labels(revision.payload["audience"]),
            proposed_from=instant(revision.payload["valid_from"]),
            proposed_until=instant(revision.payload["valid_until"]),
            file_rows=list(DocumentFile.objects.filter(draft=draft).select_related("scan")),
            action_links=actions,
            can_preview=permits(context, "document.preview_audience"),
            can_rescan=permits(context, "document.edit"),
        )
    )


@consistent_page
@require_http_methods(["GET", "POST"])
def rescan(request: HttpRequest, identifier: UUID, file_id: UUID) -> HttpResponse:
    context = request_context(request)
    draft, _ = services.require_draft(context, identifier, "document.edit")
    form = forms.RevisionActionForm(
        request.POST or None, initial={"expected_revision": draft.revision_number}
    )
    form.fields.pop("at")
    form.fields.pop("reason")
    if request.method == "POST" and form.is_valid():
        success, result = operation(
            form,
            lambda: files.rescan_file(
                context,
                identifier,
                file_id,
                expected_revision=form.cleaned_data["expected_revision"],
            ),
        )
        if success:
            if result.result == "CLEAN":
                return private(redirect("documents:draft-detail", identifier=identifier))
            form.add_error(
                None,
                "La verificación no autorizó la entrega. "
                "Revise la disponibilidad del motor y sus firmas.",
            )
    return private(
        page(
            request,
            "Volver a verificar archivo",
            form=form,
            submit="Verificar archivo",
            intro="Se conservan los mismos bytes y la revisión. "
            "Se agrega un nuevo resultado de análisis.",
        )
    )


@consistent_page
@require_http_methods(["POST"])
def draft_preview(request: HttpRequest, identifier: UUID, file_id: UUID) -> HttpResponse:
    form = forms.RevisionActionForm(request.POST)
    for field in ("at", "reason", "confirm"):
        form.fields.pop(field, None)
    if not form.is_valid():
        return private(page(request, "Revise la revisión solicitada", form=form))
    success, result = operation(
        form,
        lambda: files.preview_file(
            request_context(request),
            identifier,
            file_id,
            expected_revision=form.cleaned_data["expected_revision"],
        ),
    )
    if not success:
        response = private(page(request, "Archivo no disponible para revisión", form=form))
        response.status_code = 409
        return response
    data, media_type, name = result
    response = HttpResponse(data, content_type=media_type)
    response["Content-Disposition"] = (
        content_disposition_header(media_type != "application/pdf", name) or "attachment"
    )
    response["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'; sandbox"
    return private(response)


@consistent_page
@require_http_methods(["GET", "POST"])
def upload(request: HttpRequest, identifier: UUID) -> HttpResponse:
    context = request_context(request)
    draft, _ = services.require_draft(context, identifier, "document.edit")
    form = forms.UploadForm(
        request.POST or None,
        request.FILES or None,
        initial={"expected_revision": draft.revision_number},
    )
    if request.method == "POST" and form.is_valid():
        item = form.cleaned_data["file"]
        success, result = operation(
            form,
            lambda: files.stage_file(
                context,
                identifier,
                expected_revision=form.cleaned_data["expected_revision"],
                name=item.name,
                content=item.read(),
                claimed_type=item.content_type or "",
            ),
        )
        if success:
            return private(redirect("documents:draft-detail", identifier=identifier))
    return private(
        page(
            request,
            "Agregar archivo al borrador",
            form=form,
            multipart=True,
            submit="Verificar y conservar archivo",
            intro=(
                "Después de la verificación, seleccione el archivo al editar el borrador. "
                "Los archivos rechazados quedan fuera de la publicación. "
                "No cargue expedientes, datos de pacientes ni información clínica."
            ),
        )
    )


@consistent_page
@require_http_methods(["GET", "POST"])
def draft_action(request: HttpRequest, identifier: UUID, action: str) -> HttpResponse:
    context = request_context(request)
    if action not in ACTIONS:
        raise PermissionDenied("La acción no está definida.")
    label, permission, states = ACTIONS[action]
    draft, _ = services.require_draft(context, identifier, permission)
    if draft.state not in states:
        raise PermissionDenied("La acción no corresponde al estado actual.")
    form = forms.RevisionActionForm(
        request.POST or None, initial={"expected_revision": draft.revision_number}
    )
    if action != "schedule":
        form.fields.pop("at")
    else:
        form.fields["at"].required = True
    if action in {"reject", "discard", "cancel-schedule"}:
        form.fields["reason"].required = True
    if request.method == "POST" and form.is_valid():
        values = form.cleaned_data

        def apply() -> Any:
            if action == "publish":
                return services.publish(
                    context, identifier, expected_revision=values["expected_revision"]
                )
            if action == "schedule":
                return services.schedule(
                    context,
                    identifier,
                    expected_revision=values["expected_revision"],
                    at=values["at"],
                )
            if action == "cancel-schedule":
                return services.cancel_schedule(
                    context,
                    identifier,
                    expected_revision=values["expected_revision"],
                    reason=values["reason"],
                )
            return services.review_action(
                context,
                identifier,
                action,
                expected_revision=values["expected_revision"],
                reason=values["reason"],
            )

        success, _ = operation(form, apply)
        if success:
            return private(redirect("documents:draft-detail", identifier=identifier))
    return private(
        page(
            request,
            label,
            form=form,
            submit=label,
            intro=f"{draft.document.identifier}. Revisión {draft.revision_number}.",
        )
    )


@consistent_page
@require_http_methods(["GET", "POST"])
def preview(request: HttpRequest, identifier: UUID) -> HttpResponse:
    context = request_context(request)
    with identity_transaction(
        user_ids=[context.actor_id], institution_ids=[context.institution_id]
    ):
        draft, scope = services.require_draft(context, identifier, "document.preview_audience")
        revision = services.current_revision(draft)
        audiences.validate_references(revision.payload["audience"], context.institution_id, scope)
        count = len(
            audiences.current_recipients(context.institution_id, revision.payload["audience"])
        )
        no_account = len(
            audiences.people_without_accounts(context.institution_id, revision.payload["audience"])
        )
    return private(
        page(
            request,
            "Vista previa de audiencia",
            cards=[
                {"title": "Usuarios actualmente autorizados", "value": count},
                {"title": "Personas sin cuenta", "value": no_account},
            ],
            direct_links=[
                (reverse("documents:draft-detail", args=[identifier]), "Volver al borrador")
            ],
            intro=(
                "Corresponde a la revisión guardada. Las relaciones y facultades "
                "se vuelven a comprobar al publicar y en cada acceso."
            ),
        )
    )


@consistent_page
@require_http_methods(["GET", "POST"])
def restriction(request: HttpRequest, identifier: UUID, action: str) -> HttpResponse:
    context = request_context(request)
    if action not in {"revoke", "restrict"}:
        raise PermissionDenied("La medida no está definida.")
    require_permission(
        context, "document.restrict" if action == "restrict" else "document.revoke", collection=True
    )
    form = forms.RestrictionForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        success, _ = operation(
            form,
            lambda: services.revoke_or_restrict(
                context,
                identifier,
                restriction=action == "restrict",
                reason=form.cleaned_data["reason"],
            ),
        )
        if success:
            return private(redirect("documents:list"))
    return private(
        page(
            request,
            "Restringir versión" if action == "restrict" else "Revocar versión",
            form=form,
            submit="Aplicar medida",
            intro=(
                "Se conserva la historia. La restricción también impide el acceso "
                "ordinario al historial y a los archivos."
            ),
        )
    )


@consistent_page
@require_http_methods(["GET"])
def metrics(request: HttpRequest, identifier: UUID) -> HttpResponse:
    context = request_context(request)
    result = reading.metrics(context, identifier, history=request.GET.get("history") == "1")
    labels = {
        "original_recipients": "Destinatarios originales",
        "current_recipients": "Destinatarios actuales",
        "later_recipients": "Incorporaciones posteriores actuales",
        "people_without_accounts": "Personas sin cuenta",
        "accessed_users": "Usuarios con consulta",
        "downloaded_users": "Usuarios con descarga iniciada",
        "acknowledged_current_users": "Usuarios actuales con confirmación",
        "pending_current_users": "Usuarios actuales pendientes",
        "acknowledged_historical_users": "Confirmaciones históricas fuera de la audiencia actual",
    }
    return private(
        page(
            request,
            "Lectura de la versión",
            cards=[{"title": label, "value": result[key]} for key, label in labels.items()],
            intro=result["denominator_definition"],
            direct_links=[
                (reverse("documents:export", args=[identifier]), "Exportar reporte autorizado")
            ]
            if permits(context, "document.export_aggregate")
            or permits(context, "document.export_nominal")
            else [],
        )
    )


@consistent_page
@require_http_methods(["GET", "POST"])
def categories(request: HttpRequest, identifier: UUID | None = None) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "document.manage_categories")
    category = (
        DocumentCategory.objects.filter(
            id=identifier, institution_id=context.institution_id
        ).first()
        if identifier
        else None
    )
    if identifier and not category:
        raise PermissionDenied("La categoría no está disponible.")
    initial = (
        {
            **category.current_policy.configuration,
            "code": category.code,
            "name": category.name,
            "active": category.is_active,
            "order": category.order,
        }
        if category and category.current_policy
        else {}
    )
    form = forms.CategoryForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        values = form.cleaned_data
        success, _ = operation(
            form,
            lambda: services.configure_category(
                context,
                code=values["code"],
                name=values["name"],
                configuration=form.configuration(),
                identifier=identifier,
                active=values["active"],
                order=values["order"],
            ),
        )
        if success:
            return private(redirect("documents:categories"))
    rows = [
        {
            "cells": [item.code, item.name, "Activa" if item.is_active else "Inactiva"],
            "actions": [(reverse("documents:category-edit", args=[item.id]), "Editar política")],
        }
        for item in DocumentCategory.objects.filter(institution_id=context.institution_id)
    ]
    return private(
        page(
            request,
            "Categorías y políticas documentales",
            form=form,
            columns=["Código", "Categoría", "Estado"],
            rows=rows,
            submit="Guardar categoría y política",
            intro=(
                "Una política nueva se aplica a publicaciones futuras. "
                "Las versiones publicadas conservan su política histórica."
            ),
        )
    )


@consistent_page
@require_http_methods(["GET", "POST"])
def export(request: HttpRequest, identifier: UUID | None = None) -> HttpResponse:
    from .workbooks import export as export_workbook

    context = request_context(request)
    if not permits(context, "document.export_aggregate") and not permits(
        context, "document.export_nominal"
    ):
        raise PermissionDenied("No cuenta con permiso para exportar reportes documentales.")
    form = django_forms.Form(request.POST or None)
    form.fields["nominal"] = django_forms.BooleanField(
        label="Incluir detalle nominal autorizado", required=False
    )
    form.fields["history"] = django_forms.BooleanField(
        label="Incluir historial autorizado", required=False
    )
    labels = {
        "category": "Categoría",
        "document": "Documento",
        "version": "Versión",
        "user": "Persona",
        "office": "Consultorio",
        "building": "Torre",
        "floor": "Piso",
    }
    with identity_transaction(
        user_ids=[context.actor_id], institution_ids=[context.institution_id]
    ):
        for key, choices in report_choices(context).items():
            form.fields[key] = django_forms.ChoiceField(
                label=labels[key],
                required=False,
                choices=[("", "Todos")] + choices,
                initial=str(identifier) if key == "version" and identifier else "",
            )
    for key, label in {
        "period_start": "Inicio del periodo documental",
        "period_end": "Fin del periodo documental",
        "date_from": "Eventos desde",
        "date_to": "Eventos hasta",
    }.items():
        form.fields[key] = django_forms.DateField(
            label=label, required=False, widget=django_forms.DateInput(attrs={"type": "date"})
        )
    form.fields["status"] = django_forms.ChoiceField(
        label="Confirmación",
        required=False,
        choices=[
            ("", "Todas"),
            ("ACKNOWLEDGED", "Confirmada actual"),
            ("PENDING", "Pendiente actual"),
            ("HISTORICAL", "Histórica"),
        ],
    )
    form.fields["event"] = django_forms.ChoiceField(
        label="Tipo de evento",
        required=False,
        choices=[
            ("", "Todos"),
            ("DOCUMENT_ACCESSED", "Consulta"),
            ("DOCUMENT_DOWNLOADED", "Descarga iniciada"),
            ("ACKNOWLEDGED", "Confirmación"),
        ],
    )
    form.fields["confirm"] = django_forms.BooleanField(
        label="Confirmo la generación del reporte privado."
    )
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        filters = {
            key: str(value)
            for key, value in data.items()
            if key not in {"nominal", "history", "confirm"} and value is not None and value != ""
        }
        success, content = operation(
            form,
            lambda: export_workbook(
                context, filters, nominal=data["nominal"], history=data["history"]
            ),
        )
        if success:
            response = HttpResponse(
                content,
                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
            response["Content-Disposition"] = 'attachment; filename="lectura-documental.xlsx"'
            response["X-Export-SHA256"] = hashlib.sha256(content).hexdigest()
            return private(response)
    return private(
        page(
            request,
            "Exportar lectura documental",
            form=form,
            submit="Generar reporte Excel",
            document_export=True,
            native_export=request.GET.get("native") == "1",
            intro=(
                "Los filtros de fecha seleccionan eventos. Los pendientes y la audiencia "
                "actual se calculan al corte. La exportación nominal requiere "
                "una facultad separada."
            ),
        )
    )
