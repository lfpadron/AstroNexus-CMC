from datetime import timedelta
from typing import Any, cast
from uuid import UUID

from django import forms as django_forms
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from apps.core.models import User
from apps.real_estate.models import Building

from . import accounts, administrators, directory, forms
from .authorization import AccessContext, request_context, require_permission
from .models import (
    ContactMethod,
    InstitutionMembership,
    Invitation,
    MfaCredential,
    PersonProfile,
    PortalSession,
    ProfessionalProfile,
    ProfessionalSpecialty,
    RoleAssignment,
    ServiceArea,
    Specialty,
)
from .policy import ROLE_GRANTS, ROLE_LABELS
from .portal import operation, page


def choices(form: django_forms.Form, field: str, values: list[tuple[str, str]]) -> None:
    cast(django_forms.ChoiceField, form.fields[field]).choices = values


def moment(value: Any) -> str:
    return timezone.localtime(value).strftime("%d/%m/%Y %H:%M") if value else "Abierto"


def person(user: User) -> str:
    profile = getattr(user, "profile", None)
    return f"{profile.first_name} {profile.last_name}" if profile else "Pendiente de activación"


def memberships(context: AccessContext) -> QuerySet[InstitutionMembership]:
    return (
        InstitutionMembership.objects.filter(institution_id=context.institution_id)
        .select_related("user__profile")
        .order_by("created_at", "id")
    )


def member_choices(context: AccessContext) -> list[tuple[str, str]]:
    include_email = can(context, "identity.view_users")
    return [
        (str(item.id), person(item.user) + (" · " + item.user.email if include_email else ""))
        for item in memberships(context)
    ]


def can(context: AccessContext, permission: str, *, area_id: UUID | None = None) -> bool:
    try:
        require_permission(context, permission, recent=False, area_id=area_id)
    except PermissionDenied:
        return False
    return True


def clean(form: django_forms.Form) -> dict[str, Any]:
    return {key: value for key, value in form.cleaned_data.items() if key != "confirm"}


@require_http_methods(["GET"])
def home(request: HttpRequest) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "profile.view_self")
    user = User.objects.select_related("profile").get(id=context.actor_id)
    missing = directory.profile_readiness(user, context.institution_id)
    status = (
        administrators.administrative_status(context)
        if can(context, "system_admin.manage_appointments")
        else {"cards": [], "alerts": []}
    )
    preview_cards: list[dict[str, Any]] = []
    if getattr(settings, "PREVIEW_VERSION", ""):
        from apps.documents.reading import pending_versions
        from apps.real_estate_relationships.authorization import resolve_offices
        from apps.tickets.queries import select_tickets

        if any(
            can(context, grant)
            for grant in ("ticket.view_own", "ticket.view_area", "ticket.view_all")
        ):
            preview_cards.append(
                {
                    "title": "Incidencias abiertas en mi ámbito",
                    "value": select_tickets(context)
                    .exclude(state__in=["CLOSED", "CANCELLED"])
                    .count(),
                }
            )
        if can(context, "document.acknowledge"):
            preview_cards.append(
                {"title": "Lecturas pendientes", "value": len(pending_versions(context))}
            )
        if can(context, "office_relationship.view_self"):
            preview_cards.append(
                {"title": "Consultorios vinculados", "value": len(resolve_offices(context))}
            )
    return page(
        request,
        f"Bienvenido, {user.profile.first_name}",
        intro=(
            "Su identidad es permanente. Las funciones disponibles dependen de sus permisos y "
            "vigencias en esta institución."
        ),
        cards=[
            {
                "title": "Perfil operativo",
                "value": ", ".join(missing) if missing else "Datos requeridos completos",
            },
            {
                "title": "Autenticación",
                "value": "MFA configurado"
                if MfaCredential.objects.filter(user=user, enabled_at__isnull=False).exists()
                else "MFA opcional disponible",
            },
            {
                "title": "Institución",
                "value": accounts.active_membership(user, context.institution_id).institution.name,
            },
        ]
        + status["cards"]
        + preview_cards,
        home_overview=bool(getattr(settings, "PREVIEW_VERSION", "")),
        alerts=status["alerts"],
    )


