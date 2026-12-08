import io
import zipfile
from copy import deepcopy
from datetime import date, timedelta

import pytest
from apps.documents import file_worker
from apps.documents.parsing import parse_file
from apps.documents.validation import (
    DEFAULT_POLICY,
    audience_shape,
    draft_data,
    instant,
    period_data,
    policy_data,
)
from django.core.exceptions import ValidationError
from django.utils import timezone
from openpyxl import Workbook

from tests.document_helpers import payload, pdf_content
from tests.test_ticket_attachments import synthetic_pdf


@pytest.mark.parametrize(
    "case",
    [
        "unknown",
        "missing",
        "empty_formats",
        "duplicate",
        "format",
        "role",
        "technical",
        "dimension",
        "modality",
        "size_small",
        "size_big",
        "size_bool",
        "bool",
        "separation",
        "ack_tracking",
        "description",
    ],
)
def test_F3_SCHEMA_001_closed_category_policy(case):
    value = deepcopy(DEFAULT_POLICY)
    if case == "unknown":
        value["actor_id"] = "untrusted"
    elif case == "missing":
        value.pop("formats")
    elif case == "empty_formats":
        value["formats"] = []
    elif case == "duplicate":
        value["formats"] = ["PDF", "PDF"]
    elif case == "format":
        value["formats"] = ["DOCM"]
    elif case == "role":
        value["publish_roles"] = ["UNKNOWN"]
    elif case == "technical":
        value["publish_roles"] = ["SYSTEM_ADMIN"]
    elif case == "dimension":
        value["audience_dimensions"] = ["email"]
    elif case == "modality":
        value["modality"] = "UNKNOWN"
    elif case.startswith("size"):
        value["max_file_bytes"] = {"size_small": 1023, "size_big": 26214401, "size_bool": True}[
            case
        ]
    elif case == "bool":
        value["text_search"] = "true"
    elif case == "separation":
        value["approval_required"] = False
    elif case == "ack_tracking":
        value["tracking_allowed"] = False
    elif case == "description":
        value["description"] = "\0"
    with pytest.raises(ValidationError):
        policy_data(value)


@pytest.mark.parametrize(
    "kind,start,end,valid",
    [
        ("MONTH", "2024-02-01", "2024-02-29", True),
        ("MONTH", "2026-11-01", "2026-11-30", True),
        ("MONTH", "2026-11-02", "2026-11-30", False),
        ("MONTH", "2026-11-01", "2026-12-01", False),
        ("QUARTER", "2026-10-01", "2026-12-31", True),
        ("QUARTER", "2026-11-01", "2027-01-31", False),
        ("YEAR", "2026-01-01", "2026-12-31", True),
        ("YEAR", "2026-01-01", "2027-12-31", False),
        ("RANGE", "2026-01-03", "2026-01-03", True),
        ("RANGE", "2026-01-04", "2026-01-03", False),
        ("UNKNOWN", "2026-01-01", "2026-02-01", False),
    ],
)
def test_F3_SCHEMA_002_periods_not_publication_dates(kind, start, end, valid):
    if valid:
        period_data(kind, date.fromisoformat(start), date.fromisoformat(end), "PERIODIC")
    else:
        with pytest.raises(ValidationError):
            period_data(kind, date.fromisoformat(start), date.fromisoformat(end), "PERIODIC")


@pytest.mark.parametrize(
    "value",
    [
        [],
        [{}],
        [{"institution": False}],
        [{"roles": []}],
        [{"roles": ["SYSTEM_ADMIN"]}],
        [{"roles": ["UNKNOWN"]}],
        [{"relationships": ["OWNER", "OWNER"]}],
        [{"relationships": ["STAFF"]}],
        [{"offices": ["invalid"]}],
        [{"all": True}],
        [{"floors": "any"}],
    ],
)
def test_F3_SCHEMA_003_no_default_audience_widening(value):
    with pytest.raises(ValidationError):
        audience_shape(value, DEFAULT_POLICY)


