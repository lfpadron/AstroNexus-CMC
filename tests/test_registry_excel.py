"""Registry interoperability, hostile workbook rejection, and full transaction rollback."""

import io
import json
from datetime import timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from apps.audit.models import AuditEvent
from apps.core.models import User
from apps.identity.models import PersonProfile
from apps.real_estate.models import Office
from apps.real_estate_relationships import exports, imports, services, workbooks
from apps.real_estate_relationships.models import PersonRecord, RegistryImportReview
from cryptography.fernet import Fernet
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone
from openpyxl import load_workbook

from tests.identity_helpers import context_for
from tests.test_identity_directory import administrator, invite
from tests.test_identity_real_estate import building_for


@pytest.fixture(autouse=True)
def private_capture(settings: Any, tmp_path: Path) -> None:
    settings.IDENTITY_ENCRYPTION_KEYS = Fernet.generate_key().decode("ascii")
    settings.IDENTITY_PRIVATE_ROOT = tmp_path / "private"


def person_row(reference: str = "P-001") -> dict[str, Any]:
    return {
        "reference": reference,
        "first_name": "Persona",
        "last_name": "Sintética",
        "email": "",
        "primary_phone": "",
        "is_doctor": "No",
        "is_owner": "Sí",
        "primary_specialty": "",
        "is_active": "Sí",
    }


@pytest.mark.parametrize("mode", list(workbooks.MODE_SHEETS))
def test_XLSTPL_001_empty_templates_context_and_literal_headers(mode: str) -> None:
    institution_id, building_id = uuid4(), uuid4()
    data = workbooks.write_workbook(mode, institution_id, building_id=building_id)
    _, rows = workbooks.read_workbook(data, mode, institution_id, building_id)
    assert all(not values for values in rows.values())
    workbook = load_workbook(io.BytesIO(data))
    for key in workbooks.MODE_SHEETS[mode]:
        sheet = workbook[workbooks.SCHEMAS[key].title]
        assert sheet.freeze_panes == "A2" and sheet.auto_filter.ref
        assert sheet.max_row == 1
        assert all(cell.data_type != "f" for row in sheet for cell in row)
    with pytest.raises(ValidationError):
        workbooks.read_workbook(data, mode, uuid4(), building_id)
    workbook.close()


@pytest.mark.parametrize(
    "attack",
    [
        "formula",
        "hidden_sheet",
        "hidden_row",
        "hidden_column",
        "merged",
        "controls",
        "oversized_cell",
        "extra_column",
        "extra_row",
        "external",
        "validation_formula",
        "unknown_sheet",
        "version",
    ],
)
def test_XLSREG_001_hostile_or_incompatible_workbooks(attack: str) -> None:
    institution = uuid4()
    workbook = load_workbook(io.BytesIO(workbooks.write_workbook("persons", institution)))
    sheet = workbook["Personas"]
    if attack == "formula":
        sheet["A2"] = "=1+1"
    elif attack == "hidden_sheet":
        sheet.sheet_state = "hidden"
    elif attack == "hidden_row":
        sheet.row_dimensions[2].hidden = True
    elif attack == "hidden_column":
        sheet.column_dimensions["A"].hidden = True
    elif attack == "merged":
        sheet.merge_cells("A2:B2")
    elif attack == "controls":
        sheet["A2"] = "P\n001"
    elif attack == "oversized_cell":
        sheet["A2"] = "a" * 1001
    elif attack == "extra_column":
        sheet["M2"] = "unexpected"
    elif attack == "extra_row":
        sheet["A5002"] = "unexpected"
    elif attack == "external":
        sheet["A2"].hyperlink = "https://example.test/external"
    elif attack == "validation_formula":
        sheet.data_validations.dataValidation[0].formula1 = "INDIRECT(A2)"
    elif attack == "unknown_sheet":
        workbook.create_sheet("Usuarios")
    else:
        workbook["Instrucciones"]["B2"] = "unknown/2"
    output = io.BytesIO()
    workbook.save(output)
    workbook.close()
    with pytest.raises(ValidationError):
        workbooks.read_workbook(output.getvalue(), "persons", institution, None)


@pytest.mark.django_db
def test_XLSREG_002_person_import_idempotence_private_review_and_no_accounts(
    django_capture_on_commit_callbacks: Any,
) -> None:
    context = administrator(django_capture_on_commit_callbacks)
    data = workbooks.write_workbook(
        "persons", context.institution_id, rows={"persons": [person_row()]}
    )
    count = User.objects.count()
    review = imports.prepare_import(context, "persons", data)
    assert review.plan["applicable"] and review.plan["counts"]["CREATE"] == 1
    assert PersonRecord.objects.count() == 0 and User.objects.count() == count
    metadata = json.dumps(review.plan, ensure_ascii=False)
    assert "Sintética" not in metadata and "Persona" not in metadata.replace("Personas", "")
    assert not imports.upload_path(review.id).read_bytes().startswith(b"PK")
    _, differences = imports.readable_review(context, review.id)
    assert differences[0]["fields"][1]["after"] == "Persona"
    with pytest.raises(ValidationError):
        imports.apply_review(context, review.id, confirmed=False)
    result = imports.apply_review(context, review.id, confirmed=True)
    assert result["counts"]["CREATE"] == 1 and User.objects.count() == count
    with pytest.raises(ValidationError):
        imports.apply_review(context, review.id, confirmed=True)
    again = imports.prepare_import(context, "persons", data)
    assert again.plan["counts"] == {"CREATE": 0, "UPDATE": 0, "UNCHANGED": 1, "ERROR": 0}
    imports.apply_review(context, again.id, confirmed=True)
    exported = exports.export(context, "persons")
    repeated = imports.prepare_import(context, "persons", exported)
    assert repeated.plan["counts"]["UNCHANGED"] == 1
    user, membership = invite(context, django_capture_on_commit_callbacks)
    with pytest.raises(PermissionDenied):
        imports.readable_review(context_for(user, membership), repeated.id)


