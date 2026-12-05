"""Versioned, bounded XLSX interchange; no formulas or external relationships."""

import hashlib
import io
import json
import zipfile
import zlib
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException
from django.core.exceptions import ValidationError
from django.db import connection
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils.exceptions import InvalidFileException
from openpyxl.worksheet.worksheet import Worksheet

from .access import AuthenticatedContext, verify_context
from .models import Building, Floor
from .queries import effectively_active, office_query
from .services import (
    LocalContext,
    ancestors,
    create_entity,
    digest,
    locked,
    record,
    set_status,
    update_entity,
)
from .validators import validate_text

FORMAT = "astronexus-offices/1"
HEADERS = ("Piso", "Consultorio", "Descripción", "Activo")
SHEETS = ("Instrucciones", "Consultorios", "Pisos permitidos")
MAX_FILE = 5 * 1024 * 1024
MAX_UNCOMPRESSED = 25 * 1024 * 1024
MAX_ENTRIES = 100
MAX_ROWS = 5000
MAX_ERRORS = 100


@dataclass(frozen=True)
class ImportRow:
    number: int
    floor: str
    identifier: str
    description: str
    active: bool


def read_xlsx(path: Path) -> tuple[str, list[ImportRow]]:
    if path.suffix.lower() != ".xlsx" or path.stat().st_size > MAX_FILE:
        raise ValidationError("Se requiere .xlsx de hasta 5 MiB.")
    # Read once: hash and parser always consume identical bytes even if the path changes.
    with path.open("rb") as source:
        data = source.read(MAX_FILE + 1)
    if len(data) > MAX_FILE:
        raise ValidationError("El archivo excede el límite.")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entries = archive.infolist()
            names = [entry.filename for entry in entries]
            if (
                len(entries) > MAX_ENTRIES
                or len(set(names)) != len(names)
                or sum(e.file_size for e in entries) > MAX_UNCOMPRESSED
            ):
                raise ValidationError("El contenedor XLSX excede los límites.")
            for entry in entries:
                name = entry.filename.lower()
                if (
                    entry.flag_bits & 1
                    or any(
                        part in name
                        for part in ["vbaproject", "externallink", "embeddings/", "activex/"]
                    )
                    or ".." in Path(name).parts
                ):
                    raise ValidationError("Contenido de Excel no permitido.")
                content = archive.read(entry)
                if name.endswith((".xml", ".rels")):
                    root = ElementTree.fromstring(content)
                    if name.startswith("xl/worksheets/"):
                        xml_cells = [node for node in root.iter() if node.tag.endswith("}c")]
                        if len(xml_cells) > (MAX_ROWS + 1) * 8:
                            raise ValidationError("Demasiadas celdas en la hoja.")
                        for node in xml_cells:
                            reference = node.get("r", "")
                            letters = "".join(char for char in reference if char.isalpha())
                            digits = "".join(char for char in reference if char.isdigit())
                            if (
                                len(letters) != 1
                                or letters > "H"
                                or not digits
                                or int(digits) > MAX_ROWS + 1
                            ):
                                raise ValidationError("Dimensiones de hoja excesivas.")
                    if any(
                        node.get("TargetMode", "").lower() == "external" for node in root.iter()
                    ):
                        raise ValidationError("No se admiten relaciones externas.")
                    if b"macroEnabled" in content:
                        raise ValidationError("No se admiten macros.")
        workbook = load_workbook(
            io.BytesIO(data), read_only=False, data_only=False, keep_links=False
        )
        try:
            if (
                len(workbook.sheetnames) > 3
                or "Consultorios" not in workbook.sheetnames
                or set(workbook.sheetnames) - set(SHEETS)
            ):
                raise ValidationError("Hojas inesperadas o falta Consultorios.")
            for sheet in workbook:
                if (
                    sheet.sheet_state != "visible"
                    or sheet.max_row > MAX_ROWS + 1
                    or sheet.max_column > 8
                    or sheet.merged_cells.ranges
                ):
                    raise ValidationError(
                        "No se admiten hojas ocultas, combinaciones ni dimensiones excesivas."
                    )
                if any(item.hidden for item in sheet.row_dimensions.values()) or any(
                    item.hidden for item in sheet.column_dimensions.values()
                ):
                    raise ValidationError("No se admiten filas o columnas ocultas.")
                for row in sheet:
                    for cell in row:
                        if cell.data_type == "f" or (
                            isinstance(cell.value, str) and len(cell.value) > 1000
                        ):
                            raise ValidationError("Fórmula o celda excesiva.")
            sheet = workbook["Consultorios"]
            if sheet.max_column != 4 or tuple(cell.value for cell in sheet[1]) != HEADERS:
                raise ValidationError("Encabezados incompatibles; utilice la plantilla v1.")
            rows = []
            for number, cells in enumerate(sheet.iter_rows(min_row=2, max_col=4), 2):
                values = [cell.value for cell in cells]
                if all(value is None for value in values):
                    continue
                floor, identifier, description, active = values
                # Numeric identifiers are deliberately rejected, never guessed or padded.
                try:
                    floor = validate_text(floor, limit=32)
                    identifier = validate_text(identifier, limit=32)
                    description = validate_text(
                        "" if description is None else description, limit=500, required=False
                    )
                except ValidationError as exc:
                    raise ValidationError(f"Fila {number}: " + "; ".join(exc.messages)) from exc
                if active not in {"Sí", "No"}:
                    raise ValidationError(f"Fila {number}: Activo debe ser Sí o No.")
                rows.append(ImportRow(number, floor, identifier, description, active == "Sí"))
            # Normalize with the same database collation as the uniqueness guards.
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT upper(value) FROM unnest(%s::text[]) "
                    "WITH ORDINALITY AS t(value, position) ORDER BY position",
                    [[value for row in rows for value in (row.floor, row.identifier)]],
                )
                normalized = [value[0] for value in cursor.fetchall()]
            return hashlib.sha256(data).hexdigest(), [
                ImportRow(
                    row.number,
                    normalized[i * 2],
                    normalized[i * 2 + 1],
                    row.description,
                    row.active,
                )
                for i, row in enumerate(rows)
            ]
        finally:
            workbook.close()
    except (
        zipfile.BadZipFile,
        KeyError,
        ValueError,
        TypeError,
        ElementTree.ParseError,
        DefusedXmlException,
        InvalidFileException,
        NotImplementedError,
        RuntimeError,
        zlib.error,
    ) as exc:
        raise ValidationError("El archivo XLSX está corrupto o no es compatible.") from exc


