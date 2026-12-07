"""Versioned registry workbooks with bounded parsing and literal-text exports."""

import hashlib
import io
import re
import unicodedata
import zipfile
import zlib
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any
from uuid import UUID

from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException
from django.core.exceptions import ValidationError
from openpyxl import Workbook, load_workbook
from openpyxl.utils.exceptions import InvalidFileException
from openpyxl.worksheet.datavalidation import DataValidation

from apps.real_estate.excel import HEADERS as OFFICE_HEADERS
from apps.real_estate.excel import MAX_FILE, MAX_UNCOMPRESSED, style_sheet

FORMAT = "astronexus-registry/1"
MAX_SHEETS, MAX_COLUMNS, MAX_ROWS, MAX_TOTAL_ROWS, MAX_ENTRIES = 12, 12, 5000, 12000, 150


@dataclass(frozen=True)
class Sheet:
    title: str
    columns: tuple[tuple[str, str, bool], ...]

    @property
    def headers(self) -> tuple[str, ...]:
        return tuple(label for _, label, _ in self.columns)


SCHEMAS = {
    "offices": Sheet(
        "Consultorios",
        tuple(
            (key, label, key != "description")
            for key, label in zip(
                ("floor", "identifier", "description", "active"), OFFICE_HEADERS, strict=True
            )
        ),
    ),
    "persons": Sheet(
        "Personas",
        (
            ("reference", "Referencia de persona", True),
            ("first_name", "Nombre", True),
            ("last_name", "Apellidos", True),
            ("email", "Correo principal", False),
            ("primary_phone", "Teléfono principal", False),
            ("is_doctor", "Médico", True),
            ("is_owner", "Propietario informativo", True),
            ("primary_specialty", "Especialidad principal", False),
            ("is_active", "Activo", True),
        ),
    ),
    "legal_entities": Sheet(
        "Personas morales",
        (
            ("reference", "Referencia de entidad", True),
            ("legal_name", "Razón social", True),
            ("trade_name", "Nombre comercial", False),
            ("tax_identifier", "RFC", False),
            ("email", "Correo institucional", False),
            ("primary_phone", "Teléfono institucional", False),
            ("is_active", "Activo", True),
        ),
    ),
    "ownership": Sheet(
        "Titularidad",
        (
            ("reference", "Referencia de titularidad", True),
            ("building", "Torre (UUID)", True),
            ("office", "Consultorio", True),
            ("owner_type", "Tipo de titular", True),
            ("owner", "Referencia de titular", True),
            ("starts_at", "Inicio", True),
            ("ends_at", "Fin", False),
            ("percentage", "Porcentaje", False),
            ("administrative_reference", "Referencia administrativa", False),
        ),
    ),
    "representatives": Sheet(
        "Representantes",
        (
            ("reference", "Referencia de representación", True),
            ("legal_entity", "Referencia de entidad", True),
            ("person", "Referencia de persona", True),
            ("starts_at", "Inicio", True),
            ("ends_at", "Fin", False),
            ("scope_kind", "Ámbito", True),
            ("administrative_reference", "Referencia administrativa", False),
        ),
    ),
    "occupants": Sheet(
        "Ocupantes",
        (
            ("reference", "Referencia de ocupación", True),
            ("person", "Referencia de persona", True),
            ("building", "Torre (UUID)", True),
            ("office", "Consultorio", True),
            ("occupancy_type", "Tipo de ocupación", True),
            ("starts_at", "Inicio", True),
            ("ends_at", "Fin", False),
            ("administrative_reference", "Referencia administrativa", False),
        ),
    ),
    "powers": Sheet(
        "Facultades",
        (("representation", "Referencia de representación", True), ("power", "Facultad", True)),
    ),
    "scope": Sheet(
        "Consultorios representados",
        (
            ("representation", "Referencia de representación", True),
            ("building", "Torre (UUID)", True),
            ("office", "Consultorio", True),
        ),
    ),
    "specialties": Sheet(
        "Especialidades adicionales",
        (("person", "Referencia de persona", True), ("specialty", "Especialidad", True)),
    ),
}
MODE_SHEETS = {
    "persons": ("persons", "specialties"),
    "legal_entities": ("legal_entities",),
    "ownership": ("ownership",),
    "representatives": ("representatives", "powers", "scope"),
    "occupants": ("occupants",),
    "integral": (
        "offices",
        "persons",
        "legal_entities",
        "ownership",
        "representatives",
        "powers",
        "scope",
        "occupants",
        "specialties",
    ),
}
LABELS = {
    "offices": "Consultorios",
    "persons": "Personas",
    "legal_entities": "Personas morales",
    "ownership": "Titularidad",
    "representatives": "Representantes",
    "occupants": "Ocupantes",
    "integral": "Importación integral",
}
FILENAMES = {
    "offices": "consultorios",
    "persons": "personas",
    "legal_entities": "personas-morales",
    "ownership": "titularidad",
    "representatives": "representantes",
    "occupants": "ocupantes",
    "integral": "importacion-integral",
}
CHOICES = {
    "active": ("Sí", "No"),
    "is_active": ("Sí", "No"),
    "is_doctor": ("Sí", "No"),
    "is_owner": ("Sí", "No"),
    "owner_type": ("PERSON", "LEGAL_ENTITY"),
    "scope_kind": ("ALL", "SELECTED"),
    "occupancy_type": ("OWNER_OCCUPANT", "TENANT", "AUTHORIZED_OCCUPANT"),
    "power": ("VIEW_OWNERSHIP_RELATIONSHIPS", "VIEW_REPRESENTED_OFFICES"),
}


