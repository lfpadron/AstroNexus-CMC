"""Disposable bounded parser. No conversion, formula execution, network, OCR or logging."""

import contextlib
import io
import json
import re
import sys
import zipfile
from pathlib import PurePosixPath
from typing import Any

from defusedxml.ElementTree import fromstring
from django.core.exceptions import ValidationError
from pypdf import PdfReader

from apps.tickets.file_validation import pdf_bytes

MAX_TEXT = 100_000
SAFE_FUNCTIONS = {
    "SUM",
    "AVERAGE",
    "MIN",
    "MAX",
    "ROUND",
    "ROUNDUP",
    "ROUNDDOWN",
    "IF",
    "IFERROR",
    "COUNT",
    "COUNTA",
    "COUNTIF",
    "COUNTIFS",
    "SUMIF",
    "SUMIFS",
    "ABS",
    "SUBTOTAL",
    "DATE",
    "YEAR",
    "MONTH",
    "DAY",
    "AND",
    "OR",
    "NOT",
    "VLOOKUP",
    "HLOOKUP",
    "INDEX",
    "MATCH",
    "NPV",
    "IRR",
    "PMT",
    "PV",
    "FV",
    "RATE",
    "NPER",
    "MEDIAN",
    "MOD",
}
FORBIDDEN_PARTS = (
    "vbaproject",
    "macrosheet",
    "dialogsheet",
    "externallink",
    "connection",
    "querytable",
    "activex",
    "embedding",
    "oleobject",
    "customui",
    "webextension",
    "macroenabled",
)


def validate_xlsx(content: bytes) -> None:
    if not content.startswith(b"PK\x03\x04"):
        raise ValidationError("INVALID_XLSX")
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        entries = archive.infolist()
        names = [entry.filename for entry in entries]
        if (
            not 1 <= len(entries) <= 2500
            or len(set(names)) != len(names)
            or not {"[Content_Types].xml", "xl/workbook.xml"} <= set(names)
        ):
            raise ValidationError("XLSX_PACKAGE_LIMIT")
        total, nodes = 0, 0
        for entry in entries:
            name = entry.filename.lower()
            path = PurePosixPath(name)
            total += entry.file_size
            if (
                path.is_absolute()
                or ".." in path.parts
                or "\\" in name
                or any(ord(c) < 32 for c in name)
                or entry.flag_bits & 1
                or entry.file_size > 30 * 1024 * 1024
                or total > 100 * 1024 * 1024
                or entry.file_size > max(1, entry.compress_size) * 200
            ):
                raise ValidationError("XLSX_PACKAGE_LIMIT")
            if any(part in name for part in FORBIDDEN_PARTS):
                raise ValidationError("XLSX_ACTIVE_CONTENT")
            if not name.endswith((".xml", ".rels")):
                if not name.endswith((".png", ".jpg", ".jpeg")) or not name.startswith("xl/media/"):
                    raise ValidationError("XLSX_UNSUPPORTED_PART")
                continue
            root = fromstring(archive.read(entry))
            for node in root.iter():
                nodes += 1
                if nodes > 500_000:
                    raise ValidationError("XLSX_COMPLEXITY_LIMIT")
                tag = node.tag.rsplit("}", 1)[-1]
                if tag in {"Relationship", "Override", "Default"}:
                    values = " ".join(node.attrib.values()).lower()
                    if (
                        node.attrib.get("TargetMode", "").lower() == "external"
                        or any(part in values for part in FORBIDDEN_PARTS)
                        or "://" in node.attrib.get("Target", "")
                    ):
                        raise ValidationError("XLSX_EXTERNAL_OR_ACTIVE")
                if tag in {
                    "externalReferences",
                    "externalReference",
                    "oleObjects",
                    "legacyDrawing",
                    "controls",
                }:
                    raise ValidationError("XLSX_ACTIVE_CONTENT")
                if tag == "row" and int(node.attrib.get("r", "0")) > 10000:
                    raise ValidationError("XLSX_ROW_LIMIT")
                if tag == "c":
                    coordinate = re.fullmatch(
                        r"([A-Z]{1,3})([1-9][0-9]{0,6})", node.attrib.get("r", "")
                    )
                    if coordinate is None:
                        raise ValidationError("XLSX_CELL_REFERENCE")
                    column = 0
                    for letter in coordinate[1]:
                        column = column * 26 + ord(letter) - ord("A") + 1
                    if column > 200 or int(coordinate[2]) > 10000:
                        raise ValidationError("XLSX_CELL_LIMIT")
                if tag in {"f", "definedName"}:
                    formula = node.text or ""
                    functions = set(re.findall(r"([A-Za-z_][A-Za-z_0-9.]*)\s*\(", formula.upper()))
                    if (
                        len(formula) > 8192
                        or functions - SAFE_FUNCTIONS
                        or any(
                            symbol in formula for symbol in ("|", "[", "]", "\\", "http:", "https:")
                        )
                    ):
                        raise ValidationError("XLSX_UNSAFE_FORMULA")


def parse(content: bytes, kind: str, extract: bool) -> dict[str, Any]:
    if kind == "XLSX":
        validate_xlsx(content)
        return {
            "valid": True,
            "diagnostic": "STRUCTURE_VALID",
            "text": "",
            "extraction": "DISABLED",
        }
    if kind != "PDF":
        raise ValidationError("UNSUPPORTED_FORMAT")
    # Existing strict structural validator is shared with F2. Its rewrite is discarded:
    # an institutional document is retained and delivered as the exact original bytes.
    pdf_bytes(content)
    result: dict[str, Any] = {
        "valid": True,
        "diagnostic": "STRUCTURE_VALID",
        "text": "",
        "extraction": "DISABLED",
    }
    if extract:
        try:
            reader = PdfReader(io.BytesIO(content), strict=True)
            chunks, remaining = [], MAX_TEXT
            for page in reader.pages:
                piece = (page.extract_text() or "")[:remaining]
                chunks.append(piece)
                remaining -= len(piece)
                if remaining <= 0:
                    break
            result["text"] = "\n".join(chunks)[:MAX_TEXT]
            result["extraction"] = "EXTRACTED" if result["text"].strip() else "NO_TEXT"
        except Exception:
            # Extraction failure does not invalidate a structurally accepted, scanned file.
            result["extraction"] = "FAILED"
    return result


def main() -> None:
    content = sys.stdin.buffer.read(25 * 1024 * 1024 + 1)
    if not content or len(content) > 25 * 1024 * 1024:
        result: dict[str, Any] = {"valid": False, "diagnostic": "SIZE_NOT_SUPPORTED"}
    else:
        try:
            with (
                contextlib.redirect_stdout(io.StringIO()),
                contextlib.redirect_stderr(io.StringIO()),
            ):
                result = parse(content, sys.argv[1], sys.argv[2] == "1")
        except Exception:
            result = {"valid": False, "diagnostic": "INVALID_OR_ACTIVE_STRUCTURE"}
    sys.stdout.write(json.dumps(result, ensure_ascii=True))


if __name__ == "__main__":
    main()