@require_http_methods(["GET", "POST"])
def profile(request: HttpRequest) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "profile.view_self")
    record = PersonProfile.objects.get(user_id=context.actor_id)
    form = forms.ProfileForm(
        request.POST or None,
        initial={key: getattr(record, key) for key in ["first_name", "last_name", "primary_phone"]},
    )
    notice = ""
    if request.method == "POST" and form.is_valid():
        success, _ = operation(form, lambda: directory.update_profile(context, **clean(form)))
        if success:
            notice = "Perfil actualizado. Sus roles y correo principal se conservan."
    return page(
        request,
        "Mi perfil",
        form=form,
        notice=notice,
        links=[
            ("portal:contacts", "Contactos adicionales"),
            ("portal:professional", "Perfil profesional"),
            ("portal:email-change", "Cambiar correo principal"),
            ("portal:password-change", "Cambiar contraseña"),
            ("portal:mfa-setup", "Configurar o reemplazar MFA"),
            ("portal:recovery-codes", "Reemplazar códigos de recuperación"),
            ("portal:disable-mfa", "Desactivar MFA opcional"),
        ],
    )


@require_http_methods(["GET", "POST"])
def contacts(request: HttpRequest, identifier: UUID | None = None) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "contact.manage_self")
    contact = (
        get_object_or_404(ContactMethod, id=identifier, user_id=context.actor_id)
        if identifier
        else None
    )
    initial = (
        {
            key: getattr(contact, key)
            for key in ["kind", "value", "label", "notification_authorized"]
        }
        if contact
        else {}
    )
    if contact:
        initial["active"] = contact.is_active
    form = forms.ContactForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        success, _ = operation(
            form, lambda: directory.save_contact(context, identifier=identifier, **clean(form))
        )
        if success:
            return redirect("portal:contacts")
    rows = [
        {
            "cells": [
                item.kind,
                item.label,
                item.value,
                "Activo" if item.is_active else "Inactivo",
                "Verificado" if item.verified_at else "Informativo",
            ],
            "actions": [(reverse("portal:contact-edit", args=[item.id]), "Editar contacto")],
        }
        for item in ContactMethod.objects.filter(user_id=context.actor_id).order_by("created_at")
    ]
    return page(
        request,
        "Contactos adicionales",
        form=form,
        intro=(
            "Hasta cuatro contactos activos. Son informativos; no sirven para iniciar sesión, "
            "recuperar contraseñas ni autenticar MFA."
        ),
        columns=["Tipo", "Etiqueta", "Valor", "Estado", "Verificación"],
        rows=rows,
    )


@require_http_methods(["GET", "POST"])
def professional(request: HttpRequest) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "profile.update_self")
    current = ProfessionalProfile.objects.filter(
        membership__user_id=context.actor_id, membership__institution_id=context.institution_id
    ).first()
    initial = (
        {
            "primary_specialty_id": str(current.primary_specialty_id or ""),
            "additional_ids": [
                str(item)
                for item in ProfessionalSpecialty.objects.filter(
                    profile=current, is_active=True
                ).values_list("specialty_id", flat=True)
            ],
        }
        if current
        else {}
    )
    form = forms.ProfessionalForm(request.POST or None, initial=initial)
    options = [
        (str(item.id), item.name)
        for item in Specialty.objects.filter(institution_id=context.institution_id, is_active=True)
    ]
    choices(form, "primary_specialty_id", [("", "Sin especialidad principal"), *options])
    choices(form, "additional_ids", options)
    if request.method == "POST" and form.is_valid():
        success, _ = operation(
            form,
            lambda: directory.save_professional_profile(
                context,
                UUID(form.cleaned_data["primary_specialty_id"])
                if form.cleaned_data["primary_specialty_id"]
                else None,
                [UUID(value) for value in form.cleaned_data["additional_ids"]],
            ),
        )
        if success:
            return redirect("portal:profile")
    return page(
        request,
        "Perfil profesional",
        form=form,
        intro=(
            "La especialidad principal completa el perfil médico. Un propietario no médico no "
            "requiere especialidad. Esta información no acredita titularidad ni ocupación de "
            "consultorios."
        ),
    )


@require_http_methods(["GET", "POST"])
def email_change(request: HttpRequest) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "profile.update_self", recent=True)
    form = forms.EmailChangeForm(request.POST or None)
    notice = ""
    if request.method == "POST" and form.is_valid():
        success, _ = operation(
            form, lambda: accounts.request_email_change(context, form.cleaned_data["email"])
        )
        if success:
            notice = (
                "Verifique el nuevo correo. El actual seguirá funcionando hasta confirmar el "
                "cambio."
            )
    return page(
        request,
        "Cambiar correo principal",
        form=form,
        notice=notice,
        submit="Solicitar verificación",
    )


