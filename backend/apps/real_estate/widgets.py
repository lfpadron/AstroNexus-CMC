"""Reusable progressively enhanced office selection; submitted UUIDs remain validated."""

from collections.abc import Iterable
from typing import Any
from uuid import UUID

from django import forms

from .models import Office


class OfficeSelect(forms.Select):
    def __init__(self, catalog: dict[str, dict[str, str]], *, multiple: bool = False) -> None:
        self.catalog = catalog
        self.allow_multiple_selected = multiple
        super().__init__(attrs={"data-office-picker": "multiple" if multiple else "single"})

    def create_option(
        self,
        name: str,
        value: Any,
        label: Any,
        selected: bool,
        index: int,
        subindex: Any = None,
        attrs: Any = None,
    ) -> dict[str, Any]:
        option = super().create_option(name, value, label, selected, index, subindex, attrs)
        option["attrs"].update(
            {"data-" + key: item for key, item in self.catalog.get(str(value), {}).items()}
        )
        return option


def office_field(
    offices: Iterable[Office], label: str, *, multiple: bool = False, required: bool = True
) -> forms.Field:
    choices = []
    catalog = {}
    for office in offices:
        title = f"{office.building.name} / {office.floor.name} / {office.identifier}"
        if office.description:
            title += f" / {office.description}"
        if not office.is_active:
            title += " / No disponible"
        choices.append((str(office.id), title))
        catalog[str(office.id)] = {
            "building": str(office.building_id),
            "building-label": office.building.name,
            "floor": str(office.floor_id),
            "floor-label": office.floor.name,
            "identifier": office.identifier,
            "description": office.description,
        }
    widget = OfficeSelect(catalog, multiple=multiple)
    if multiple:
        return forms.TypedMultipleChoiceField(
            label=label, choices=choices, coerce=UUID, required=required, widget=widget
        )
    return forms.TypedChoiceField(
        label=label,
        choices=[("", "Seleccione un consultorio"), *choices],
        coerce=UUID,
        empty_value=None,
        required=required,
        widget=widget,
    )