def snapshot(building: Building) -> dict[str, Any]:
    return {
        "ancestors": [
            {"id": str(item.id), "active": item.is_active, "updated": item.updated_at.isoformat()}
            for item in ancestors(building)
        ],
        "floors": list(
            building.floors.order_by("id").values("id", "code", "is_active", "updated_at")
        ),
        "offices": [
            {**row, "description": digest(row["description"])}
            for row in building.offices.order_by("id").values(
                "id", "floor_id", "identifier", "description", "is_active", "updated_at"
            )
        ],
    }


def build_plan(
    building: Building, path: Path, *, clear_blank: bool = False
) -> tuple[dict[str, Any], list[ImportRow]]:
    plan: dict[str, Any] = {
        "format": FORMAT,
        "generated_at": datetime.now(UTC).isoformat(),
        "building_id": str(building.id),
        "clear_blank": clear_blank,
        "file_hash": "",
        "context_hash": digest(snapshot(building)),
        "rows": [],
        "warnings": [
            "Las filas ausentes se conservan sin cambios.",
            "Descripción vacía conserva el valor existente."
            if not clear_blank
            else "Se solicitó borrar las descripciones vacías.",
        ],
        "applicable": False,
    }
    try:
        file_hash, rows = read_xlsx(path)
    except (ValidationError, OSError) as exc:
        plan["errors"] = (
            exc.messages
            if isinstance(exc, ValidationError)
            else ["No fue posible leer el archivo."]
        )
        plan["counts"] = {"CREATE": 0, "UPDATE": 0, "UNCHANGED": 0, "ERROR": 1}
        plan["plan_hash"] = digest(
            {key: value for key, value in plan.items() if key != "generated_at"}
        )
        return plan, []
    plan["file_hash"] = file_hash
    floors = {floor.code: floor for floor in building.floors.all()}
    offices = {office.identifier: office for office in building.offices.all()}
    seen: set[str] = set()
    errors = 0
    for row in rows:
        floor, office = floors.get(row.floor), offices.get(row.identifier)
        entry: dict[str, Any] = {
            "row": row.number,
            "identifier": row.identifier,
            "floor": row.floor,
            "action": "UNCHANGED",
            "changes": {},
        }
        reason = ""
        if row.identifier in seen:
            reason = "Identificador duplicado en el archivo."
        elif floor is None:
            reason = "Piso inexistente en este edificio."
        elif office and office.floor_id != floor.id:
            reason = "El piso difiere: utilice move_office con UUID."
        elif office is None and (not effectively_active(building) or not floor.is_active):
            reason = "No se puede crear bajo un ancestro inactivo."
        if reason:
            entry.update(action="ERROR", error=reason)
            errors += 1
        elif office is None:
            entry["action"] = "CREATE"
        else:
            entry["office_id"] = str(office.id)
            if (row.description or clear_blank) and row.description != office.description:
                entry["changes"]["description"] = {
                    "before_hash": digest(office.description),
                    "after_hash": digest(row.description),
                }
            if row.active != office.is_active:
                entry["changes"]["is_active"] = {"before": office.is_active, "after": row.active}
            if entry["changes"]:
                entry["action"] = "UPDATE"
        seen.add(row.identifier)
        plan["rows"].append(entry)
        if errors >= MAX_ERRORS:
            plan["warnings"].append(
                "Se alcanzó el máximo de 100 errores; el archivo no es aplicable."
            )
            break
    plan["counts"] = {
        kind: sum(entry["action"] == kind for entry in plan["rows"])
        for kind in ["CREATE", "UPDATE", "UNCHANGED", "ERROR"]
    }
    plan["applicable"] = errors == 0
    plan["plan_hash"] = digest({key: value for key, value in plan.items() if key != "generated_at"})
    return plan, rows