def filename(mode: str) -> str:
    return f"AstroNexus-CMC-{FILENAMES[mode]}-v1.xlsx"


def write_workbook(
    mode: str,
    institution_id: UUID,
    *,
    building_id: UUID | None = None,
    catalogs: list[tuple[str, str, str, str]] | None = None,
    rows: dict[str, list[dict[str, Any]]] | None = None,
) -> bytes:
    if mode not in MODE_SHEETS:
        raise ValidationError("Seleccione una modalidad de padrón válida.")
    workbook = Workbook()
    instructions = workbook.active
    assert instructions is not None
    instructions.title = "Instrucciones"
    instructions.append(("Importación de padrón · v1", "Instrucciones"))
    instructions.append(("Formato", FORMAT))
    instructions.append(("Modalidad", mode))
    instructions.append(("Institución", str(institution_id)))
    instructions.append(("Torre", str(building_id) if building_id else ""))
    rules = [
        ("Objetivo", LABELS[mode] + ". Datos administrativos; no introducir datos clínicos."),
        (
            "Flujo",
            "Cargue en el portal, simule, revise diferencias y confirme. La aplicación es atómica.",
        ),
        (
            "Identidad",
            "Referencias estables de 1–40 letras ASCII, números, guion, punto o guion bajo."
            " No se infieren coincidencias por nombre o correo.",
        ),
        (
            "Fechas",
            "Texto ISO 8601 con zona: 2026-12-06T12:00:00-06:00. Inicio incluido; fin "
            "excluido. Vacío en Fin conserva el existente.",
        ),
        (
            "Opcionales",
            "Vacío conserva datos existentes. Un porcentaje vacío es desconocido; nunca se "
            "reparte automáticamente.",
        ),
        (
            "Actualización",
            "La referencia identifica la misma fila. Cambiar titular, consultorio, periodo,"
            " facultades o porcentaje existente requiere edición administrativa explícita.",
        ),
        (
            "Ausencias",
            "Ninguna fila ausente se elimina, inactiva o revoca. Especialidades adicionales"
            " se agregan sin quitar las anteriores.",
        ),
        (
            "Cuentas",
            "No se crean cuentas, contraseñas, roles ni invitaciones. El correo del padrón "
            "no modifica autenticación.",
        ),
        (
            "Representación",
            "ALL significa consultorios propios de la entidad; SELECTED requiere filas en "
            "Consultorios representados. Facultades es obligatoria.",
        ),
        (
            "Catálogos",
            "Use UUID de torre y referencias exactas. Los nombres son etiquetas; nunca se "
            "utilizan para fusionar personas.",
        ),
        (
            "Límites",
            "XLSX hasta 5 MiB; 5000 filas por hoja y 12000 en total. Sin fórmulas, macros, "
            "hojas ocultas o celdas combinadas.",
        ),
        (
            "Contactos",
            "Solo contacto principal. Contactos adicionales de cuentas se administran en el"
            " perfil, con las reglas de identidad vigentes.",
        ),
        (
            "RFC",
            "Opcional: se valida únicamente formato de persona moral; no certifica su "
            "autenticidad.",
        ),
    ]
    for rule in rules:
        instructions.append(rule)
    for key in MODE_SHEETS[mode]:
        schema = SCHEMAS[key]
        instructions.append(
            (
                schema.title + " · obligatorios",
                "; ".join(label for _, label, required in schema.columns if required),
            )
        )
        instructions.append(
            (
                schema.title + " · opcionales",
                "; ".join(label for _, label, required in schema.columns if not required)
                or "Ninguno",
            )
        )
        sheet = workbook.create_sheet(schema.title)
        sheet.append(schema.headers)
        for row in (rows or {}).get(key, []):
            sheet.append([row.get(field, "") for field, _, _ in schema.columns])
        style_sheet(
            sheet,
            [
                30
                if field
                not in {"first_name", "last_name", "legal_name", "trade_name", "description"}
                else 42
                for field, _, _ in schema.columns
            ],
        )
        for index, (field, _, _) in enumerate(schema.columns, 1):
            letter = chr(64 + index)
            sheet.column_dimensions[letter].number_format = "@"
            if field in CHOICES:
                validation = DataValidation(
                    type="list", formula1='"' + ",".join(CHOICES[field]) + '"', allow_blank=False
                )
                validation.errorTitle, validation.error = (
                    "Valor no permitido",
                    "Seleccione un valor de la lista.",
                )
                validation.showErrorMessage = True
                sheet.add_data_validation(validation)
                validation.add(f"{letter}2:{letter}{MAX_ROWS + 1}")
    catalog = workbook.create_sheet("Catálogos")
    catalog.append(("Catálogo", "Referencia", "Etiqueta", "Contexto"))
    for key, values in CHOICES.items():
        for value in values:
            catalog.append((key, value, value, "Valor permitido"))
    for catalog_row in catalogs or []:
        catalog.append(catalog_row)
    style_sheet(instructions, [38, 105])
    for row_number in range(2, instructions.max_row + 1):
        instructions.row_dimensions[row_number].height = 48
    style_sheet(catalog, [25, 42, 45, 42])
    output = io.BytesIO()
    workbook.save(output)
    workbook.close()
    return output.getvalue()


