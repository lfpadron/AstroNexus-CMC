"""Private registry administration and personal relationship views."""

from collections.abc import Callable
from datetime import datetime
from typing import Any, cast
from uuid import UUID

from django import forms as django_forms
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from apps.identity.authorization import AccessContext, request_context, require_permission
from apps.identity.forms import ConfirmForm
from apps.identity.models import InstitutionMembership, ProfessionalSpecialty
from apps.identity.portal import operation, page
from apps.identity.views import clean, moment, person

from . import forms, queries, services
from .authorization import protected_office, resolve_offices
from .models import DirectoryVisibilityPreference, PersonRecord, RelationshipRevision
from .workbooks import LABELS

MANAGE = {
    "persons": "registry.create_person",
    "legal_entities": "legal_entity.manage",
    "ownership": "ownership.manage",
    "representatives": "representation.manage",
    "occupants": "occupancy.manage",
    "committee": "committee.manage_appointments",
}
KINDS = {**LABELS, "committee": "Nombramientos del comité"}
STATES = {
    "SCHEDULED": "Programada",
    "CURRENT": "Vigente",
    "ENDED": "Finalizada",
    "CANCELLED": "Cancelada",
}
REASONS = {
    "OWNER": "Titularidad personal",
    "REPRESENTATIVE": "Representación de persona moral",
    **dict(forms.OCCUPANCY_CHOICES),
}


def allowed(context: AccessContext, permission: str, *, building_id: UUID | None = None) -> bool:
    try:
        require_permission(
            context,
            permission,
            building_id=building_id,
            collection=building_id is None,
            recent=False,
        )
    except PermissionDenied:
        return False
    return True


def display_person(item: PersonRecord | None) -> str:
    return f"{item.profile.first_name} {item.profile.last_name}" if item else "—"


@require_http_methods(["GET"])
def index(request: HttpRequest) -> HttpResponse:
    context = request_context(request)
    links = [
        (reverse("registry:list", args=[kind]), KINDS[kind])
        for kind, (_, permission) in queries.COLLECTIONS.items()
        if allowed(context, permission)
    ]
    if not links:
        raise PermissionDenied("No tiene permiso de consulta del padrón.")
    return page(
        request,
        "Padrón inmobiliario",
        direct_links=links,
        intro=(
            "Personas, entidades y relaciones institucionales. Los registros de padrón "
            "pueden existir sin cuenta de acceso."
        ),
    )


def cells(kind: str, item: Any) -> list[str]:
    if kind == "persons":
        state = item.profile.user.account_state if item.profile.user_id else "Sin cuenta"
        return [
            item.reference,
            display_person(item),
            "Activo" if item.is_active else "Inactivo",
            {
                "ACTIVE": "Activa",
                "PENDING_ACTIVATION": "Pendiente de activación",
                "SUSPENDED": "Suspendida",
                "DEACTIVATED": "Inactiva",
            }.get(state, state),
        ]
    if kind == "legal_entities":
        return [
            item.reference,
            item.legal_name,
            item.trade_name or "—",
            "Activo" if item.is_active else "Inactivo",
        ]
    if kind == "committee":
        label = person(item.membership.user)
        relation = dict(forms.POSITION_CHOICES)[item.position]
    elif kind == "representatives":
        label = display_person(item.person)
        relation = item.legal_entity.legal_name
    else:
        label = display_person(item.person) if item.person_id else item.legal_entity.legal_name
        relation = item.office.building.name + " · " + item.office.identifier
    return [
        item.reference,
        label,
        relation,
        moment(item.starts_at),
        moment(item.ends_at),
        STATES[item.period_state],
    ]


@require_http_methods(["GET"])
def listing(request: HttpRequest, kind: str = "persons") -> HttpResponse:
    context = request_context(request)
    query = queries.collection(context, kind)
    search = request.GET.get("q", "").strip()[:100]
    if search:
        query = query.filter(reference__icontains=search)
    pagination = Paginator(query, 25).get_page(request.GET.get("page"))
    links = []
    if allowed(context, MANAGE[kind]):
        links.append((reverse("registry:new", args=[kind]), "Registrar " + KINDS[kind].lower()))
    rows = [
        {
            "cells": cells(kind, item),
            "actions": [
                (reverse("registry:detail", args=[kind, item.id]), "Consultar registro e historial")
            ],
        }
        for item in pagination
    ]
    columns = (
        ["Referencia", "Nombre", "Estado", "Cuenta"]
        if kind == "persons"
        else ["Referencia", "Razón social", "Nombre comercial", "Estado"]
        if kind == "legal_entities"
        else ["Referencia", "Persona", "Relación", "Inicio", "Fin", "Estado"]
    )
    return page(
        request,
        KINDS[kind],
        template="registry/list.html",
        columns=columns,
        rows=rows,
        pagination=pagination,
        direct_links=links,
        search=search,
        intro=(
            "Registros institucionales con identidad permanente. Las relaciones y "
            "vigencias se administran de forma explícita."
        ),
    )


