"""Authorization matrix and adversarial semantic imports, not implementation mirrors."""

import copy
import io
import json
import zipfile
from datetime import timedelta
from typing import Any
from uuid import uuid4

import pytest
from apps.identity.authorization import require_permission
from apps.identity.models import PortalSession
from apps.identity.policy import REGISTRY_PERMISSIONS
from apps.real_estate_relationships import imports, services, workbooks
from apps.real_estate_relationships.models import PersonRecord
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from scripts.evidence import evidence_path
from tests.identity_helpers import context_for
from tests.test_identity_directory import administrator, invite
from tests.test_identity_real_estate import building_for
from tests.test_registry_excel import integral_rows
from tests.test_registry_foundation import private_capture  # noqa: F401


@pytest.mark.django_db
def test_RESAUTH_002_permission_matrix_and_fresh_authentication(
    django_capture_on_commit_callbacks: Any,
) -> None:
    admin = administrator(django_capture_on_commit_callbacks)
    cases = []
    permissions = sorted(
        REGISTRY_PERMISSIONS
        | {"office_relationship.view_self", "directory.manage_self_preferences"}
    )
    for role in [
        "SYSTEM_ADMIN",
        "DOCTOR",
        "OWNER",
        "SERVICE_STAFF",
        "AREA_MANAGER",
        "PUBLISHER",
        "COMMITTEE_MEMBER",
    ]:
        if role == "SYSTEM_ADMIN":
            actor = admin
        else:
            user, membership = invite(
                admin, django_capture_on_commit_callbacks, role, f"{role.lower()}@example.test"
            )
            actor = context_for(user, membership)
        for permission in permissions:
            expected = role == "SYSTEM_ADMIN" or permission in {
                "office_relationship.view_self",
                "directory.manage_self_preferences",
            }
            try:
                require_permission(actor, permission, collection=True)
                actual = True
            except PermissionDenied:
                actual = False
            assert actual is expected, (role, permission)
            cases.append(
                {
                    "role": role,
                    "permission": permission,
                    "appointment": False,
                    "expected": "ALLOW" if expected else "DENY",
                    "actual": "ALLOW" if actual else "DENY",
                    "status": "PASS",
                }
            )
        if role == "COMMITTEE_MEMBER":
            appointment = services.appoint_committee(
                admin,
                reference="MATRIX-COM",
                membership_id=membership.id,
                position="MEMBER",
                starts_at=timezone.now() - timedelta(days=1),
                reason="Matriz sintética",
            )
            require_permission(actor, "committee.view_appointments")
            cases.append(
                {
                    "role": role,
                    "permission": "committee.view_appointments",
                    "appointment": True,
                    "expected": "ALLOW",
                    "actual": "ALLOW",
                    "status": "PASS",
                }
            )
            services.revise_relationship(admin, "committee", appointment.id, reason="Fin sintético")
            with pytest.raises(PermissionDenied):
                require_permission(actor, "committee.view_appointments")
            require_permission(actor, "office_relationship.view_self")
            cases.append(
                {
                    "role": role,
                    "permission": "committee.view_appointments",
                    "appointment": "ENDED",
                    "expected": "DENY",
                    "actual": "DENY",
                    "status": "PASS",
                }
            )
    PortalSession.objects.filter(id=admin.session_id).update(
        reauthenticated_at=timezone.now() - timedelta(hours=1)
    )
    with pytest.raises(PermissionDenied):
        services.save_legal_entity(admin, reference="DENIED", legal_name="Sintética")
    require_permission(admin, "registry.view_person", recent=False)
    evidence_path("permission-matrix.json").write_text(
        json.dumps(
            {
                "status": "PASS",
                "command": "uv run pytest tests/test_registry_security.py",
                "cases": cases,
                "recent_authentication_required_for_mutation": True,
            },
            indent=2,
        ),
        encoding="utf-8",
    )


