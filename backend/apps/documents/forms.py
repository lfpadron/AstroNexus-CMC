"""Explicit Spanish document inputs; no actor, scan result or authorization from clients."""

from typing import TYPE_CHECKING, Any

from django import forms
from django.utils import timezone

from apps.identity.authorization import AccessContext, require_permission
from apps.identity.policy import ROLE_LABELS
from apps.real_estate.models import Building, Campus, Floor, Office

from .models import DocumentCategory, DocumentDraft, DocumentFile
from .services import current_revision
from .validation import DEFAULT_POLICY, DIMENSIONS

if TYPE_CHECKING:
    ChoiceBase = forms.ModelChoiceField[Any]
    MultipleBase = forms.ModelMultipleChoiceField[Any]
else:
    ChoiceBase = forms.ModelChoiceField
    MultipleBase = forms.ModelMultipleChoiceField


class LabelChoice(ChoiceBase):
    def label_from_instance(self, obj: Any) -> str:
        return str(getattr(obj, "name", getattr(obj, "identifier", obj.pk)))


class LabelMultiple(MultipleBase):
    def label_from_instance(self, obj: Any) -> str:
        if isinstance(obj, Office):
            return f"{obj.building.name}, {obj.floor.name}, consultorio {obj.identifier}"
        if isinstance(obj, DocumentFile):
            return f"{obj.original_name} ({obj.byte_count:,} bytes)"
        return str(getattr(obj, "name", obj.pk))


class AudienceForm(forms.Form):
    institution = forms.BooleanField(
        label="Toda la institución con permiso documental", required=False
    )
    relationships = forms.MultipleChoiceField(
        label="Relaciones vigentes",
        required=False,
        choices=[
            ("OWNER", "Propietarios"),
            ("OCCUPANT", "Ocupantes"),
            ("REPRESENTATIVE", "Representantes con facultad documental"),
        ],
        widget=forms.CheckboxSelectMultiple,
    )
    roles = forms.MultipleChoiceField(
        label="Roles vigentes",
        required=False,
        choices=[(key, value) for key, value in ROLE_LABELS.items() if key != "SYSTEM_ADMIN"],
    )
    committee = forms.BooleanField(label="Nombramiento vigente en el comité", required=False)
    administrative = forms.BooleanField(label="Habilitación administrativa vigente", required=False)

    def __init__(self, context: AccessContext, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        scope = require_permission(
            context, "document.preview_audience", collection=True, recent=False
        )
        models: dict[
            str, tuple[type[Campus] | type[Building] | type[Floor] | type[Office], str, str]
        ] = {
            "campuses": (Campus, "institution_id", "Campus"),
            "buildings": (Building, "campus__institution_id", "Torres"),
            "floors": (Floor, "building__campus__institution_id", "Pisos"),
            "offices": (Office, "building__campus__institution_id", "Consultorios"),
        }
        for key, (model, field, label) in models.items():
            query = model.objects.filter(**{field: context.institution_id})
            if not scope.unrestricted:
                if key == "campuses":
                    query = query.none()
                elif key == "buildings":
                    query = query.filter(id__in=scope.buildings)
                else:
                    query = query.filter(**{"building_id__in": scope.buildings})
            self.fields[key] = LabelMultiple(queryset=query, label=label, required=False)

    def group(self) -> dict[str, Any]:
        result = {}
        for key, value in self.cleaned_data.items():
            if key in {"campuses", "buildings", "floors", "offices"}:
                identifiers = [str(item.id) for item in value]
                if identifiers:
                    result[key] = identifiers
            elif value:
                result[key] = value
        return result


class DraftForm(forms.Form):
    title = forms.CharField(label="Título", max_length=200)
    description = forms.CharField(
        label="Descripción",
        max_length=2000,
        required=False,
        widget=forms.Textarea(attrs={"rows": 4}),
    )
    document_date = forms.DateField(
        label="Fecha del documento", required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
    valid_from = forms.DateTimeField(
        label="Inicio de vigencia (Ciudad de México)",
        required=False,
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
        help_text="Vacío: al publicar. La vigencia es independiente del periodo documental.",
    )
    valid_until = forms.DateTimeField(
        label="Fin de vigencia (Ciudad de México)",
        required=False,
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
    )
    track = forms.BooleanField(label="Registrar consultas y descargas", required=False)
    acknowledge = forms.BooleanField(
        label="Solicitar confirmación expresa por persona y versión", required=False
    )
    expected_revision = forms.IntegerField(min_value=0, widget=forms.HiddenInput, initial=0)

    def __init__(
        self, context: AccessContext, *args: Any, draft: DocumentDraft | None = None, **kwargs: Any
    ) -> None:
        initial = dict(kwargs.pop("initial", {}))
        if draft:
            data = current_revision(draft).payload
            initial.update({key: data[key] for key in self.base_fields if key in data})
            initial.update(file_ids=data["file_ids"], expected_revision=draft.revision_number)
            for key in ("valid_from", "valid_until"):
                if data[key]:
                    from .validation import instant

                    initial[key] = timezone.localtime(instant(data[key]))
        kwargs["initial"] = initial
        super().__init__(*args, **kwargs)
        if draft:
            self.fields["file_ids"] = LabelMultiple(
                queryset=DocumentFile.objects.filter(
                    draft=draft, validation_state="ACCEPTED", consumed_at__isnull=True
                ),
                label="Archivos de esta revisión",
                required=False,
                widget=forms.CheckboxSelectMultiple,
            )
        else:
            self.fields["category"] = LabelChoice(
                queryset=DocumentCategory.objects.filter(
                    institution_id=context.institution_id, is_active=True
                ),
                label="Categoría",
            )
            self.fields["series"] = forms.CharField(
                label="Serie documental", max_length=80, initial="GENERAL"
            )
            self.fields["period_kind"] = forms.ChoiceField(
                label="Tipo de periodo",
                required=False,
                choices=[
                    ("", "Sin periodo"),
                    ("MONTH", "Mes"),
                    ("QUARTER", "Trimestre"),
                    ("YEAR", "Año"),
                    ("RANGE", "Intervalo"),
                ],
            )
            self.fields["period_start"] = forms.DateField(
                label="Inicio del periodo",
                required=False,
                widget=forms.DateInput(attrs={"type": "date"}),
            )
            self.fields["period_end"] = forms.DateField(
                label="Fin del periodo",
                required=False,
                widget=forms.DateInput(attrs={"type": "date"}),
            )

    def payload(self, groups: list[dict[str, Any]]) -> dict[str, Any]:
        data = self.cleaned_data
        return {
            "title": data["title"],
            "description": data["description"],
            "document_date": data["document_date"].isoformat() if data["document_date"] else None,
            "valid_from": data["valid_from"].isoformat() if data["valid_from"] else None,
            "valid_until": data["valid_until"].isoformat() if data["valid_until"] else None,
            "track": data["track"],
            "acknowledge": data["acknowledge"],
            "audience": groups,
            "file_ids": [str(item.id) for item in data.get("file_ids", [])],
        }


class RevisionActionForm(forms.Form):
    expected_revision = forms.IntegerField(min_value=1, widget=forms.HiddenInput)
    reason = forms.CharField(
        label="Motivo", max_length=500, required=False, widget=forms.Textarea(attrs={"rows": 3})
    )
    at = forms.DateTimeField(
        label="Fecha de publicación programada (Ciudad de México)",
        required=False,
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}),
    )
    confirm = forms.BooleanField(label="Confirmo la operación indicada.")


