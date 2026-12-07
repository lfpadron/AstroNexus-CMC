"""Spanish portal forms; choices are bound to the authorized institution."""

from typing import Any
from uuid import UUID

from django import forms
from django.utils import timezone

from apps.identity.authorization import AccessContext, require_permission
from apps.identity.forms import ConfirmForm
from apps.identity.models import InstitutionMembership, PersonProfile, Specialty
from apps.identity.views import can, person
from apps.real_estate.queries import office_query
from apps.real_estate.widgets import office_field
from apps.tickets.policy import TICKET_POWERS

from .models import DirectoryVisibilityPreference, LegalEntity, PersonRecord

POWER_CHOICES = [
    ("VIEW_REPRESENTED_OFFICES", "Consultar los consultorios representados"),
    ("VIEW_OWNERSHIP_RELATIONSHIPS", "Consultar relaciones de titularidad representadas"),
]
POWER_CHOICES.extend(TICKET_POWERS.items())
OCCUPANCY_CHOICES = [
    ("OWNER_OCCUPANT", "Propietario ocupante"),
    ("TENANT", "Arrendatario"),
    ("AUTHORIZED_OCCUPANT", "Ocupante autorizado"),
]
POSITION_CHOICES = [
    ("PRESIDENT", "Presidencia"),
    ("SECRETARY", "Secretaría"),
    ("TREASURER", "Tesorería"),
    ("MEMBER", "Integrante"),
]
SCOPE_CHOICES = [
    ("ALL", "Todos los consultorios propios de la persona moral"),
    ("SELECTED", "Solo los consultorios seleccionados"),
]


def instant(label: str, *, required: bool = True) -> forms.DateTimeField:
    return forms.DateTimeField(
        label=label,
        required=required,
        widget=forms.DateTimeInput(format="%Y-%m-%dT%H:%M", attrs={"type": "datetime-local"}),
        help_text="Hora de Ciudad de México. El inicio se incluye y el fin se excluye.",
    )


def identifiers(
    label: str, choices: list[tuple[str, str]], *, required: bool = True, multiple: bool = False
) -> forms.Field:
    if multiple:
        return forms.TypedMultipleChoiceField(
            label=label,
            choices=choices,
            coerce=UUID,
            required=required,
            widget=forms.CheckboxSelectMultiple,
        )
    return forms.TypedChoiceField(
        label=label,
        choices=[("", "Seleccione una opción"), *choices],
        coerce=UUID,
        empty_value=None,
        required=required,
    )


def people(context: AccessContext) -> list[tuple[str, str]]:
    require_permission(context, "registry.view_person", recent=False)
    return [
        (str(item.id), f"{item.reference} · {item.profile.first_name} {item.profile.last_name}")
        for item in PersonRecord.objects.filter(
            institution_id=context.institution_id, is_active=True
        ).select_related("profile")
    ]


def legal_entities(context: AccessContext) -> list[tuple[str, str]]:
    require_permission(context, "legal_entity.view", recent=False)
    return [
        (str(item.id), f"{item.reference} · {item.legal_name}")
        for item in LegalEntity.objects.filter(
            institution_id=context.institution_id, is_active=True
        )
    ]


def office_choices(context: AccessContext, permission: str) -> list[tuple[str, str]]:
    scope = require_permission(context, permission, collection=True, recent=False)
    query = office_query().filter(building__campus__institution_id=context.institution_id)
    if not scope.unrestricted:
        query = query.filter(building_id__in=scope.buildings)
    return [
        (
            str(item.id),
            f"{item.building.name} · {item.floor.name} · {item.identifier}"
            + (" · No disponible" if not item.is_active else ""),
        )
        for item in query
    ]


