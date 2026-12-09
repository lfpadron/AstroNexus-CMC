"""Shared rendering and safe domain-error presentation."""

from collections.abc import Callable
from datetime import timedelta
from typing import Any

from django import forms
from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render

from .authorization import request_context, require_permission
from .models import PortalSession

NAVIGATION = [
    ("profile.view_self", "portal:home", "Inicio"),
    ("profile.view_self", "portal:profile", "Mi perfil"),
    ("document.view", "documents:list", "Documentos"),
    ("document.acknowledge", "documents:pending", "Lecturas pendientes"),
    ("document.manage_drafts", "documents:drafts", "Gestión documental"),
    ("document.manage_categories", "documents:categories", "Categorías documentales"),
    ("document.export_aggregate", "documents:export-all", "Reportes documentales"),
    ("document.export_nominal", "documents:export-all", "Reportes documentales"),
    ("ticket.view_own", "tickets:list", "Tickets"),
    ("ticket.view_area", "tickets:list", "Tickets"),
    ("ticket.view_all", "tickets:list", "Tickets"),
    ("ticket.supervise", "tickets:dashboard", "Supervisión de tickets"),
    ("ticket.export", "tickets:export", "Exportar tickets"),
    ("ticket.view_own", "tickets:alerts", "Avisos de tickets"),
    ("ticket.manage_service_areas", "tickets:areas", "Configurar áreas de tickets"),
    ("ticket.manage_service_areas", "tickets:policy", "Política de tickets"),
    ("ticket.manage_mandates", "tickets:mandates", "Mandatos de tickets"),
    ("office_relationship.view_self", "registry:my-offices", "Mis consultorios"),
    ("directory.manage_self_preferences", "registry:visibility", "Mi visibilidad"),
    ("profile.view_self", "portal:sessions", "Sesiones"),
    ("identity.view_users", "portal:users", "Personas"),
    ("identity.invite_users", "portal:invitations", "Invitaciones"),
    ("identity.assign_role", "portal:roles", "Roles"),
    ("system_admin.manage_appointments", "portal:administrators", "Administradores"),
    ("company.view", "portal:companies", "Empresas"),
    ("service_area.view", "portal:service-areas", "Áreas"),
    ("specialty.view", "portal:specialties", "Especialidades"),
    ("real_estate.view", "portal:real-estate", "Inmuebles"),
    ("registry.view_person", "registry:home", "Padrón inmobiliario"),
    ("legal_entity.view", "registry:home", "Padrón inmobiliario"),
    ("ownership.view", "registry:home", "Padrón inmobiliario"),
    ("representation.view", "registry:home", "Padrón inmobiliario"),
    ("occupancy.view", "registry:home", "Padrón inmobiliario"),
    ("committee.view_appointments", "registry:home", "Padrón inmobiliario"),
    ("registry.import", "registry:exchange", "Importaciones y exportaciones"),
    ("registry.export", "registry:exchange", "Importaciones y exportaciones"),
    ("real_estate.import", "registry:exchange", "Importaciones y exportaciones"),
    ("real_estate.export", "registry:exchange", "Importaciones y exportaciones"),
    ("audit.view_administrative_events", "portal:audit", "Auditoría"),
]


def page(
    request: HttpRequest, title: str, *, template: str = "identity/page.html", **values: Any
) -> HttpResponse:
    navigation = []
    expires_at = None
    if request.user.is_authenticated:
        try:
            context = request_context(request)
            session = PortalSession.objects.get(id=context.session_id)
            expires_at = min(
                session.absolute_expires_at,
                session.last_activity_at + timedelta(minutes=30 if session.administrative else 120),
            )
            for permission, route, label in NAVIGATION:
                try:
                    require_permission(context, permission, collection=True, recent=False)
                except PermissionDenied:
                    continue
                if (route, label) not in navigation:
                    navigation.append((route, label))
        except PermissionDenied:
            pass
    return render(
        request,
        template,
        {
            "title": title,
            "navigation": navigation,
            "public_url": settings.PORTAL_PUBLIC_URL,
            "expires_at": expires_at,
            "preview_version": getattr(settings, "PREVIEW_VERSION", ""),
            **values,
        },
    )


def operation(form: forms.Form, action: Callable[[], Any]) -> tuple[bool, Any]:
    if not hasattr(form, "cleaned_data"):
        form.cleaned_data = {}
    try:
        return True, action()
    except ValidationError as exc:
        for message in exc.messages:
            form.add_error(None, message)
    except IntegrityError:
        form.add_error(
            None,
            (
                "No se aplicó el cambio: existe un conflicto de vigencia, capacidad, unicidad o"
                " cobertura institucional. Revise los datos y periodos."
            ),
        )
    return False, None