class UploadForm(forms.Form):
    expected_revision = forms.IntegerField(min_value=1, widget=forms.HiddenInput)
    file = forms.FileField(
        label="Archivo PDF o XLSX autorizado",
        help_text="Hasta 25 MiB por archivo. La categoría puede establecer un límite menor.",
    )


class AcknowledgeForm(forms.Form):
    confirmed = forms.BooleanField(
        label="Confirmo que leí esta versión del documento.",
        help_text=(
            "Se registra a su nombre. No es una firma legal ni acredita comprensión del contenido."
        ),
    )


class RestrictionForm(forms.Form):
    reason = forms.CharField(
        label="Motivo de la medida", max_length=500, widget=forms.Textarea(attrs={"rows": 3})
    )
    confirm = forms.BooleanField(
        label="Confirmo que esta medida debe aplicarse a la versión indicada."
    )


class CategoryForm(forms.Form):
    code = forms.CharField(label="Código permanente", max_length=32)
    name = forms.CharField(label="Nombre", max_length=120)
    description = forms.CharField(
        label="Descripción de la política",
        max_length=1000,
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )
    active = forms.BooleanField(label="Categoría activa", required=False, initial=True)
    order = forms.IntegerField(label="Orden", min_value=0, max_value=10000, initial=0)
    formats = forms.MultipleChoiceField(
        label="Formatos permitidos",
        choices=[("PDF", "PDF"), ("XLSX", "Excel sin macros, para anexos autorizados")],
        initial=["PDF"],
        widget=forms.CheckboxSelectMultiple,
    )
    modality = forms.ChoiceField(
        label="Modalidad",
        choices=[
            ("VERSIONED", "Versionado"),
            ("PERIODIC", "Periódico"),
            ("INDIVIDUAL", "Individual"),
        ],
    )
    approval_required = forms.BooleanField(
        label="Requiere aprobación", required=False, initial=True
    )
    separation_required = forms.BooleanField(
        label="Separar preparación, aprobación y publicación", required=False, initial=True
    )
    tracking_allowed = forms.BooleanField(
        label="Permitir registro de consultas y descargas", required=False, initial=True
    )
    acknowledgement_allowed = forms.BooleanField(
        label="Permitir confirmación de lectura", required=False, initial=True
    )
    history_allowed = forms.BooleanField(
        label="Permitir historial a personas autorizadas", required=False, initial=True
    )
    text_search = forms.BooleanField(
        label="Buscar texto extraíble de PDF", required=False, initial=True
    )
    max_file_bytes = forms.IntegerField(
        label="Máximo por archivo (bytes)", min_value=1024, max_value=26214400, initial=26214400
    )
    audience_dimensions = forms.MultipleChoiceField(
        label="Dimensiones de audiencia permitidas",
        choices=list(
            zip(
                DIMENSIONS,
                [
                    "Institución",
                    "Campus",
                    "Torres",
                    "Pisos",
                    "Consultorios",
                    "Roles",
                    "Relaciones",
                    "Comité",
                    "Administración",
                ],
                strict=True,
            )
        ),
        initial=list(DIMENSIONS),
    )
    publish_roles = forms.MultipleChoiceField(
        label="Roles con facultad de publicación en esta categoría",
        choices=[(key, value) for key, value in ROLE_LABELS.items() if key != "SYSTEM_ADMIN"],
        initial=["PUBLISHER"],
    )
    revoke_roles = forms.MultipleChoiceField(
        label="Roles con facultad de revocación en esta categoría",
        choices=[(key, value) for key, value in ROLE_LABELS.items() if key != "SYSTEM_ADMIN"],
        initial=["DOCUMENT_CUSTODIAN"],
    )

    def configuration(self) -> dict[str, Any]:
        return {key: self.cleaned_data[key] for key in DEFAULT_POLICY}