@require_http_methods(["GET", "POST"])
def edit(request: HttpRequest, kind: str, identifier: UUID | None = None) -> HttpResponse:
    context = request_context(request)
    permission = "registry.update_person" if identifier and kind == "persons" else MANAGE[kind]
    require_permission(
        context, permission, collection=kind in {"ownership", "occupants"}, recent=False
    )
    initial: dict[str, Any] = {}
    if identifier:
        item = get_object_or_404(queries.collection(context, kind), id=identifier)
        if kind == "persons":
            profile = item.professional_profile
            initial = {
                "reference": item.reference,
                "first_name": item.profile.first_name,
                "last_name": item.profile.last_name,
                "email": item.email,
                "primary_phone": item.profile.primary_phone,
                "is_active": item.is_active,
                "is_doctor": profile.is_doctor,
                "is_owner": profile.is_owner,
                "primary_specialty_id": profile.primary_specialty_id,
                "additional_specialty_ids": list(
                    ProfessionalSpecialty.objects.filter(
                        profile=profile, is_active=True
                    ).values_list("specialty_id", flat=True)
                ),
            }
        elif kind == "legal_entities":
            initial = {
                key: getattr(item, key)
                for key in (
                    "reference",
                    "legal_name",
                    "trade_name",
                    "tax_identifier",
                    "email",
                    "is_active",
                )
            }
            initial["primary_phone"] = item.phone
        else:
            raise PermissionDenied("Utilice la operación explícita de corrección de relaciones.")
    form = forms.record_form(context, kind, request.POST or None, initial)
    if identifier:
        form.fields["reference"].disabled = True
    if request.method == "POST" and form.is_valid():
        values = clean(form)
        if identifier:
            values["identifier"] = identifier
        action = {
            "persons": services.save_person,
            "legal_entities": services.save_legal_entity,
            "ownership": services.create_ownership,
            "representatives": services.create_representation,
            "occupants": services.create_occupancy,
            "committee": services.appoint_committee,
        }[kind]
        success, result = operation(
            form, lambda: cast(Callable[..., Any], action)(context, **values)
        )
        if success:
            return redirect("registry:detail", kind=kind, identifier=result.id)
    return page(
        request,
        ("Editar " if identifier else "Registrar ") + KINDS[kind].lower(),
        form=form,
        submit="Confirmar registro",
        intro=(
            "Los cambios se validan y auditan. Una clasificación o una cuenta no crea "
            "relaciones inmobiliarias automáticamente."
        ),
    )