def safe_workbook(data: bytes) -> Workbook:
    if len(data) > MAX_FILE:
        raise ValidationError("Se requiere un archivo XLSX de hasta 5 MiB.")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entries = archive.infolist()
            names = [entry.filename for entry in entries]
            if (
                len(entries) > MAX_ENTRIES
                or len(set(names)) != len(names)
                or sum(entry.file_size for entry in entries) > MAX_UNCOMPRESSED
            ):
                raise ValidationError("El contenedor XLSX excede los límites.")
            total_cells = 0
            for entry in entries:
                name = entry.filename.lower()
                if (
                    entry.flag_bits & 1
                    or PurePosixPath(name).is_absolute()
                    or ".." in PurePosixPath(name).parts
                    or "\\" in name
                    or ":" in name
                    or any(
                        value in name
                        for value in ("vbaproject", "externallink", "embeddings/", "activex/")
                    )
                ):
                    raise ValidationError("Contenido de Excel no permitido.")
                content = archive.read(entry)
                if not name.endswith((".xml", ".rels")):
                    continue
                root = ElementTree.fromstring(content)
                if b"macroEnabled" in content or any(
                    node.get("TargetMode", "").lower() == "external" for node in root.iter()
                ):
                    raise ValidationError("No se admiten macros ni relaciones externas.")
                if name.startswith("xl/worksheets/") and not name.endswith(".rels"):
                    for node in root.iter():
                        if node.tag.endswith("}c"):
                            total_cells += 1
                            match = re.fullmatch(r"([A-L])([1-9][0-9]{0,3})", node.get("r", ""))
                            if not match or int(match[2]) > MAX_ROWS + 1:
                                raise ValidationError("Dimensiones de hoja excesivas.")
            if total_cells > (MAX_TOTAL_ROWS + MAX_SHEETS) * MAX_COLUMNS:
                raise ValidationError("Demasiadas celdas en el libro.")
        workbook = load_workbook(
            io.BytesIO(data), read_only=False, data_only=False, keep_links=False
        )
        try:
            if len(workbook.sheetnames) > MAX_SHEETS:
                raise ValidationError("Demasiadas hojas.")
            total_rows = 0
            for sheet in workbook:
                total_rows += sheet.max_row
                if (
                    sheet.sheet_state != "visible"
                    or sheet.max_column > MAX_COLUMNS
                    or sheet.max_row > MAX_ROWS + 1
                    or sheet.merged_cells.ranges
                    or any(item.hidden for item in sheet.row_dimensions.values())
                    or any(item.hidden for item in sheet.column_dimensions.values())
                ):
                    raise ValidationError(
                        "No se admiten contenido oculto, combinaciones ni dimensiones excesivas."
                    )
                for row in sheet:
                    for cell in row:
                        if cell.data_type == "f" or (
                            isinstance(cell.value, str)
                            and (
                                len(cell.value) > 1000
                                or any(
                                    unicodedata.category(char) in {"Cc", "Cf"}
                                    for char in cell.value
                                )
                            )
                        ):
                            raise ValidationError(
                                "No se admiten fórmulas, controles ni celdas excesivas."
                            )
                for validation in sheet.data_validations.dataValidation:
                    if (
                        validation.type != "list"
                        or validation.formula2
                        or not re.fullmatch(
                            r'"[A-Za-zÁÉÍÓÚÑáéíóúñ0-9_, .-]{1,240}"', validation.formula1 or ""
                        )
                    ):
                        raise ValidationError(
                            "La validación de Excel contiene una fórmula no permitida."
                        )
            if total_rows > MAX_TOTAL_ROWS + MAX_SHEETS:
                raise ValidationError("Demasiadas filas en el libro.")
            return workbook
        except Exception:
            workbook.close()
            raise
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