@pytest.mark.django_db
@pytest.mark.parametrize(
    "attack",
    [
        "reference",
        "doctor_specialty",
        "invalid_rfc",
        "nan_percentage",
        "zero_percentage",
        "over_percentage",
        "precision",
        "unknown_owner",
        "foreign_building",
        "naive_date",
        "bad_date",
        "bad_interval",
        "empty_powers",
        "empty_scope",
        "unknown_power",
        "owner_occupant",
        "duplicate_reference",
        "duplicate_relationship",
        "sum_percentage",
    ],
)
def test_XLSINT_003_semantic_errors_leave_business_unchanged(
    django_capture_on_commit_callbacks: Any,
    attack: str,
) -> None:
    context = administrator(django_capture_on_commit_callbacks)
    building = building_for(context)
    rows = integral_rows(building.id)
    owner = rows["ownership"][0]
    if attack == "reference":
        rows["persons"][0]["reference"] = "P/invalid"
    elif attack == "doctor_specialty":
        rows["persons"][0]["is_doctor"] = "Sí"
    elif attack == "invalid_rfc":
        rows["legal_entities"][0]["tax_identifier"] = "INVALID"
    elif attack in {"nan_percentage", "zero_percentage", "over_percentage", "precision"}:
        owner["percentage"] = {
            "nan_percentage": "NaN",
            "zero_percentage": "0",
            "over_percentage": "101",
            "precision": "1.00001",
        }[attack]
    elif attack == "unknown_owner":
        owner["owner"] = "MISSING"
    elif attack == "foreign_building":
        owner["building"] = str(uuid4())
    elif attack == "naive_date":
        owner["starts_at"] = "2026-12-06T12:00:00"
    elif attack == "bad_date":
        owner["starts_at"] = "not-a-date"
    elif attack == "bad_interval":
        owner["ends_at"] = owner["starts_at"]
    elif attack == "empty_powers":
        rows["powers"] = []
    elif attack == "empty_scope":
        rows["scope"] = []
    elif attack == "unknown_power":
        rows["powers"][0]["power"] = "MANAGE_ALL"
    elif attack == "owner_occupant":
        rows["occupants"][0]["occupancy_type"] = "OWNER_OCCUPANT"
    elif attack == "duplicate_reference":
        rows["persons"].append(copy.deepcopy(rows["persons"][0]))
    elif attack == "duplicate_relationship":
        rows["ownership"].append({**owner, "reference": "OWN-OTHER"})
    else:
        owner["percentage"] = "60"
        rows["ownership"].append(
            {**owner, "reference": "OWN-OTHER", "owner_type": "PERSON", "owner": "P-001"}
        )
    data = workbooks.write_workbook(
        "integral", context.institution_id, building_id=building.id, rows=rows
    )
    receipt = imports.prepare_import(context, "integral", data, building_id=building.id)
    assert not receipt.plan["applicable"] and receipt.plan["counts"]["ERROR"] > 0
    with pytest.raises(ValidationError):
        imports.apply_review(context, receipt.id, confirmed=True)
    assert not PersonRecord.objects.exists()


@pytest.mark.parametrize(
    "attack", ["corrupt", "oversize", "xxe", "zip_path", "macros", "duplicate_zip"]
)
def test_SEC_003_archive_attacks_fail_closed(attack: str) -> None:
    institution = uuid4()
    source = workbooks.write_workbook("persons", institution)
    if attack == "corrupt":
        data = b"not a zip file"
    elif attack == "oversize":
        data = b"x" * (5 * 1024 * 1024 + 1)
    else:
        result = io.BytesIO()
        with (
            zipfile.ZipFile(io.BytesIO(source)) as archive,
            zipfile.ZipFile(result, "w", zipfile.ZIP_DEFLATED) as target,
        ):
            for name in archive.namelist():
                payload = archive.read(name)
                if attack == "xxe" and name == "xl/workbook.xml":
                    payload = (
                        b'<!DOCTYPE x [<!ENTITY xxe SYSTEM "file:///unreadable">]><x>&xxe;</x>'
                    )
                target.writestr(name, payload)
            if attack == "zip_path":
                target.writestr("../outside.xml", b"<x/>")
            elif attack == "macros":
                target.writestr("xl/vbaProject.bin", b"synthetic")
            elif attack == "duplicate_zip":
                with pytest.warns(UserWarning):
                    target.writestr("xl/workbook.xml", archive.read("xl/workbook.xml"))
        data = result.getvalue()
    with pytest.raises(ValidationError):
        workbooks.read_workbook(data, "persons", institution, None)
