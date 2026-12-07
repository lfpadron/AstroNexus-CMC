"""Authorized templates and explicit compatible/history export modes."""

import hashlib
import io
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.utils import timezone
from openpyxl import load_workbook

from apps.identity import real_estate as catalog_gateway
from apps.identity.authorization import AccessContext, authorized, require_permission
from apps.real_estate.excel import style_sheet
from apps.real_estate.models import Institution
from apps.real_estate.services import digest, locked

from .audit import registry_event
from .excel_plan import MAIN_MODES
from .excel_state import registry_state
from .excel_validation import parse_date
from .imports import require_mode
from .workbooks import MODE_SHEETS, SCHEMAS, write_workbook

VIEW_PERMISSIONS = {
    "persons": "registry.view_person",
    "legal_entities": "legal_entity.view",
    "ownership": "ownership.view",
    "representatives": "representation.view",
    "occupants": "occupancy.view",
}


def catalogs(state: dict[str, Any]) -> list[tuple[str, str, str, str]]:
    result = []
    for identifier, building in state["buildings"].items():
        result.append(("Torre", identifier, building["name"], building["code"]))
        for code, floor in building["floors"].items():
            result.append(("Piso", code, floor["name"], identifier))
    for code, specialty in state["specialties"].items():
        if specialty["active"]:
            result.append(("Especialidad", code, specialty["name"], "Activa"))
    return result


def template(context: AccessContext, mode: str, *, building_id: UUID | None = None) -> bytes:
    if mode == "offices":
        if not building_id:
            raise ValidationError("Seleccione una torre autorizada.")
        data = catalog_gateway.export(context, building_id, template=True)
        workbook = load_workbook(io.BytesIO(data))
        instructions = workbook["Instrucciones"]
        instructions.append(("Institución", str(context.institution_id)))
        instructions.append(("Torre", str(building_id)))
        for row in instructions:
            if row[0].value == "Flujo":
                row[
                    1
                ].value = (
                    "Cargue en el portal, simule, revise las diferencias y confirme la aplicación."
                )
        style_sheet(instructions, [30, 95])
        output = io.BytesIO()
        workbook.save(output)
        workbook.close()
        return output.getvalue()
    with authorized(context, "registry.import", recent=False):
        require_mode(context, mode, building_id, recent=False)
        institution = Institution.objects.get(id=context.institution_id)
        with locked(institution):
            data = write_workbook(
                mode,
                context.institution_id,
                building_id=building_id,
                catalogs=catalogs(registry_state(context.institution_id)),
            )
            registry_event(
                context,
                "template.generated",
                institution,
                file_hash=hashlib.sha256(data).hexdigest(),
            )
            return data


def export(
    context: AccessContext,
    mode: str,
    *,
    building_id: UUID | None = None,
    compatible: bool = True,
    history: bool = False,
) -> bytes:
    if mode == "offices":
        if not building_id:
            raise ValidationError("Seleccione una torre autorizada.")
        return catalog_gateway.export(context, building_id, compatible=compatible)
    if mode not in MODE_SHEETS:
        raise ValidationError("Modalidad de exportación desconocida.")
    if history and compatible:
        raise ValidationError("El histórico requiere exportación de consulta, no importable.")
    with authorized(context, "registry.export"):
        for group in MAIN_MODES if mode == "integral" else [mode]:
            require_permission(context, VIEW_PERMISSIONS[group], recent=False)
        if mode == "integral":
            if not building_id:
                raise ValidationError("Seleccione la torre del catálogo integral.")
            require_permission(context, "real_estate.export", building_id=building_id)
        institution = Institution.objects.get(id=context.institution_id)
        with locked(institution):
            state = registry_state(context.institution_id)
            if building_id and str(building_id) not in state["buildings"]:
                raise ValidationError("La torre no pertenece a la institución autorizada.")
            rows: dict[str, list[dict[str, Any]]] = {}
            for group in MAIN_MODES:
                values = list(state[group].values())
                if group in {"ownership", "representatives", "occupants"} and not history:
                    now = timezone.now()
                    values = [
                        row
                        for row in values
                        if row["is_active"]
                        and (
                            compatible
                            or (
                                parse_date(row["starts_at"]) <= now
                                and (not row["ends_at"] or now < parse_date(row["ends_at"]))
                            )
                        )
                    ]
                # Integral exports are closed under office dependencies in the chosen tower.
                if mode == "integral" and group in {"ownership", "occupants"}:
                    values = [row for row in values if row["building"] == str(building_id)]
                rows[group] = values
            if mode == "integral":
                selected_entities = {
                    row["owner"] for row in rows["ownership"] if row["owner_type"] == "LEGAL_ENTITY"
                }
                rows["representatives"] = [
                    row
                    for row in rows["representatives"]
                    if row["legal_entity"] in selected_entities
                    and (
                        row["scope_kind"] == "ALL"
                        or all(
                            key[0] == str(building_id)
                            for key in state["scope"].get(row["reference"], set())
                        )
                    )
                ]
                rows["offices"] = [
                    row
                    for (building, _), row in state["offices"].items()
                    if building == str(building_id)
                ]
            representatives = {row["reference"] for row in rows["representatives"]}
            persons = {row["reference"] for row in rows["persons"]}
            rows["powers"] = [
                {"representation": reference, "power": power}
                for reference, powers in sorted(state["powers"].items())
                if reference in representatives
                for power in sorted(powers)
            ]
            rows["scope"] = [
                {"representation": reference, "building": building, "office": office}
                for reference, offices in sorted(state["scope"].items())
                if reference in representatives
                for building, office in sorted(offices)
            ]
            rows["specialties"] = [
                {"person": reference, "specialty": specialty}
                for reference, specialties in sorted(state["additional"].items())
                if reference in persons
                for specialty in sorted(specialties)
            ]
            data = write_workbook(
                mode,
                context.institution_id,
                building_id=building_id,
                catalogs=catalogs(state),
                rows=rows,
            )
            count = sum(len(rows.get(group, [])) for group in MODE_SHEETS[mode])
            if not compatible:
                workbook = load_workbook(io.BytesIO(data))
                instructions = workbook["Instrucciones"]
                instructions["B2"] = "astronexus-registry-consultation/1"
                instructions.append(
                    ("Consulta", "Exportación histórica" if history else "Relaciones vigentes")
                )
                for group in MODE_SHEETS[mode]:
                    if group not in MAIN_MODES:
                        continue
                    sheet = workbook[SCHEMAS[group].title]
                    index = len(SCHEMAS[group].columns) + 1
                    sheet.cell(1, index, "UUID")
                    sheet.cell(1, index + 1, "Estado de registro")
                    for row_number, row in enumerate(rows[group], 2):
                        sheet.cell(row_number, index, row["id"])
                        sheet.cell(
                            row_number,
                            index + 1,
                            "Activo"
                            if row["is_active"] in (True, "Sí")
                            else "Inactivo o cancelado",
                        )
                    style_sheet(sheet, [30] * (index + 1))
                output = io.BytesIO()
                workbook.save(output)
                workbook.close()
                data = output.getvalue()
            registry_event(
                context,
                "export.completed",
                institution,
                file_hash=hashlib.sha256(data).hexdigest(),
                after_hash=digest(
                    {
                        "mode": mode,
                        "building_id": building_id,
                        "history": history,
                        "compatible": compatible,
                        "rows": count,
                    }
                ),
            )
            return data
