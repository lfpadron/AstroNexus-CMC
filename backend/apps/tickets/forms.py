"""Spanish portal inputs; domain commands recheck all submitted references."""

from typing import Any
from uuid import UUID, uuid4

from django import forms
from django.db.models import Q

from apps.identity.authorization import AccessContext, current_period, require_permission
from apps.identity.forms import ConfirmForm
from apps.identity.models import InstitutionMembership, ServiceArea
from apps.real_estate.models import Building, Floor
from apps.real_estate.queries import EFFECTIVE_OFFICE, office_query
from apps.real_estate.widgets import office_field
from apps.real_estate_relationships.authorization import resolve_offices
from apps.real_estate_relationships.models import LegalRepresentation, OfficeOwnership

from .authorization import visible_tickets
from .models import CLOSE_TYPES, LOCATION_KINDS, PRIORITIES, STATES, ServiceTicket, TicketMandate
from .queries import DATE_MODES, TicketFilters


def choice(label: str, values: Any, *, required: bool = True) -> forms.TypedChoiceField:
    return forms.TypedChoiceField(
        label=label,
        choices=[("", "Seleccione una opción"), *values],
        coerce=UUID,
        empty_value=None,
        required=required,
    )


class FilterForm(forms.Form):
    state = forms.ChoiceField(
        label="Estado actual", choices=[("", "Todos los estados"), *STATES.items()], required=False
    )
    priority = forms.ChoiceField(
        label="Prioridad",
        choices=[("", "Todas las prioridades"), *PRIORITIES.items()],
        required=False,
    )
    folio = forms.CharField(label="Folio", max_length=40, required=False)
    date_mode = forms.ChoiceField(
        label="Aplicar fechas a", choices=DATE_MODES.items(), initial="created", required=False
    )
    date_from = forms.DateField(
        label="Desde (México)", required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
    date_to = forms.DateField(
        label="Hasta (México)", required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
    has_rebounds = forms.ChoiceField(
        label="Rebotes",
        required=False,
        choices=[("", "Todos"), ("yes", "Con rebotes"), ("no", "Sin rebotes")],
    )
    close_type = forms.ChoiceField(
        label="Tipo de cierre", choices=[("", "Todos"), *CLOSE_TYPES.items()], required=False
    )

    def __init__(self, context: AccessContext, data: Any = None) -> None:
        super().__init__(data)
        self.fields["area"] = choice(
            "Área actual",
            ServiceArea.objects.filter(institution_id=context.institution_id).values_list(
                "id", "name"
            ),
            required=False,
        )
        self.fields["floor"] = choice(
            "Piso",
            Floor.objects.filter(
                building__campus__institution_id=context.institution_id
            ).values_list("id", "name"),
            required=False,
        )
        self.fields["office"] = office_field(
            office_query().filter(id__in=visible_tickets(context).values("office_id")),
            "Consultorio",
            required=False,
        )

    def filters(self) -> TicketFilters:
        if not self.is_valid():
            raise forms.ValidationError("Revise los filtros indicados.")
        values = self.cleaned_data.copy()
        values["date_mode"] = values["date_mode"] or "created"
        values["has_rebounds"] = {"yes": True, "no": False, "": None}[values["has_rebounds"]]
        result = TicketFilters(**values)
        result.validate()
        return result


class CreateTicketForm(ConfirmForm):
    request_key = forms.UUIDField(widget=forms.HiddenInput)
    title = forms.CharField(label="Título", max_length=180)
    description = forms.CharField(
        label="Descripción original",
        max_length=8000,
        widget=forms.Textarea(attrs={"rows": 5}),
        help_text="Se conserva sin sobrescribir. No incluya datos clínicos ni contraseñas.",
    )
    priority = forms.ChoiceField(label="Prioridad", choices=PRIORITIES.items(), initial="NORMAL")
    location_kind = forms.ChoiceField(
        label="Tipo de ubicación", choices=LOCATION_KINDS.items(), initial="GENERAL"
    )
    location_description = forms.CharField(
        label="Descripción de ubicación general o área común", max_length=500, required=False
    )

    def __init__(self, context: AccessContext, data: Any = None) -> None:
        super().__init__(data, initial={"request_key": uuid4()})
        scope = require_permission(context, "ticket.create", collection=True, recent=False)
        areas = ServiceArea.objects.filter(
            institution_id=context.institution_id, is_active=True
        ).order_by("sort_order", "name", "id")
        buildings = Building.objects.filter(
            campus__institution_id=context.institution_id, is_active=True, campus__is_active=True
        )
        if not scope.unrestricted:
            areas = areas.filter(id__in=scope.service_areas) if not scope.buildings else areas
            buildings = (
                buildings.filter(id__in=scope.buildings) if not scope.service_areas else buildings
            )
        self.fields["area_id"] = choice("Área solicitada", areas.values_list("id", "name"))
        self.fields["building_id"] = choice(
            "Torre (para torre o área común)", buildings.values_list("id", "name"), required=False
        )
        self.fields["floor_id"] = choice(
            "Piso (para ubicación por piso)",
            Floor.objects.filter(building__in=buildings, is_active=True).values_list("id", "name"),
            required=False,
        )
        own = [
            access.office.id
            for access in resolve_offices(context)
            if access.available
            and any(reason.kind != "REPRESENTATIVE" for reason in access.reasons)
        ]
        representations = LegalRepresentation.objects.filter(
            current_period(),
            institution_id=context.institution_id,
            person__profile__user_id=context.actor_id,
            person__is_active=True,
            legal_entity__is_active=True,
            powers__code="TICKET_CREATE",
            powers__is_active=True,
        ).select_related("legal_entity")
        mandates = TicketMandate.objects.filter(
            current_period(),
            current_period("membership__"),
            institution_id=context.institution_id,
            membership__user_id=context.actor_id,
            person__is_active=True,
            powers__contains=["TICKET_CREATE"],
        ).select_related("person__profile")
        entity_offices: set[UUID] = set()
        for representation in representations.prefetch_related("selected_offices"):
            owned = OfficeOwnership.objects.filter(
                current_period(), legal_entity_id=representation.legal_entity_id
            )
            if representation.scope_kind == "SELECTED":
                owned = owned.filter(
                    office_id__in=[
                        item.office_id
                        for item in representation.selected_offices.all()
                        if item.is_active
                    ]
                )
            entity_offices.update(owned.values_list("office_id", flat=True))
        offices = (
            office_query()
            .filter(EFFECTIVE_OFFICE, building__campus__institution_id=context.institution_id)
            .filter(
                Q(id__in=own) | Q(id__in=entity_offices) | Q(id__in=mandates.values("office_id"))
            )
        )
        self.fields["office_id"] = office_field(offices, "Consultorio", required=False)
        self.fields["representation_id"] = choice(
            "Persona moral representada (facultad expresa)",
            [(item.id, item.legal_entity.legal_name) for item in representations],
            required=False,
        )
        self.fields["mandate_id"] = choice(
            "Persona representada (mandato expreso)",
            [
                (item.id, f"{item.person.profile.first_name} {item.person.profile.last_name}")
                for item in mandates
            ],
            required=False,
        )
        self.order_fields(
            [
                "title",
                "description",
                "area_id",
                "priority",
                "location_kind",
                "office_id",
                "floor_id",
                "building_id",
                "location_description",
                "representation_id",
                "mandate_id",
                "request_key",
                "confirm",
            ]
        )

    def clean(self) -> dict[str, Any]:
        data = super().clean() or {}
        kind = data.get("location_kind", "")
        field = {
            "OFFICE": "office_id",
            "FLOOR": "floor_id",
            "BUILDING": "building_id",
            "COMMON": "building_id",
        }.get(kind)
        if field and not data.get(field):
            self.add_error(field, "Seleccione la ubicación indicada.")
        if kind in {"GENERAL", "COMMON"} and not data.get("location_description"):
            self.add_error("location_description", "Describa dónde ocurre la incidencia.")
        if data.get("representation_id") and data.get("mandate_id"):
            self.add_error("mandate_id", "Seleccione una sola representación.")
        return data

    def command(self) -> dict[str, Any]:
        data = {
            k: v
            for k, v in self.cleaned_data.items()
            if k not in {"confirm", "office_id", "floor_id", "building_id"}
        }
        field = {
            "OFFICE": "office_id",
            "FLOOR": "floor_id",
            "BUILDING": "building_id",
            "COMMON": "building_id",
        }.get(data["location_kind"])
        data["location_id"] = self.cleaned_data[field] if field else None
        return data


ACTION_LABELS = {
    "claim": "Tomar ticket",
    "assign": "Asignar responsable",
    "transfer": "Transferir área",
    "priority": "Reclasificar prioridad",
    "progress": "Agregar información visible",
    "internal-note": "Agregar nota interna",
    "request-information": "Solicitar información",
    "respond-information": "Responder solicitud de información",
    "finish-information": "Concluir solicitud de información",
    "resolve": "Registrar solución",
    "rebound": "Rechazar solución y abrir rebote",
    "accept": "Aceptar solución y cerrar",
    "cancel": "Cancelar ticket",
    "relate": "Relacionar ticket",
    "upload": "Adjuntar evidencias",
    "restrict": "Restringir evidencia",
}


class MultipleFilesInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFilesField(forms.FileField):
    def clean(self, data: Any, initial: Any = None) -> Any:
        if not isinstance(data, list):
            data = [data] if data else []
        if not 1 <= len(data) <= 5:
            raise forms.ValidationError("Seleccione entre uno y cinco archivos.")
        return [super(MultipleFilesField, self).clean(item, initial) for item in data]


def action_form(
    context: AccessContext, ticket: ServiceTicket, action: str, data: Any = None, files: Any = None
) -> ConfirmForm:
    form = ConfirmForm(data, files, initial={"expected_version": ticket.version})
    form.fields["expected_version"] = forms.IntegerField(min_value=1, widget=forms.HiddenInput)
    field = forms.CharField(
        label="Motivo", max_length=4000, widget=forms.Textarea(attrs={"rows": 4})
    )
    if action in {
        "assign",
        "transfer",
        "priority",
        "finish-information",
        "rebound",
        "cancel",
        "relate",
        "restrict",
    }:
        form.fields["reason"] = field
    if action in {"progress", "internal-note"}:
        form.fields["content"] = forms.CharField(
            label="Nota interna" if action == "internal-note" else "Información visible",
            max_length=8000,
            widget=forms.Textarea(attrs={"rows": 5}),
        )
    if action == "assign":
        form.fields["membership_id"] = choice(
            "Responsable del área",
            [
                (member.id, f"{member.user.profile.first_name} {member.user.profile.last_name}")
                for member in InstitutionMembership.objects.filter(
                    current_period(),
                    institution_id=context.institution_id,
                    user__is_active=True,
                    staff_assignments__service_area_id=ticket.area_id,
                    staff_assignments__is_active=True,
                )
                .select_related("user__profile")
                .distinct()
            ],
        )
    if action == "transfer":
        form.fields["area_id"] = choice(
            "Área receptora",
            ServiceArea.objects.filter(institution_id=context.institution_id, is_active=True)
            .exclude(id=ticket.area_id)
            .values_list("id", "name"),
        )
    if action == "priority":
        form.fields["priority"] = forms.ChoiceField(
            label="Nueva prioridad", choices=PRIORITIES.items()
        )
    if action == "request-information":
        form.fields["question"] = forms.CharField(
            label="Información solicitada", max_length=4000, widget=forms.Textarea
        )
        form.fields["expires_at"] = forms.DateTimeField(
            label="Vencimiento opcional (México)",
            required=False,
            widget=forms.DateTimeInput(attrs={"type": "datetime-local"}),
        )
    if action in {"respond-information", "finish-information"}:
        form.fields["request_id"] = choice(
            "Solicitud pendiente",
            [
                (item.id, item.question.text)
                for item in ticket.information_requests.filter(
                    closed_at__isnull=True
                ).select_related("question")
            ],
        )
    if action == "respond-information":
        form.fields["response"] = forms.CharField(
            label="Respuesta", max_length=8000, widget=forms.Textarea
        )
    if action == "resolve":
        form.fields["solution"] = forms.CharField(
            label="Solución realizada", max_length=8000, widget=forms.Textarea
        )
    if action == "accept":
        form.fields["comment"] = forms.CharField(
            label="Comentario opcional", max_length=1000, required=False, widget=forms.Textarea
        )
    if action == "relate":
        form.fields["target_id"] = choice(
            "Ticket relacionado",
            [
                (item.id, f"{item.folio}: {item.title}")
                for item in visible_tickets(context).exclude(id=ticket.id)
            ],
        )
        form.fields["kind"] = forms.ChoiceField(
            label="Relación",
            choices=[
                ("RELATED_TO", "Relacionado"),
                ("DUPLICATE_OF", "Duplicado de"),
                ("RECURRENCE_OF", "Recurrencia de"),
            ],
        )
    if action == "upload":
        form.fields["files"] = MultipleFilesField(
            label="Fotografías o PDF",
            widget=MultipleFilesInput(
                attrs={"accept": "image/jpeg,image/png,image/webp,application/pdf"}
            ),
            help_text=(
                "Hasta cinco archivos de 10 MiB. En la demostración solo se admiten "
                "los archivos sintéticos controlados."
            ),
        )
        form.fields["caption"] = forms.CharField(
            label="Descripción de las evidencias", max_length=1000
        )
        form.fields["visibility"] = forms.ChoiceField(
            label="Visibilidad",
            choices=[
                ("REQUESTER_VISIBLE", "Visible para participantes"),
                ("INTERNAL", "Interna: solo personal autorizado"),
            ],
        )
    if action == "restrict":
        form.fields["attachment_id"] = choice(
            "Evidencia",
            ticket.attachments.filter(restricted_at__isnull=True).values_list(
                "id", "upload__original_name"
            ),
        )
    form.order_fields([key for key in form.fields if key != "confirm"] + ["confirm"])
    return form