def integral_rows(building_id: Any) -> dict[str, list[dict[str, Any]]]:
    start = (timezone.now() - timedelta(days=1)).isoformat()
    return {
        "offices": [
            {"floor": "P1", "identifier": "REG-001", "description": "Sintético", "active": "Sí"}
        ],
        "persons": [person_row()],
        "legal_entities": [
            {"reference": "LE-001", "legal_name": "Persona moral sintética", "is_active": "Sí"}
        ],
        "ownership": [
            {
                "reference": "OWN-001",
                "building": str(building_id),
                "office": "REG-001",
                "owner_type": "LEGAL_ENTITY",
                "owner": "LE-001",
                "starts_at": start,
            }
        ],
        "representatives": [
            {
                "reference": "REP-001",
                "legal_entity": "LE-001",
                "person": "P-001",
                "starts_at": start,
                "scope_kind": "SELECTED",
            }
        ],
        "powers": [{"representation": "REP-001", "power": "VIEW_REPRESENTED_OFFICES"}],
        "scope": [{"representation": "REP-001", "building": str(building_id), "office": "REG-001"}],
        "occupants": [
            {
                "reference": "OCC-001",
                "person": "P-001",
                "building": str(building_id),
                "office": "REG-001",
                "occupancy_type": "TENANT",
                "starts_at": start,
            }
        ],
    }


@pytest.mark.django_db
def test_XLSINT_001_dependency_order_atomic_apply_and_idempotent_export(
    django_capture_on_commit_callbacks: Any,
) -> None:
    context = administrator(django_capture_on_commit_callbacks)
    building = building_for(context)
    data = workbooks.write_workbook(
        "integral", context.institution_id, building_id=building.id, rows=integral_rows(building.id)
    )
    review = imports.prepare_import(context, "integral", data, building_id=building.id)
    assert review.plan["applicable"], review.plan
    imports.readable_review(context, review.id)
    imports.apply_review(context, review.id, confirmed=True)
    assert Office.objects.filter(identifier="REG-001").count() == 1
    repeated = imports.prepare_import(context, "integral", data, building_id=building.id)
    assert (
        repeated.plan["applicable"]
        and repeated.plan["counts"]["CREATE"] == 0
        and repeated.plan["counts"]["UPDATE"] == 0
    ), repeated.plan
    exported = exports.export(context, "integral", building_id=building.id)
    roundtrip = imports.prepare_import(context, "integral", exported, building_id=building.id)
    assert roundtrip.plan["applicable"] and roundtrip.plan["counts"]["CREATE"] == 0, roundtrip.plan


@pytest.mark.django_db
def test_XLSINT_002_failure_after_dependencies_rolls_back_everything(
    django_capture_on_commit_callbacks: Any, monkeypatch: Any
) -> None:
    context = administrator(django_capture_on_commit_callbacks)
    building = building_for(context)
    data = workbooks.write_workbook(
        "integral", context.institution_id, building_id=building.id, rows=integral_rows(building.id)
    )
    review = imports.prepare_import(context, "integral", data, building_id=building.id)
    counts = Office.objects.count(), PersonProfile.objects.count(), AuditEvent.objects.count()
    observed = []

    def fail_after_dependencies(*args: Any, **kwargs: Any) -> None:
        observed.append(
            (
                Office.objects.filter(identifier="REG-001").exists(),
                PersonRecord.objects.filter(reference="P-001").exists(),
            )
        )
        raise ValidationError("Falla sintética después de crear dependencias")

    monkeypatch.setattr(services, "create_occupancy", fail_after_dependencies)
    with pytest.raises(ValidationError):
        imports.apply_review(context, review.id, confirmed=True)
    assert observed == [(True, True)]
    assert counts == (
        Office.objects.count(),
        PersonProfile.objects.count(),
        AuditEvent.objects.count(),
    )
    assert not PersonRecord.objects.exists()
    assert RegistryImportReview.objects.get(id=review.id).consumed_at is None


@pytest.mark.django_db
def test_XLSREG_003_stale_plan_tampered_upload_and_expiry(
    django_capture_on_commit_callbacks: Any,
) -> None:
    context = administrator(django_capture_on_commit_callbacks)
    data = workbooks.write_workbook(
        "persons", context.institution_id, rows={"persons": [person_row()]}
    )
    review = imports.prepare_import(context, "persons", data)
    services.save_person(context, reference="P-002", first_name="Otra", last_name="Sintética")
    with pytest.raises(ValidationError):
        imports.apply_review(context, review.id, confirmed=True)
    review = imports.prepare_import(context, "persons", data)
    imports.upload_path(review.id).write_text("tampered", encoding="ascii")
    with pytest.raises(ValidationError):
        imports.readable_review(context, review.id)
    assert not PersonRecord.objects.filter(reference="P-001").exists()