@require_http_methods(["GET"])
def detail(request: HttpRequest, kind: str, identifier: UUID) -> HttpResponse:
    context = request_context(request)
    item = get_object_or_404(queries.collection(context, kind), id=identifier)
    facts: list[tuple[str, Any]] = [
        ("Referencia estable", item.reference),
        ("UUID", str(item.id)),
        ("Registro creado", moment(item.created_at)),
        ("Última actualización", moment(item.updated_at)),
    ]
    links: list[tuple[str, str]] = [
        (reverse("registry:list", args=[kind]), "Volver a " + KINDS[kind].lower())
    ]
    if kind == "persons":
        facts += [
            ("Nombre", display_person(item)),
            ("Correo del padrón", item.email or "No registrado"),
            ("Teléfono", item.profile.primary_phone or "No registrado"),
            ("Cuenta", "Vinculada" if item.profile.user_id else "Sin cuenta"),
        ]
        if allowed(context, "registry.update_person"):
            links.append((reverse("registry:edit", args=[kind, identifier]), "Editar persona"))
        if not item.profile.user_id and allowed(context, "registry.link_account"):
            links.append(
                (reverse("registry:link", args=[identifier]), "Vincular una cuenta existente")
            )
            if item.is_active and item.email and allowed(context, "identity.invite_users"):
                links.append(
                    (
                        reverse("registry:invite", args=[identifier]),
                        "Invitar individualmente a esta persona",
                    )
                )
    elif kind == "legal_entities":
        facts += [
            ("Razón social", item.legal_name),
            ("Nombre comercial", item.trade_name or "No registrado"),
            ("RFC informado", item.tax_identifier or "No registrado"),
            ("Correo", item.email or "No registrado"),
            ("Teléfono", item.phone or "No registrado"),
        ]
        if allowed(context, "legal_entity.manage"):
            links.append(
                (reverse("registry:edit", args=[kind, identifier]), "Editar persona moral")
            )
    else:
        facts += [
            ("Estado de vigencia", STATES[item.period_state]),
            ("Inicio", moment(item.starts_at)),
            ("Fin", moment(item.ends_at)),
            ("Referencia administrativa", item.administrative_reference or "No registrada"),
            ("Motivo administrativo", item.reason),
        ]
        if kind == "ownership":
            facts += [
                (
                    "Titular",
                    display_person(item.person) if item.person_id else item.legal_entity.legal_name,
                ),
                (
                    "Porcentaje informativo",
                    str(item.percentage) if item.percentage is not None else "Desconocido",
                ),
            ]
        elif kind == "representatives":
            facts += [
                ("Representante", display_person(item.person)),
                ("Persona moral", item.legal_entity.legal_name),
                ("Ámbito", dict(forms.SCOPE_CHOICES)[item.scope_kind]),
                (
                    "Facultades",
                    "; ".join(
                        dict(forms.POWER_CHOICES)[power.code]
                        for power in item.powers.filter(is_active=True)
                    ),
                ),
            ]
            if allowed(context, "representation.manage") and item.is_active:
                links.append(
                    (reverse("registry:powers", args=[identifier]), "Cambiar facultades y ámbito")
                )
        elif kind == "occupants":
            facts += [
                ("Ocupante", display_person(item.person)),
                ("Tipo de ocupación", dict(forms.OCCUPANCY_CHOICES)[item.occupancy_type]),
            ]
        else:
            facts += [
                ("Integrante", person(item.membership.user)),
                ("Cargo", dict(forms.POSITION_CHOICES)[item.position]),
            ]
        office = getattr(item, "office", None)
        if office:
            facts.append(("Consultorio", office.building.name + " · " + office.identifier))
            if allowed(
                context, "office_relationship.view_authorized", building_id=office.building_id
            ):
                links.append(
                    (
                        reverse("registry:office", args=[office.id]),
                        "Consultar relaciones del consultorio",
                    )
                )
        if item.is_active and allowed(
            context, MANAGE[kind], building_id=office.building_id if office else None
        ):
            links.append(
                (
                    reverse("registry:revise", args=[kind, identifier]),
                    "Finalizar, cancelar o corregir relación",
                )
            )
    histories: list[dict[str, Any]] = []
    if kind in {"persons", "legal_entities"}:
        for related_kind in ("ownership", "representatives", "occupants"):
            if kind == "legal_entities" and related_kind == "occupants":
                continue
            if not allowed(context, queries.COLLECTIONS[related_kind][1]):
                continue
            query = queries.collection(context, related_kind).filter(
                **{"person_id" if kind == "persons" else "legal_entity_id": identifier}
            )
            histories.extend(
                {
                    "label": KINDS[related_kind] + " · " + related.reference,
                    "state": STATES[related.period_state],
                    "start": moment(related.starts_at),
                    "end": moment(related.ends_at),
                    "url": reverse("registry:detail", args=[related_kind, related.id]),
                }
                for related in query
            )
    revisions = []
    if kind not in {"persons", "legal_entities"}:
        field = {
            "ownership": "ownership",
            "representatives": "representation",
            "occupants": "occupancy",
            "committee": "committee",
        }[kind]
        for revision in RelationshipRevision.objects.filter(
            institution_id=context.institution_id, **{field + "_id": identifier}
        ):
            revisions.append(
                {
                    "at": moment(revision.created_at),
                    "reason": revision.reason,
                    "before": history_fields(revision.before),
                    "after": history_fields(revision.after),
                }
            )
    return page(
        request,
        KINDS[kind] + " · " + item.reference,
        template="registry/detail.html",
        facts=facts,
        direct_links=links,
        histories=histories,
        revisions=revisions,
    )