def dry_run(building: Building, path: Path, *, clear_blank: bool = False) -> dict[str, Any]:
    with locked(building):
        return build_plan(building, path, clear_blank=clear_blank)[0]


def apply_import(
    building: Building,
    path: Path,
    reviewed: dict[str, Any],
    *,
    clear_blank: bool = False,
    context: LocalContext | AuthenticatedContext | None = None,
) -> dict[str, Any]:
    if isinstance(context, AuthenticatedContext):
        verify_context(context, "real_estate.import", building)
    with locked(building):
        plan, rows = build_plan(building, path, clear_blank=clear_blank)
        reviewed_hash = digest(
            {
                key: value
                for key, value in reviewed.items()
                if key not in {"generated_at", "plan_hash"}
            }
        )
        # JSON is a receipt, never an executable set of database values.
        if (
            reviewed_hash != reviewed.get("plan_hash")
            or not plan["applicable"]
            or any(
                plan[key] != reviewed.get(key)
                for key in [
                    "format",
                    "building_id",
                    "file_hash",
                    "context_hash",
                    "plan_hash",
                    "clear_blank",
                ]
            )
        ):
            raise ValidationError("Plan inválido o desactualizado; repita y revise el dry-run.")
        context = context or LocalContext()
        floors = {floor.code: floor for floor in building.floors.all()}
        offices = {office.identifier: office for office in building.offices.all()}
        for entry, row in zip(plan["rows"], rows, strict=True):
            if entry["action"] == "CREATE":
                create_entity(
                    "office",
                    context=context,
                    parent=floors[row.floor],
                    identifier=row.identifier,
                    description=row.description,
                    is_active=row.active,
                )
            elif entry["action"] == "UPDATE":
                office = offices[row.identifier]
                if "description" in entry["changes"]:
                    update_entity(office, context=context, description=row.description)
                if "is_active" in entry["changes"]:
                    set_status(office, row.active, context=context)
        record(
            building,
            "import.applied",
            context,
            file_hash=plan["file_hash"],
            plan_hash=plan["plan_hash"],
            created=plan["counts"]["CREATE"],
            updated=plan["counts"]["UPDATE"],
            unchanged=plan["counts"]["UNCHANGED"],
        )
        return {**plan, "applied": True, "correlation_id": str(context.correlation_id)}


