import zipfile
from pathlib import Path
from typing import Any

import pytest
from apps.real_estate.excel import MAX_FILE, read_xlsx, write_template
from django.core.exceptions import ValidationError
from openpyxl import load_workbook

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    "attack",
    [
        "formula",
        "headers",
        "numeric_id",
        "numeric_floor",
        "numeric_description_zero",
        "empty_id",
        "active",
        "control",
        "long",
        "hidden_row",
        "hidden_column",
        "hidden_sheet",
        "merge",
        "extra_column",
        "extra_sheet",
        "row_limit",
        "macro",
        "external",
        "dtd",
        "duplicate_zip",
        "zip_entries",
        "corrupt",
        "format",
        "file_limit",
    ],
)
def test_XLS_005_014_reject_unsafe_files(tmp_path: Path, attack: str) -> None:
    path = tmp_path / "input.xlsx"
    write_template(path, [("PB", "PB")], rows=[("PB", "001", "Texto", "Sí")])
    if attack in {"macro", "external", "dtd", "duplicate_zip", "zip_entries"}:
        with zipfile.ZipFile(path) as original:
            entries = {name: original.read(name) for name in original.namelist()}
        with zipfile.ZipFile(path, "w") as archive:
            for name, data in entries.items():
                archive.writestr(name, data)
            if attack == "macro":
                archive.writestr("xl/vbaProject.bin", b"synthetic")
            elif attack == "external":
                archive.writestr(
                    "xl/evil.rels",
                    '<Relationships><Relationship TargetMode="External" Target="https://example.invalid/"/></Relationships>',
                )
            elif attack == "dtd":
                archive.writestr("evil.xml", '<!DOCTYPE x [<!ENTITY test "unsafe">]><x>&test;</x>')
            elif attack == "duplicate_zip":
                with pytest.warns(UserWarning):
                    archive.writestr("xl/workbook.xml", entries["xl/workbook.xml"])
            else:
                for i in range(101):
                    archive.writestr(f"entry{i}", "")
    elif attack == "corrupt":
        path.write_bytes(b"invalid")
    elif attack == "format":
        path = path.rename(path.with_suffix(".xlsm"))
    elif attack == "file_limit":
        path.write_bytes(b"0" * (MAX_FILE + 1))
    else:
        workbook = load_workbook(path)
        sheet = workbook["Consultorios"]
        values: dict[str, tuple[str, Any]] = {
            "formula": ("C2", "=1+1"),
            "headers": ("B1", "Unknown"),
            "numeric_id": ("B2", 1),
            "numeric_floor": ("A2", 1),
            "numeric_description_zero": ("C2", 0),
            "empty_id": ("B2", ""),
            "active": ("D2", "Yes"),
            "control": ("B2", "A\u200bB"),
            "long": ("C2", "x" * 1001),
            "extra_column": ("E2", "extra"),
            "row_limit": ("A5002", "PB"),
        }
        if attack in values:
            cell, value = values[attack]
            sheet[cell] = value
        elif attack == "hidden_row":
            sheet.row_dimensions[2].hidden = True
        elif attack == "hidden_column":
            sheet.column_dimensions["B"].hidden = True
        elif attack == "hidden_sheet":
            sheet.sheet_state = "hidden"
        elif attack == "merge":
            sheet.merge_cells("B2:C2")
        elif attack == "extra_sheet":
            workbook.create_sheet("Unknown")
        workbook.save(path)
        workbook.close()
    with pytest.raises(ValidationError):
        read_xlsx(path)


def test_XLS_literal_text_and_leading_zero(tmp_path: Path) -> None:
    path = tmp_path / "literal.xlsx"
    write_template(
        path, [("PB", "PB")], rows=[("PB", "001", '=HYPERLINK("https://example.invalid")', "Sí")]
    )
    _, rows = read_xlsx(path)
    assert rows[0].identifier == "001" and rows[0].description.startswith("=")
    workbook = load_workbook(path)
    assert workbook["Consultorios"]["C2"].data_type == "s"
    workbook.close()