def history_fields(snapshot: dict[str, Any]) -> list[tuple[str, Any]]:
    labels = {
        "starts_at": "Inicio",
        "ends_at": "Fin",
        "is_active": "Registro activo",
        "percentage": "Porcentaje informativo",
        "scope_kind": "Ámbito",
        "powers": "Facultades",
        "offices": "Consultorios (UUID)",
        "administrative_reference": "Referencia administrativa",
    }
    result = []
    for key, value in snapshot.items():
        if key in {"starts_at", "ends_at"}:
            value = moment(datetime.fromisoformat(value)) if value else "Abierto"
        elif key == "is_active":
            value = "Sí" if value else "No"
        elif key == "powers":
            value = "; ".join(dict(forms.POWER_CHOICES)[code] for code in value)
        elif isinstance(value, list):
            value = "; ".join(value)
        result.append((labels[key], value if value not in (None, "") else "No informado"))
    return result


@require_http_methods(["GET", "POST"])
def revise(request: HttpRequest, kind: str, identifier: UUID) -> HttpResponse:
    context = request_context(request)
    item = get_object_or_404(queries.collection(context, kind), id=identifier)
    require_permission(context, MANAGE[kind], collection=True, recent=False)
    form = forms.ReviseForm(
        request.POST or None,
        initial={
            "starts_at": item.starts_at,
            "ends_at": item.ends_at,
            "percentage": getattr(item, "percentage", None),
        },
    )
    if kind != "ownership":
        del form.fields["percentage"]
    if request.method == "POST" and form.is_valid():
        values = clean(form)
        action = values.pop("action")
        domain_kind = {"representatives": "representation", "occupants": "occupancy"}.get(
            kind, kind
        )
        success, _ = operation(
            form,
            lambda: services.revise_relationship(
                context,
                domain_kind,
                identifier,
                **values,
                cancel=action == "cancel",
                correction=action == "correct",
            ),
        )
        if success:
            return redirect("registry:detail", kind=kind, identifier=identifier)
    return page(
        request,
        "Modificar relación · " + item.reference,
        form=form,
        submit="Confirmar modificación",
        intro=(
            "La identidad y los participantes se conservan. Indique el motivo; un cambio "
            "de titular requiere finalizar y registrar una relación distinta."
        ),
    )


@require_http_methods(["GET", "POST"])
def powers(request: HttpRequest, identifier: UUID) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "representation.manage", recent=False)
    item = get_object_or_404(queries.collection(context, "representatives"), id=identifier)
    form = ConfirmForm(
        request.POST or None,
        initial={
            "scope_kind": item.scope_kind,
            "powers": list(item.powers.filter(is_active=True).values_list("code", flat=True)),
            "office_ids": list(
                item.selected_offices.filter(is_active=True).values_list("office_id", flat=True)
            ),
        },
    )
    forms.add_representation_fields(context, form)
    form.fields["reason"] = django_forms.CharField(label="Motivo administrativo", max_length=500)
    if request.method == "POST" and form.is_valid():
        success, _ = operation(
            form, lambda: services.change_representation(context, identifier, **clean(form))
        )
        if success:
            return redirect("registry:detail", kind="representatives", identifier=identifier)
    return page(request, "Facultades de representación", form=form, submit="Confirmar facultades")


@require_http_methods(["GET", "POST"])
def link(request: HttpRequest, identifier: UUID) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "registry.link_account", recent=False)
    item = get_object_or_404(queries.collection(context, "persons"), id=identifier)
    members = InstitutionMembership.objects.filter(
        institution_id=context.institution_id, user__profile__isnull=True
    ).select_related("user")
    form = ConfirmForm(request.POST or None)
    form.fields["user_id"] = forms.identifiers(
        "Cuenta institucional sin perfil vinculado",
        [(str(member.user_id), member.user.email) for member in members],
    )
    if request.method == "POST" and form.is_valid():
        success, _ = operation(
            form,
            lambda: services.link_account(
                context, identifier, form.cleaned_data["user_id"], confirmed=True
            ),
        )
        if success:
            return redirect("registry:detail", kind="persons", identifier=identifier)
    return page(
        request,
        "Vincular cuenta · " + item.reference,
        form=form,
        submit="Confirmar identidad y vínculo",
        intro=(
            "Compruebe la identidad de la persona. El vínculo es permanente y no cambia "
            "contraseñas ni factores. Las cuentas con otro perfil requieren revisión "
            "administrativa."
        ),
    )