@pytest.mark.parametrize(
    "case",
    [
        "extra",
        "title",
        "ack_track",
        "boolean",
        "date",
        "naive",
        "past_end",
        "reversed",
        "file",
        "duplicate",
        "too_many",
    ],
)
def test_F3_SCHEMA_004_closed_revision_data(case):
    value = payload()
    if case == "extra":
        value["scan_result"] = "CLEAN"
    elif case == "title":
        value["title"] = " "
    elif case == "ack_track":
        value["track"] = False
    elif case == "boolean":
        value["track"] = "true"
    elif case == "date":
        value["document_date"] = "2026-02-31"
    elif case == "naive":
        value["valid_from"] = "2026-12-07T12:00:00"
    elif case == "past_end":
        value["valid_until"] = (timezone.now() - timedelta(days=1)).isoformat()
    elif case == "reversed":
        value["valid_from"] = (timezone.now() + timedelta(days=3)).isoformat()
        value["valid_until"] = (timezone.now() + timedelta(days=2)).isoformat()
    elif case == "file":
        value["file_ids"] = ["invalid"]
    elif case == "duplicate":
        value["file_ids"] = ["11111111-1111-1111-1111-111111111111"] * 2
    else:
        value["file_ids"] = ["11111111-1111-1111-1111-111111111111"] * 6
    with pytest.raises(ValidationError):
        draft_data(value, DEFAULT_POLICY)


def xlsx_bytes(formula="=SUM(A2:A3)"):
    workbook = Workbook()
    item = workbook.active
    item.append(["Importes sintéticos"])
    item.append([10])
    item.append([20])
    item.append([formula])
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()


@pytest.mark.parametrize(
    "formula,valid",
    [
        ("=SUM(A2:A3)", True),
        ("=ROUND(A2*1.16,2)", True),
        ("=IF(A2>0,A3,0)", True),
        ('=WEBSERVICE("https://example.test")', False),
        ('=HYPERLINK("https://example.test","x")', False),
        ("='[external.xlsx]Sheet1'!A1", False),
        ("=cmd|'synthetic'!A0", False),
    ],
)
def test_F3_FILE_001_financial_formulas_are_inspected_not_executed(formula, valid):
    content = xlsx_bytes(formula)
    if valid:
        file_worker.validate_xlsx(content)
    else:
        with pytest.raises(ValidationError):
            file_worker.validate_xlsx(content)


@pytest.mark.parametrize("case", ["macro", "external", "traversal", "duplicate", "binary", "rows"])
def test_F3_FILE_002_xlsx_package_attack_boundaries(case):
    output = io.BytesIO()
    with (
        zipfile.ZipFile(io.BytesIO(xlsx_bytes())) as source,
        zipfile.ZipFile(output, "w") as target,
    ):
        for entry in source.infolist():
            data = source.read(entry)
            if case == "external" and entry.filename == "_rels/.rels":
                data = data.replace(b"<Relationship ", b'<Relationship TargetMode="External" ', 1)
            if case == "rows" and entry.filename == "xl/worksheets/sheet1.xml":
                data = data.replace(b'<row r="2"', b'<row r="10001"')
            target.writestr(entry, data)
        if case in {"macro", "traversal", "duplicate", "binary"}:
            target.writestr(
                {
                    "macro": "xl/vbaProject.bin",
                    "traversal": "../outside.xml",
                    "duplicate": "xl/workbook.xml",
                    "binary": "xl/unrecognized.bin",
                }[case],
                b"synthetic",
            )
    with pytest.raises(ValidationError):
        file_worker.validate_xlsx(output.getvalue())


@pytest.mark.parametrize("case", ["clean", "active", "encrypted", "trailing", "empty", "xlsx"])
def test_F3_FILE_003_bounded_worker_original_integrity(case):
    content = (
        xlsx_bytes()
        if case == "xlsx"
        else b""
        if case == "empty"
        else synthetic_pdf(active=case == "active", encrypted=case == "encrypted")
    )
    if case == "trailing":
        content += b"trailing"
    result = parse_file(content, "XLSX" if case == "xlsx" else "PDF", extract=True)
    assert result["valid"] is (case in {"clean", "xlsx"})
    if case == "clean":
        assert result["extraction"] == "NO_TEXT"


def test_F3_SCHEMA_005_valid_defaults_and_optional_periods():
    assert policy_data(deepcopy(DEFAULT_POLICY))["formats"] == ["PDF"]
    period_data("", None, None, "INDIVIDUAL")
    with pytest.raises(ValidationError):
        period_data("", None, None, "PERIODIC")
    assert instant(None) is None
    with pytest.raises(ValidationError):
        instant(7)
    assert draft_data(payload(), DEFAULT_POLICY)["title"]
    result = file_worker.parse(pdf_content(), "PDF", False)
    assert result["extraction"] == "DISABLED"