@require_http_methods(["GET", "POST"])
def session_list(request: HttpRequest) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "profile.view_self")
    form = forms.ConfirmForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        success, _ = operation(form, lambda: accounts.revoke_sessions(context, context.actor_id))
        if success:
            return redirect("portal:login")
    rows = [
        {
            "cells": [
                str(item.id),
                moment(item.authenticated_at),
                moment(item.last_activity_at),
                moment(item.absolute_expires_at),
                "Revocada"
                if item.revoked_at
                else "Actual"
                if item.id == context.session_id
                else "Registrada",
            ],
            "actions": [],
        }
        for item in PortalSession.objects.filter(user_id=context.actor_id).order_by(
            "-authenticated_at"
        )[:50]
    ]
    return page(
        request,
        "Mis sesiones",
        form=form,
        submit="Revocar todas mis sesiones",
        columns=["Referencia", "Autenticación", "Actividad", "Vencimiento absoluto", "Estado"],
        rows=rows,
        intro=(
            "Se muestran referencias administrativas; nunca se expone la cookie de sesión. "
            "Confirme su identidad antes de revocar."
        ),
    )


@require_http_methods(["GET"])
def session_status(request: HttpRequest) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "profile.view_self")
    session = PortalSession.objects.get(id=context.session_id)
    expiry = min(
        session.absolute_expires_at,
        session.last_activity_at + timedelta(minutes=30 if session.administrative else 120),
    )
    return JsonResponse({"expires_at": expiry.isoformat()})


@require_http_methods(["GET"])
def users(request: HttpRequest) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "identity.view_users")
    pagination = Paginator(memberships(context), 25).get_page(request.GET.get("page"))
    rows = [
        {
            "cells": [
                person(item.user),
                item.user.email,
                item.user.account_state,
                str(item.user_id),
                "Vigente" if item.is_active else "Inactiva",
            ],
            "actions": [(reverse("portal:user-detail", args=[item.user_id]), "Ver persona")],
        }
        for item in pagination
    ]
    return page(
        request,
        "Personas de la institución",
        columns=["Nombre", "Correo principal", "Cuenta", "UUID permanente", "Relación"],
        rows=rows,
        pagination=pagination,
        links=[("portal:invitations", "Invitar persona")],
    )


@require_http_methods(["GET", "POST"])
def user_detail(request: HttpRequest, user_id: UUID) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "identity.view_users")
    membership = get_object_or_404(memberships(context), user_id=user_id)
    form = forms.ConfirmForm(request.POST or None)
    form.fields["action"] = django_forms.ChoiceField(
        label="Operación",
        choices=[
            ("SUSPENDED", "Suspender cuenta"),
            ("ACTIVE", "Reactivar cuenta"),
            ("DEACTIVATED", "Dar de baja"),
            ("sessions", "Revocar todas las sesiones"),
        ],
    )
    if request.method == "POST" and form.is_valid():
        action = form.cleaned_data["action"]
        success, _ = operation(
            form,
            lambda: (
                accounts.revoke_sessions(context, user_id)
                if action == "sessions"
                else accounts.change_account_state(context, user_id, action)
            ),
        )
        if success:
            return redirect("portal:user-detail", user_id=user_id)
    return page(
        request,
        person(membership.user),
        form=form,
        cards=[
            {"title": "UUID permanente", "value": str(user_id)},
            {"title": "Cuenta", "value": membership.user.account_state},
            {"title": "Correo principal", "value": membership.user.email},
        ],
        direct_links=[(reverse("portal:user-edit", args=[user_id]), "Editar datos personales")],
        intro=(
            "Suspensión y baja conservan el historial. La reactivación no restablece roles "
            "vencidos."
        ),
    )


@require_http_methods(["GET", "POST"])
def user_edit(request: HttpRequest, user_id: UUID) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "identity.update_user", recent=False)
    membership = get_object_or_404(memberships(context), user_id=user_id)
    record = get_object_or_404(PersonProfile, user_id=membership.user_id)
    form = forms.ProfileForm(
        request.POST or None,
        initial={key: getattr(record, key) for key in ["first_name", "last_name", "primary_phone"]},
    )
    if request.method == "POST" and form.is_valid():
        success, _ = operation(
            form, lambda: directory.update_profile(context, user_id=user_id, **clean(form))
        )
        if success:
            return redirect("portal:user-detail", user_id=user_id)
    return page(request, "Editar datos personales autorizados", form=form)


@require_http_methods(["GET", "POST"])
def invitations(request: HttpRequest) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "identity.invite_users", recent=False)
    form = forms.InvitationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        success, _ = operation(
            form,
            lambda: accounts.invite_user(
                context, form.cleaned_data["email"], form.cleaned_data["roles"]
            ),
        )
        if success:
            return redirect("portal:invitations")
    query = Invitation.objects.filter(membership__institution_id=context.institution_id).order_by(
        "-created_at"
    )
    pagination = Paginator(query, 25).get_page(request.GET.get("page"))
    rows = [
        {
            "cells": [
                item.recipient_email,
                ", ".join(ROLE_LABELS.get(code, code) for code in item.role_codes),
                "EXPIRED"
                if item.state == "ISSUED" and item.expires_at <= timezone.now()
                else item.state,
                moment(item.expires_at),
            ],
            "actions": [(reverse("portal:invitation-manage", args=[item.id]), "Reenviar o revocar")]
            if item.state == "ISSUED"
            else [],
        }
        for item in pagination
    ]
    return page(
        request,
        "Invitaciones",
        form=form,
        submit="Emitir invitación",
        columns=["Correo sintético", "Roles", "Estado", "Vence"],
        rows=rows,
        pagination=pagination,
        intro=(
            "Vigencia de 72 horas. El reenvío revoca el enlace anterior. En esta fase solo se "
            "capturan correos sintéticos de desarrollo."
        ),
    )


