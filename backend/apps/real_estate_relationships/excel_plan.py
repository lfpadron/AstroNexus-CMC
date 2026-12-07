"""Whole-book dependency planning without database mutation."""

import copy
import hashlib
import io
import re
import zipfile
from datetime import datetime
from typing import Any, cast
from uuid import UUID

from django.core.exceptions import ValidationError
from django.utils import timezone
from openpyxl import load_workbook

from apps.identity.authorization import AccessContext
from apps.identity.real_estate import private_workbook
from apps.real_estate import excel as office_excel
from apps.real_estate.models import Building
from apps.real_estate.services import digest

from .excel_state import context_hash, registry_state
from .excel_validation import normalize_row, parse_date, relationship_errors
from .services import stable_reference
from .workbooks import FORMAT, SCHEMAS, read_workbook

MAIN_MODES = ("persons", "legal_entities", "ownership", "representatives", "occupants")


def office_payload(building: Building, rows: list[dict[str, Any]]) -> bytes:
    """Reuses the approved F1.1 format; deterministic bytes allow exact plan rechecks."""
    with private_workbook() as path:
        office_excel.write_template(
            path,
            list(building.floors.values_list("code", "name")),
            rows=cast(
                list[tuple[str, str, str, str]],
                [
                    tuple(
                        row[key] if row[key] is not None else ""
                        for key in ("floor", "identifier", "description", "active")
                    )
                    for row in rows
                ],
            ),
        )
        workbook = load_workbook(path)
        workbook.properties.created = datetime(2000, 1, 1)
        workbook.properties.modified = datetime(2000, 1, 1)
        output = io.BytesIO()
        workbook.save(output)
        workbook.close()
    # Openpyxl assigns ZIP timestamps and a save-time core property. Normalize only
    # this internally generated adapter workbook, never the uploaded original.
    result = io.BytesIO()
    with (
        zipfile.ZipFile(io.BytesIO(output.getvalue())) as source,
        zipfile.ZipFile(result, "w", zipfile.ZIP_DEFLATED) as target,
    ):
        for item in source.infolist():
            data = source.read(item)
            if item.filename == "docProps/core.xml":
                data = re.sub(
                    rb"(<dcterms:modified[^>]*>).*?(</dcterms:modified>)",
                    rb"\g<1>2000-01-01T00:00:00Z\2",
                    data,
                )
            info = zipfile.ZipInfo(item.filename, (2000, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            target.writestr(info, data)
    return result.getvalue()


def validate_dependencies(
    mode: str, values: dict[str, Any], state: dict[str, Any], *, creating: bool
) -> None:
    if mode == "persons":
        specialty = state["specialties"].get(values["primary_specialty"])
        if values["is_doctor"] == "Sí" and not specialty:
            raise ValidationError("Una persona médica requiere especialidad principal existente.")
        if values["primary_specialty"] and (not specialty or not specialty["active"]):
            raise ValidationError("La especialidad no está disponible en esta institución.")
    elif mode == "legal_entities":
        if values["tax_identifier"] and not re.fullmatch(
            r"[A-Z&Ñ]{3}[0-9]{6}[A-Z0-9]{3}", values["tax_identifier"]
        ):
            raise ValidationError("El RFC opcional no tiene formato de persona moral.")
    else:
        dependencies = (
            [("persons" if values["owner_type"] == "PERSON" else "legal_entities", values["owner"])]
            if mode == "ownership"
            else [("persons", values["person"])]
        )
        if mode == "representatives":
            dependencies.append(("legal_entities", values["legal_entity"]))
        for group, reference in dependencies:
            record = state[group].get(reference)
            if not record or (creating and record["is_active"] != "Sí"):
                raise ValidationError(
                    "Una persona o entidad dependiente no existe o está inactiva."
                )
        if mode in {"ownership", "occupants"}:
            office = state["offices"].get((values["building"], values["office"]))
            if not office:
                raise ValidationError(
                    "El consultorio no existe en la torre e institución indicadas."
                )
            if (
                creating
                and not office["available"]
                and not (values["ends_at"] and parse_date(values["ends_at"]) <= timezone.now())
            ):
                raise ValidationError(
                    "El consultorio está inactivo; solo admite un hecho histórico concluido."
                )


def build_plan(
    context: AccessContext, mode: str, data: bytes, building_id: UUID | None
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, list[dict[str, Any]]]]:
    before = registry_state(context.institution_id)
    staged = copy.deepcopy(before)
    plan: dict[str, Any] = {
        "format": FORMAT,
        "mode": mode,
        "user_id": str(context.actor_id),
        "institution_id": str(context.institution_id),
        "building_id": str(building_id) if building_id else None,
        "generated_at": timezone.now().isoformat(),
        "file_hash": hashlib.sha256(data).hexdigest(),
        "context_hash": context_hash(context.institution_id),
        "rows": [],
        "warnings": [
            "Las filas ausentes y los valores opcionales vacíos conservan datos existentes.",
            "No se crean cuentas, permisos ni invitaciones. El correo es informativo.",
        ],
        "dependency_order": ["offices", *MAIN_MODES],
        "applicable": False,
    }
    raw: dict[str, list[dict[str, Any]]] = {}
    entries: dict[tuple[str, str], dict[str, Any]] = {}

    def failure(entry: dict[str, Any], message: str) -> None:
        entry.update(action="ERROR", error=message)

    try:
        _, raw = read_workbook(data, mode, context.institution_id, building_id)
    except ValidationError as exc:
        plan["rows"].append(
            {
                "sheet": "Instrucciones",
                "row": 0,
                "action": "ERROR",
                "error": "; ".join(exc.messages),
            }
        )
    if "offices" in raw:
        if not building_id or str(building_id) not in before["buildings"]:
            plan["rows"].append(
                {
                    "sheet": "Consultorios",
                    "row": 0,
                    "action": "ERROR",
                    "error": "Seleccione una torre autorizada para la importación integral.",
                }
            )
        else:
            building = Building.objects.get(id=building_id)
            with private_workbook(office_payload(building, raw["offices"])) as path:
                office_plan, office_rows = office_excel.build_plan(building, path)
            plan["office_plan"] = office_plan
            for item in office_plan["rows"]:
                plan["rows"].append(
                    {
                        "sheet": "Consultorios",
                        "row": item["row"],
                        "action": item["action"],
                        **({"error": item["error"]} if item.get("error") else {}),
                    }
                )
            if not office_plan["applicable"] and not office_plan["rows"]:
                plan["rows"].append(
                    {
                        "sheet": "Consultorios",
                        "row": 0,
                        "action": "ERROR",
                        "error": "El formato de consultorios contiene errores.",
                    }
                )
            if office_plan["applicable"]:
                for office_row in office_rows:
                    previous = staged["offices"].get((str(building_id), office_row.identifier), {})
                    floor = staged["buildings"][str(building_id)]["floors"][office_row.floor]
                    staged["offices"][(str(building_id), office_row.identifier)] = {
                        **previous,
                        "building": str(building_id),
                        "identifier": office_row.identifier,
                        "floor": office_row.floor,
                        "description": office_row.description or previous.get("description", ""),
                        "active": "Sí" if office_row.active else "No",
                        "available": office_row.active
                        and floor["active"]
                        and staged["buildings"][str(building_id)]["active"],
                    }
    for group in MAIN_MODES:
        for row in raw.get(group, []):
            entry: dict[str, Any] = {
                "sheet": SCHEMAS[group].title,
                "row": row["row"],
                "action": "ERROR",
            }
            plan["rows"].append(entry)
            try:
                reference = (
                    stable_reference(row["reference"]) if isinstance(row["reference"], str) else ""
                )
                if not reference or (group, reference) in entries:
                    raise ValidationError("Referencia vacía o duplicada en la misma hoja.")
                entries[(group, reference)] = entry
                previous = before[group].get(reference)
                values = normalize_row(group, row, previous)
                validate_dependencies(group, values, staged, creating=previous is None)
                if previous and group in {"ownership", "representatives", "occupants"}:
                    for key in values.keys() - {"reference", "administrative_reference"}:
                        old_value = previous[key]
                        if key == "percentage" and old_value:
                            from decimal import Decimal

                            old_value = format(Decimal(old_value).normalize(), "f")
                        if values[key] != old_value:
                            raise ValidationError(
                                "Esta corrección de relación requiere la operación "
                                "administrativa individual."
                            )
                    if not previous.get("is_active", True):
                        raise ValidationError(
                            "Una relación cancelada no se reactiva mediante importación."
                        )
                changes = {
                    key: value
                    for key, value in values.items()
                    if not previous or value != previous.get(key)
                }
                entry["action"] = "CREATE" if not previous else "UPDATE" if changes else "UNCHANGED"
                entry["before_hash"] = digest(previous) if previous else None
                entry["after_hash"] = digest(values)
                staged[group][reference] = {**(previous or {}), **values}
            except ValidationError as exc:
                failure(entry, "; ".join(exc.messages))
    seen_aux: set[tuple[str, ...]] = set()
    for group in ("powers", "scope", "specialties"):
        for row in raw.get(group, []):
            entry = {"sheet": SCHEMAS[group].title, "row": row["row"], "action": "UNCHANGED"}
            plan["rows"].append(entry)
            try:
                values = normalize_row(group, row, None)
                auxiliary_key = (group, *values.values())
                if auxiliary_key in seen_aux:
                    raise ValidationError("Fila auxiliar duplicada.")
                seen_aux.add(auxiliary_key)
                parent_group = "persons" if group == "specialties" else "representatives"
                reference = values["person" if group == "specialties" else "representation"]
                if reference not in staged[parent_group]:
                    raise ValidationError(
                        "La referencia auxiliar no tiene una persona o representación válida."
                    )
                field = "additional" if group == "specialties" else group
                value = (
                    values["specialty"]
                    if group == "specialties"
                    else values["power"]
                    if group == "powers"
                    else (values["building"], values["office"])
                )
                if group == "specialties" and (
                    value not in staged["specialties"] or not staged["specialties"][value]["active"]
                ):
                    raise ValidationError("La especialidad adicional no está disponible.")
                if group == "scope" and value not in staged["offices"]:
                    raise ValidationError(
                        "El consultorio de representación no existe en el ámbito autorizado."
                    )
                existing = before[field].get(reference, set())
                if (
                    group in {"powers", "scope"}
                    and reference in before["representatives"]
                    and value not in existing
                ):
                    raise ValidationError(
                        "Cambiar facultades o ámbito requiere una operación individual explícita."
                    )
                if value not in existing:
                    entry["action"] = "CREATE"
                staged[field].setdefault(reference, set()).add(value)
            except ValidationError as exc:
                failure(entry, "; ".join(exc.messages))
    for group, reference, message in relationship_errors(staged):
        if (group, reference) in entries:
            failure(entries[(group, reference)], message)
        elif not any(row.get("error") == message and row["row"] == 0 for row in plan["rows"]):
            plan["rows"].append(
                {"sheet": SCHEMAS[group].title, "row": 0, "action": "ERROR", "error": message}
            )
    plan["counts"] = {
        action: sum(row["action"] == action for row in plan["rows"])
        for action in ("CREATE", "UPDATE", "UNCHANGED", "ERROR")
    }
    plan["counts_by_sheet"] = {
        sheet: {
            action: sum(row["sheet"] == sheet and row["action"] == action for row in plan["rows"])
            for action in plan["counts"]
        }
        for sheet in sorted({row["sheet"] for row in plan["rows"]})
    }
    plan["applicable"] = plan["counts"]["ERROR"] == 0
    plan["plan_hash"] = digest(
        {
            key: value
            for key, value in plan.items()
            if key != "generated_at" and key != "office_plan"
        }
        | {"office_plan_hash": plan.get("office_plan", {}).get("plan_hash")}
    )
    return plan, before, staged, raw