def save_report(plan: dict[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(plan, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8"
    )
    lines = [
        "# Revisión de importación",
        "",
        f"Formato: {plan['format']}",
        f"Edificio: {plan['building_id']}",
        f"Aplicable: {plan['applicable']}",
        f"SHA-256: {plan['file_hash']}",
        f"Plan: {plan['plan_hash']}",
        "",
        str(plan["counts"]),
        "",
        *plan.get("warnings", []),
        *plan.get("errors", []),
    ]
    lines.extend(
        f"Fila {row['row']}: {row['action']} · {row['identifier']} · "
        f"{row.get('error', ', '.join(row['changes']))}"
        for row in plan["rows"]
    )
    path.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def style_sheet(sheet: Worksheet, widths: list[int]) -> None:
    sheet.sheet_view.showGridLines = False
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    assert sheet.sheet_properties.pageSetUpPr is not None
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.page_setup.orientation = "landscape"
    sheet.page_setup.paperSize = sheet.PAPERSIZE_A4
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    for row_number, row in enumerate(sheet, 1):
        for cell in row:
            cell.font = Font(name="Helvetica Neue", size=10, bold=cell.row == 1, color="172C3A")
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            if isinstance(cell.value, str):
                cell.data_type = "s"  # Literal text, including = + - @; never executable formulas.
                cell.number_format = "@"
            if cell.row == 1:
                cell.fill = PatternFill("solid", fgColor="F2F2F2")
        sheet.row_dimensions[row_number].height = 32 if row_number == 1 else 30
    for i, width in enumerate(widths, 1):
        sheet.column_dimensions[chr(64 + i)].width = width


def write_template(
    path: Path,
    floors: list[tuple[str, str]],
    *,
    rows: list[tuple[str, str, str, str]] | None = None,
) -> None:
    workbook = Workbook()
    instructions = workbook.active
    assert instructions is not None
    instructions.title = "Instrucciones"
    instructions.append(["Plantilla de consultorios · v1", "Reglas"])
    for values in [
        ("Formato", FORMAT),
        ("Alcance", "Administración local; no es un expediente clínico."),
        ("Piso y Consultorio", "Texto obligatorio; conserve ceros iniciales. No use fórmulas."),
        (
            "Descripción",
            "Máximo 500 caracteres. Vacío conserva el valor anterior "
            "salvo --clear-blank-description.",
        ),
        ("Activo", "Escriba Sí o No. El estado efectivo depende también de los ancestros."),
        ("Cambios de identidad", "Para renombrar o mover use los comandos explícitos con UUID."),
        ("Flujo", "Guarde, ejecute dry-run, revise el reporte y aplique con --plan y --confirm."),
        ("Ausencias", "Las filas ausentes no se borran ni se inactivan."),
        ("Datos", "No introduzca información clínica, pacientes ni profesionales."),
    ]:
        instructions.append(values)
    sheet = workbook.create_sheet("Consultorios")
    sheet.append(HEADERS)
    for row in rows or []:
        sheet.append(row)
    reference = workbook.create_sheet("Pisos permitidos")
    reference.append(["Código de piso", "Nombre de piso"])
    for floor in floors:
        reference.append(floor)
    for tab, widths in [(instructions, [30, 95]), (sheet, [14, 24, 70, 14]), (reference, [22, 42])]:
        style_sheet(tab, widths)
    path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(path)
    workbook.close()


def export_offices(
    path: Path, *, filters: dict[str, str] | None = None, compatible: bool = False
) -> int:
    offices = list(office_query(filters=filters))
    if compatible:
        building_ids = {office.building_id for office in offices}
        if len(building_ids) > 1 or not (filters or {}).get("building"):
            raise ValidationError("La exportación compatible requiere un solo edificio explícito.")
        floors = list(
            Floor.objects.filter(building_id=(filters or {})["building"]).values_list(
                "code", "name"
            )
        )
        write_template(
            path,
            floors,
            rows=[
                (
                    office.floor.code,
                    office.identifier,
                    office.description,
                    "Sí" if office.is_active else "No",
                )
                for office in offices
            ],
        )
    else:
        workbook = Workbook()
        sheet = workbook.active
        assert sheet is not None
        sheet.title = "Consulta"
        sheet.append(
            [
                "UUID",
                "Consultorio",
                "Descripción",
                "Piso",
                "Nombre de piso",
                "Edificio",
                "Activo individual",
                "Activo efectivo",
            ]
        )
        for office in offices:
            sheet.append(
                [
                    str(office.id),
                    office.identifier,
                    office.description,
                    office.floor.code,
                    office.floor.name,
                    office.building.code,
                    "Sí" if office.is_active else "No",
                    "Sí" if effectively_active(office) else "No",
                ]
            )
        style_sheet(sheet, [40, 24, 70, 14, 25, 22, 20, 20])
        path.parent.mkdir(parents=True, exist_ok=True)
        workbook.save(path)
        workbook.close()
    return len(offices)