def record_form(
    context: AccessContext, kind: str, data: Any, initial: dict[str, Any]
) -> ConfirmForm:
    form = ConfirmForm(data, initial=initial)
    form.fields["reference"] = forms.CharField(
        label="Referencia estable",
        max_length=40,
        help_text=(
            "Identifica este registro. Conserve la misma referencia al importar actualizaciones."
        ),
    )
    if kind == "persons":
        form.fields.update(
            first_name=forms.CharField(label="Nombre", max_length=100),
            last_name=forms.CharField(label="Apellidos", max_length=150),
            email=forms.EmailField(
                label="Correo del padrón (opcional)",
                required=False,
                help_text="Es informativo; no cambia el correo de acceso.",
            ),
            primary_phone=forms.CharField(
                label="Teléfono principal (opcional)", max_length=32, required=False
            ),
            is_active=forms.BooleanField(label="Registro activo", required=False, initial=True),
            is_doctor=forms.BooleanField(label="Persona médica", required=False),
            is_owner=forms.BooleanField(
                label="Propietario (clasificación informativa)",
                required=False,
                help_text="Esta clasificación no crea titularidad ni permisos.",
            ),
        )
        choices = [
            (str(item.id), item.name)
            for item in Specialty.objects.filter(
                institution_id=context.institution_id, is_active=True
            )
        ]
        form.fields["primary_specialty_id"] = identifiers(
            "Especialidad principal", choices, required=False
        )
        form.fields["additional_specialty_ids"] = identifiers(
            "Especialidades adicionales", choices, required=False, multiple=True
        )
        if not initial and can(context, "registry.link_account"):
            profiles = (
                PersonProfile.objects.filter(
                    user__memberships__institution_id=context.institution_id
                )
                .exclude(personrecord__institution_id=context.institution_id)
                .select_related("user")
                .distinct()
            )
            form.fields["existing_profile_id"] = identifiers(
                "Reutilizar perfil de una cuenta existente (opcional)",
                [
                    (str(profile.id), f"{profile.first_name} {profile.last_name}")
                    for profile in profiles
                ],
                required=False,
            )
            form.fields["existing_profile_id"].help_text = (
                "Si ya existe la cuenta, conserve exactamente su nombre y teléfono. "
                "No se fusionan perfiles por coincidencia."
            )
    elif kind == "legal_entities":
        form.fields.update(
            legal_name=forms.CharField(label="Razón social", max_length=200),
            trade_name=forms.CharField(
                label="Nombre comercial (opcional)", max_length=200, required=False
            ),
            tax_identifier=forms.CharField(
                label="RFC (opcional)",
                max_length=12,
                required=False,
                help_text="Solo se valida formato; no certifica autenticidad.",
            ),
            email=forms.EmailField(label="Correo institucional (opcional)", required=False),
            primary_phone=forms.CharField(
                label="Teléfono institucional (opcional)", max_length=32, required=False
            ),
            is_active=forms.BooleanField(label="Registro activo", required=False, initial=True),
        )
    else:
        form.fields.update(
            starts_at=instant("Inicio"),
            ends_at=instant("Fin (opcional)", required=False),
            administrative_reference=forms.CharField(
                label="Referencia administrativa (opcional)", max_length=120, required=False
            ),
            reason=forms.CharField(
                label="Motivo administrativo",
                max_length=500,
                widget=forms.Textarea(attrs={"rows": 3}),
            ),
        )
        form.initial.setdefault("starts_at", timezone.now())
        if kind == "committee":
            require_permission(context, "identity.view_users", recent=False)
            members = (
                InstitutionMembership.objects.filter(institution_id=context.institution_id)
                .exclude(user_id=context.actor_id)
                .select_related("user__profile")
            )
            form.fields["membership_id"] = identifiers(
                "Persona con membresía institucional",
                [(str(item.id), person(item.user)) for item in members],
            )
            form.fields["position"] = forms.ChoiceField(label="Cargo", choices=POSITION_CHOICES)
        else:
            form.fields["person_id"] = identifiers(
                "Persona física", people(context), required=kind != "ownership"
            )
            if kind in {"ownership", "representatives"}:
                form.fields["legal_entity_id"] = identifiers(
                    "Persona moral", legal_entities(context), required=kind == "representatives"
                )
            if kind == "ownership":
                form.fields[
                    "person_id"
                ].help_text = "Seleccione una persona física o moral, únicamente una."
                form.fields["percentage"] = forms.DecimalField(
                    label="Porcentaje informativo (opcional)",
                    min_value=0.0001,
                    max_value=100,
                    decimal_places=4,
                    max_digits=7,
                    required=False,
                )
            if kind == "representatives":
                add_representation_fields(context, form)
            else:
                form.fields["office_id"] = identifiers(
                    "Consultorio",
                    office_choices(
                        context, "ownership.manage" if kind == "ownership" else "occupancy.manage"
                    ),
                )
                form.fields["historical"] = forms.BooleanField(
                    label="Registro histórico concluido en un consultorio no disponible",
                    required=False,
                    help_text="Requiere fecha de fin pasada y motivo. No concede operación actual.",
                )
                if kind == "occupants":
                    form.fields["occupancy_type"] = forms.ChoiceField(
                        label="Tipo de ocupación", choices=OCCUPANCY_CHOICES
                    )
    form.order_fields([key for key in form.fields if key != "confirm"] + ["confirm"])
    return form


def add_representation_fields(context: AccessContext, form: ConfirmForm) -> None:
    form.fields["scope_kind"] = forms.ChoiceField(label="Ámbito explícito", choices=SCOPE_CHOICES)
    form.fields["powers"] = forms.MultipleChoiceField(
        label="Facultades expresas", choices=POWER_CHOICES, widget=forms.CheckboxSelectMultiple
    )
    scope = require_permission(context, "representation.manage", collection=True, recent=False)
    offices = office_query().filter(building__campus__institution_id=context.institution_id)
    if not scope.unrestricted:
        offices = offices.filter(building_id__in=scope.buildings)
    form.fields["office_ids"] = office_field(
        offices,
        "Consultorios seleccionados",
        required=False,
        multiple=True,
    )
    form.fields["office_ids"].help_text = (
        "Seleccione únicamente si eligió ámbito limitado. "
        "La persona moral debe tener titularidad compatible."
    )


class ReviseForm(ConfirmForm):
    action = forms.ChoiceField(
        label="Operación explícita",
        choices=[
            ("end", "Finalizar relación"),
            ("cancel", "Cancelar registro"),
            ("correct", "Corregir periodo o porcentaje"),
        ],
    )
    starts_at = instant("Inicio corregido", required=False)
    ends_at = instant("Fin", required=False)
    percentage = forms.DecimalField(
        label="Porcentaje corregido (solo titularidad)",
        min_value=0.0001,
        max_value=100,
        decimal_places=4,
        max_digits=7,
        required=False,
    )
    reason = forms.CharField(
        label="Motivo administrativo", max_length=500, widget=forms.Textarea(attrs={"rows": 3})
    )


def visibility_form(data: Any, preference: DirectoryVisibilityPreference | None) -> ConfirmForm:
    form = ConfirmForm(data)
    labels = {
        "professional_name": "Nombre profesional",
        "email": "Correo",
        "phone": "Teléfono",
        "description": "Descripción profesional",
        "specialties": "Especialidades",
        "offices": "Consultorios",
    }
    for key, label in labels.items():
        form.fields[key] = forms.BooleanField(
            label="Autorizar visibilidad de " + label.lower(),
            initial=getattr(preference, key, False),
            required=False,
        )
    form.order_fields([*labels, "confirm"])
    return form