def read_workbook(
    data: bytes, mode: str, institution_id: UUID, building_id: UUID | None
) -> tuple[str, dict[str, list[dict[str, Any]]]]:
    if mode not in MODE_SHEETS:
        raise ValidationError("Modalidad de importación desconocida.")
    workbook = safe_workbook(data)
    try:
        expected = {
            "Instrucciones",
            "Catálogos",
            *(SCHEMAS[key].title for key in MODE_SHEETS[mode]),
        }
        if set(workbook.sheetnames) != expected:
            raise ValidationError(
                "Las hojas no corresponden a la plantilla y modalidad seleccionadas."
            )
        instructions = workbook["Instrucciones"]
        context = [instructions.cell(row, 2).value for row in range(2, 6)]
        if context != [
            FORMAT,
            mode,
            str(institution_id),
            str(building_id) if building_id else None,
        ]:
            raise ValidationError(
                "Versión, modalidad, institución o torre no coinciden con el contexto autorizado."
            )
        result: dict[str, list[dict[str, Any]]] = {}
        for key in MODE_SHEETS[mode]:
            schema, sheet = SCHEMAS[key], workbook[SCHEMAS[key].title]
            if (
                sheet.max_column != len(schema.columns)
                or tuple(cell.value for cell in sheet[1]) != schema.headers
            ):
                raise ValidationError("Encabezados incompatibles; descargue la plantilla v1.")
            result[key] = []
            for number, cells in enumerate(
                sheet.iter_rows(min_row=2, max_col=len(schema.columns)), 2
            ):
                if all(cell.value is None for cell in cells):
                    continue
                result[key].append(
                    {
                        "row": number,
                        **{
                            field: cell.value
                            for (field, _, _), cell in zip(schema.columns, cells, strict=True)
                        },
                    }
                )
        return hashlib.sha256(data).hexdigest(), result
    finally:
        workbook.close()