@require_http_methods(["GET", "POST"])
def invite(request: HttpRequest, identifier: UUID) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "identity.invite_users", recent=False)
    require_permission(context, "registry.link_account", recent=False)
    item = get_object_or_404(queries.collection(context, "persons"), id=identifier)
    form = ConfirmForm(request.POST or None)
    form.fields["roles"] = django_forms.MultipleChoiceField(
        label="Roles ordinarios expresamente autorizados",
        choices=[("OWNER", "Propietario"), ("DOCTOR", "Médico")],
        widget=django_forms.CheckboxSelectMultiple,
    )
    if request.method == "POST" and form.is_valid():
        success, _ = operation(
            form,
            lambda: services.invite_person(
                context, identifier, roles=form.cleaned_data["roles"], confirmed=True
            ),
        )
        if success:
            return redirect("registry:detail", kind="persons", identifier=identifier)
    return page(
        request,
        "Invitación individual · " + item.reference,
        form=form,
        submit="Confirmar invitación individual",
        intro="Destinatario: "
        + (item.email or "Sin correo; registre uno antes de invitar.")
        + ". Esta operación es independiente de la importación y usa captura local "
        "sintética; no envía correo real.",
    )


@require_http_methods(["GET"])
def my_offices(request: HttpRequest) -> HttpResponse:
    context = request_context(request)
    accesses = resolve_offices(context)
    cards = [
        {
            "office": access.office,
            "available": access.available,
            "url": reverse("registry:my-office", args=[access.office.id]),
            "reasons": [
                {
                    "label": REASONS[reason.kind],
                    "entity": reason.legal_name,
                    "start": moment(reason.starts_at),
                    "end": moment(reason.ends_at),
                }
                for reason in access.reasons
            ],
        }
        for access in accesses
    ]
    return page(
        request,
        "Mis consultorios",
        template="registry/my_offices.html",
        office_cards=cards,
        intro=(
            "Consulta los consultorios vinculados por relaciones vigentes. Cada tarjeta "
            "reúne tus relaciones sin duplicar el consultorio."
        ),
    )


@require_http_methods(["GET"])
def my_office(request: HttpRequest, identifier: UUID) -> HttpResponse:
    context = request_context(request)
    with protected_office(context, identifier) as access:
        facts = [
            ("Consultorio", access.office.identifier),
            ("Descripción", access.office.description or "Sin descripción"),
            ("Torre", access.office.building.name),
            ("Piso", access.office.floor.name),
            ("Disponibilidad", "Disponible" if access.available else "No disponible"),
        ]
        histories = [
            {
                "label": REASONS[reason.kind]
                + (" · " + reason.legal_name if reason.legal_name else ""),
                "state": "Vigente",
                "start": moment(reason.starts_at),
                "end": moment(reason.ends_at),
            }
            for reason in access.reasons
        ]
        return page(
            request,
            "Mi consultorio · " + access.office.identifier,
            template="registry/detail.html",
            facts=facts,
            histories=histories,
            direct_links=[(reverse("registry:my-offices"), "Volver a mis consultorios")],
        )


@require_http_methods(["GET", "POST"])
def visibility(request: HttpRequest) -> HttpResponse:
    context = request_context(request)
    require_permission(context, "directory.manage_self_preferences")
    preference = DirectoryVisibilityPreference.objects.filter(
        membership__user_id=context.actor_id, membership__institution_id=context.institution_id
    ).first()
    form = forms.visibility_form(request.POST or None, preference)
    notice = None
    if request.method == "POST" and form.is_valid():
        success, _ = operation(form, lambda: services.save_visibility(context, **clean(form)))
        if success:
            notice = "Preferencias guardadas. Esta fase no publica un directorio."
    return page(
        request,
        "Mis preferencias de visibilidad",
        form=form,
        notice=notice,
        intro=(
            "Todas las opciones comienzan desactivadas. Son preferencias para un "
            "directorio futuro; guardarlas no publica datos ni amplía permisos."
        ),
    )


@require_http_methods(["GET"])
def office(request: HttpRequest, identifier: UUID) -> HttpResponse:
    context = request_context(request)
    result = queries.office_relationships(context, identifier)
    item = result["office"]
    histories = [
        {
            "label": KINDS[kind] + " · " + relation.reference,
            "state": STATES[relation.period_state],
            "start": moment(relation.starts_at),
            "end": moment(relation.ends_at),
            "url": reverse("registry:detail", args=[kind, relation.id]),
        }
        for kind in ("ownership", "occupants", "representatives")
        for relation in result[kind]
    ]
    return page(
        request,
        "Relaciones del consultorio · " + item.identifier,
        template="registry/detail.html",
        facts=[
            ("Torre", item.building.name),
            ("Piso", item.floor.name),
            ("Descripción", item.description),
            ("UUID permanente", str(item.id)),
        ],
        histories=histories,
    )