@require_http_methods(["GET", "POST"])
def invitation_manage(request: HttpRequest, identifier: UUID) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "identity.invite_users", recent=False)
    invitation = get_object_or_404(
        Invitation, id=identifier, membership__institution_id=context.institution_id
    )
    form = forms.ConfirmForm(request.POST or None)
    form.fields["action"] = django_forms.ChoiceField(
        label="Operación",
        choices=[("resend", "Reenviar con un enlace nuevo"), ("revoke", "Revocar invitación")],
    )
    if request.method == "POST" and form.is_valid():
        success, _ = operation(
            form,
            lambda: accounts.manage_invitation(
                context, invitation.id, resend=form.cleaned_data["action"] == "resend"
            ),
        )
        if success:
            return redirect("portal:invitations")
    return page(request, "Administrar invitación", form=form, intro=invitation.recipient_email)


@require_http_methods(["GET", "POST"])
def roles(request: HttpRequest) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "identity.assign_role", recent=False)
    form = forms.RoleForm(request.POST or None)
    choices(form, "membership_id", member_choices(context))
    choices(
        form,
        "scope_id",
        [
            ("", "Toda la institución"),
            *[
                (str(item.id), "Edificio · " + item.name)
                for item in Building.objects.filter(
                    campus__institution_id=context.institution_id, is_active=True
                )
            ],
            *[
                (str(item.id), "Área · " + item.name)
                for item in ServiceArea.objects.filter(
                    institution_id=context.institution_id, is_active=True
                )
            ],
        ],
    )
    if request.method == "POST" and form.is_valid():
        success, _ = operation(form, lambda: directory.assign_role(context, **clean(form)))
        if success:
            return redirect("portal:roles")
    query = (
        RoleAssignment.objects.filter(membership__institution_id=context.institution_id)
        .select_related("membership__user__profile", "role")
        .order_by("-created_at")
    )
    pagination = Paginator(query, 25).get_page(request.GET.get("page"))
    rows = [
        {
            "cells": [
                person(item.membership.user),
                item.role.label,
                item.scope_type,
                str(item.scope_id or context.institution_id),
                moment(item.starts_at),
                moment(item.ends_at),
            ],
            "actions": [(reverse("portal:role-revoke", args=[item.id]), "Revocar rol")],
        }
        for item in pagination
    ]
    return page(
        request,
        "Roles y ámbitos",
        form=form,
        columns=["Persona", "Rol", "Ámbito", "Referencia", "Inicio", "Término"],
        rows=rows,
        pagination=pagination,
        links=[("portal:permission-matrix", "Consultar matriz de permisos")],
        intro=(
            "Los roles se acumulan dentro de una institución. El rol de sistemas requiere "
            "nombramiento, habilitación y MFA para ejercer permisos administrativos."
        ),
    )


@require_http_methods(["GET", "POST"])
def role_revoke(request: HttpRequest, identifier: UUID) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "identity.revoke_role", recent=False)
    get_object_or_404(
        RoleAssignment, id=identifier, membership__institution_id=context.institution_id
    )
    form = forms.ConfirmForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        success, _ = operation(form, lambda: directory.revoke_role(context, identifier))
        if success:
            return redirect("portal:roles")
    return page(
        request,
        "Revocar rol",
        form=form,
        submit="Revocar rol",
        intro=(
            "Se conserva la asignación histórica y se retira su permiso desde la siguiente "
            "operación."
        ),
    )


@require_http_methods(["GET"])
def permission_matrix(request: HttpRequest) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "identity.view_users")
    return page(
        request,
        "Matriz explícita de permisos",
        columns=["Rol", "Permisos definidos"],
        rows=[
            {"cells": [ROLE_LABELS[role], ", ".join(sorted(grants))], "actions": []}
            for role, grants in ROLE_GRANTS.items()
        ],
        intro=(
            "La asignación, el ámbito y las vigencias se comprueban en cada operación. No hay "
            "permisos financieros, de documentos ni de tickets en esta fase."
        ),
    )
