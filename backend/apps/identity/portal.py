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
    ("profile.view_self", "portal:sessions", "Sesiones"),
    ("identity.view_users", "portal:users", "Personas"),
    ("identity.invite_users", "portal:invitations", "Invitaciones"),
    ("identity.assign_role", "portal:roles", "Roles"),
    ("system_admin.manage_appointments", "portal:administrators", "Administradores"),
    ("company.view", "portal:companies", "Empresas"),
    ("service_area.view", "portal:service-areas", "Áreas"),
    ("specialty.view", "portal:specialties", "Especialidades"),
    ("real_estate.view", "portal:real-estate", "Inmuebles"),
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
