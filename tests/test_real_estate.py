import io
import json
import time
import uuid
from pathlib import Path
from typing import Any, cast
from unittest.mock import patch

import pytest
from apps.audit.models import AuditEvent, validate_metadata
from apps.core.models import User
from apps.real_estate.api import CatalogPagination, CatalogViewSet, EntitySerializer, contract
from apps.real_estate.bootstrap import bootstrap
from apps.real_estate.demo import synthetic_offices
from apps.real_estate.excel import (
    apply_import,
    dry_run,
    export_offices,
    save_report,
    write_template,
)
from apps.real_estate.models import Building, Campus, Floor, Institution, Office
from apps.real_estate.queries import catalog_summary, effectively_active, hierarchy, office_query
from apps.real_estate.services import (
    LocalContext,
    create_entity,
    move_office,
    rename_office,
    set_status,
    update_entity,
)
from apps.real_estate.validators import normalize_code, validate_text
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import DatabaseError, connection, transaction
from django.test import Client, override_settings
from django.test.utils import CaptureQueriesContext
from rest_framework.request import Request
from rest_framework.test import APIClient, APIRequestFactory

from scripts.evidence import evidence_path

pytestmark = pytest.mark.django_db


@pytest.fixture
def catalog() -> tuple[Institution, Campus, Building, Floor]:
    context = LocalContext()
    institution = cast(
        Institution,
        create_entity("institution", context=context, code="TEST", name="Institución sintética"),
    )
    campus = cast(
        Campus,
        create_entity(
            "campus",
            context=context,
            parent=institution,
            code="S1",
            name="Sede sintética",
            address="Dirección sintética",
        ),
    )
    building = cast(
        Building,
        create_entity(
            "building", context=context, parent=campus, code="T1", name="Torre sintética"
        ),
    )
    floor = cast(
        Floor,
        create_entity("floor", context=context, parent=building, code="PB", name="Planta baja"),
    )
    return institution, campus, building, floor


def office_at(floor: Floor, identifier: str = "001", **values: Any) -> Office:
    return cast(
        Office,
        create_entity(
            "office", context=LocalContext(), parent=floor, identifier=identifier, **values
        ),
    )


def test_CAT_001_026_services_and_state(catalog: Any) -> None:
    institution, campus, building, floor = catalog
    context = LocalContext()
    office = office_at(floor, " á-001 ")
    other = office_at(floor, "INACTIVO", is_active=False)
    assert office.identifier == normalize_code("á-001")
    assert office.description == "" and isinstance(office.id, uuid.UUID)
    target = cast(
        Floor,
        create_entity(
            "floor", context=context, parent=building, code="MEZ", name="Mezzanine", sort_order=-1
        ),
    )
    original = office.id
    rename_office(office, "B-002", context=context)
    rename_office(office, "B-002", context=context)
    move_office(office, target, context=context)
    move_office(office, target, context=context)
    assert Office.objects.get(id=original).floor_id == target.id
    for entity in [institution, campus, building, target]:
        set_status(entity, False, context=context)
        office.refresh_from_db()
        assert office.is_active and not effectively_active(office)
        set_status(entity, True, context=context)
        office.refresh_from_db()
        assert effectively_active(office)
    other.refresh_from_db()
    assert not other.is_active
    for entity, changes in [
        (institution, {"name": "Institución nueva"}),
        (campus, {"address": "Otro domicilio"}),
        (target, {"sort_order": 2}),
        (office, {"description": "Sala sintética"}),
    ]:
        update_entity(entity, context=context, **changes)
        update_entity(entity, context=context, **changes)
    for entity in catalog:
        assert contract(entity)["is_effectively_active"]
    assert contract(office)["office_id"] == str(original)
    assert catalog_summary(building.id)["inactive"] == 1
    with CaptureQueriesContext(connection) as captured:
        assert hierarchy(institution.id)[0]["campuses"][0]["buildings"]
    assert len(captured) == 5
    with CaptureQueriesContext(connection) as captured:
        serialized = EntitySerializer(office_query(), many=True).data
    assert len(captured) == 1 and len(serialized) == 2
    for key, value in {
        "institution": institution.id,
        "campus": campus.id,
        "building": building.id,
        "floor": target.id,
        "q": "Sala",
        "is_active": "true",
        "is_effectively_active": "true",
        "ordering": "-identifier",
    }.items():
        assert office_query(filters={key: str(value)}).exists()
    assert (
        AuditEvent.objects.filter(
            correlation_id=context.correlation_id, channel="local_admin", actor_id__isnull=True
        ).count()
        >= 14
    )
    with pytest.raises(ValidationError):
        office.delete()


def test_CAT_007_010_database_guards(catalog: Any) -> None:
    _, campus, building, floor = catalog
    office = office_at(floor, "N908")
    second = Building.objects.create(campus=campus, code="OTHER", name="Otra")
    other_floor = Floor.objects.create(building=second, code="PB", name="PB")
    Office.objects.create(building=second, floor=other_floor, identifier="N908")
    bad = [
        lambda: Office.objects.create(building=building, floor=floor, identifier=" n908 "),
        lambda: Office.objects.create(building=building, floor=other_floor, identifier="X"),
        lambda: Office.objects.create(building=building, floor_id=uuid.uuid4(), identifier="X"),
        lambda: Office.objects.filter(id=office.id).update(id=uuid.uuid4()),
        lambda: Floor.objects.filter(id=floor.id).update(building=second),
        lambda: Office.objects.filter(id=office.id).update(building=second),
        lambda: Office.objects.create(building=building, floor=floor, identifier="\u200bX"),
        lambda: Office.objects.create(building=building, floor=floor, identifier="   "),
        lambda: Campus.objects.create(institution=campus.institution, code=" s1 ", name="Dup"),
        lambda: Floor.objects.filter(id=floor.id).update(sort_order=1001),
    ]
    for operation in bad:
        with pytest.raises(DatabaseError), transaction.atomic():
            operation()
            with connection.cursor() as cursor:
                cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
    with pytest.raises(ValidationError):
        move_office(office, other_floor, context=LocalContext())
    set_status(floor, False, context=LocalContext())
    with pytest.raises(ValidationError):
        office_at(floor, "NEW")


@pytest.mark.parametrize("value", [None, 1, "", " ", "x" * 33, "A\nB", "A\u200bB"])
def test_CAT_identifier_validation(value: Any) -> None:
    with pytest.raises(ValidationError):
        normalize_code(value)


def test_CAT_service_rejects_invalid_changes(catalog: Any) -> None:
    _, _, building, floor = catalog
    context = LocalContext()
    for kind, parent, values in [
        ("unknown", None, {}),
        ("office", building, {}),
        ("office", floor, {"identifier": "X", "extra": True}),
        ("office", floor, {"identifier": "X", "is_active": 1}),
        ("floor", building, {"code": "X", "name": "X", "sort_order": 1001}),
    ]:
        with pytest.raises(ValidationError):
            create_entity(kind, parent=parent, context=context, **values)
    with pytest.raises(ValidationError):
        update_entity(floor, context=context, code="other")
    with pytest.raises(ValidationError):
        update_entity(floor, context=context, sort_order="bad")
    with pytest.raises(ValidationError):
        set_status(floor, "true", context=context)
    assert validate_text("", limit=10, required=False) == ""


def test_CAT_022_024_bootstrap() -> None:
    first = bootstrap()
    assert all(row["action"] == "CREATE" for row in first["rows"])
    assert Institution.objects.count() == 0
    initial = bootstrap(apply=True)
    assert len(initial["rows"]) == 15 and Office.objects.count() == 0
    original = list(Floor.objects.values_list("id", flat=True))
    floor = Floor.objects.get(code="PB")
    update_entity(floor, context=LocalContext(), name="Nombre conservado")
    set_status(floor, False, context=LocalContext())
    repeated = bootstrap(apply=True)
    assert all(row["action"] == "UNCHANGED" for row in repeated["rows"])
    assert any(row["discrepancy"] for row in repeated["rows"])
    assert list(Floor.objects.values_list("id", flat=True)) == original
    assert Floor.objects.get(code="PB").name == "Nombre conservado"


def test_XLS_atomic_plan_update_export(catalog: Any, tmp_path: Path) -> None:
    _, _, building, floor = catalog
    existing = office_at(floor, "001", description="Conservar")
    absent = office_at(floor, "AUSENTE")
    path = tmp_path / "input.xlsx"
    write_template(
        path,
        [("PB", "Planta baja")],
        rows=[("PB", "001", "", "No"), ("PB", "002", "=texto literal", "Sí")],
    )
    before = AuditEvent.objects.count()
    plan = dry_run(building, path)
    assert plan["counts"] == {"CREATE": 1, "UPDATE": 1, "UNCHANGED": 0, "ERROR": 0}
    assert Office.objects.count() == 2 and AuditEvent.objects.count() == before
    save_report(plan, tmp_path / "plan.json")
    result = apply_import(building, path, plan)
    assert result["applied"] and Office.objects.count() == 3
    existing.refresh_from_db()
    assert existing.description == "Conservar" and not existing.is_active
    assert Office.objects.get(id=absent.id).is_active
    second = dry_run(building, path)
    assert second["counts"]["UNCHANGED"] == 2
    events = AuditEvent.objects.exclude(event_type="real_estate.import.applied").count()
    apply_import(building, path, second)
    assert AuditEvent.objects.exclude(event_type="real_estate.import.applied").count() == events
    with pytest.raises(ValidationError):
        apply_import(building, path, plan)
    clear = dry_run(building, path, clear_blank=True)
    apply_import(building, path, clear, clear_blank=True)
    existing.refresh_from_db()
    assert existing.description == ""
    export = tmp_path / "export.xlsx"
    assert export_offices(export, filters={"building": str(building.id)}, compatible=True) == 3
    assert dry_run(building, export)["counts"]["UNCHANGED"] == 3
    assert export_offices(tmp_path / "consultation.xlsx") == 3
    assert not dry_run(building, tmp_path / "consultation.xlsx")["applicable"]
    with pytest.raises(ValidationError):
        export_offices(export, compatible=True)


def test_XLS_errors_and_staleness(catalog: Any, tmp_path: Path) -> None:
    _, _, building, floor = catalog
    office = office_at(floor)
    target = Floor.objects.create(building=building, code="1", name="Uno")
    path = tmp_path / "input.xlsx"
    write_template(
        path,
        [("PB", "PB")],
        rows=[
            ("1", "001", "", "Sí"),
            ("PB", " new ", "", "Sí"),
            ("PB", "NEW", "", "Sí"),
            ("INVALID", "X", "", "Sí"),
        ],
    )
    assert dry_run(building, path)["counts"]["ERROR"] == 3
    write_template(path, [("PB", "PB")], rows=[("PB", "001", "", "Sí")])
    reviewed = dry_run(building, path)
    move_office(office, target, context=LocalContext())
    with pytest.raises(ValidationError):
        apply_import(building, path, reviewed)
    write_template(path, [("PB", "PB")], rows=[("PB", "NEW", "", "Sí")])
    reviewed = dry_run(building, path)
    reviewed["building_id"] = str(uuid.uuid4())
    with pytest.raises(ValidationError):
        apply_import(building, path, reviewed)
    set_status(floor, False, context=LocalContext())
    assert dry_run(building, path)["counts"]["ERROR"] == 1
    assert not dry_run(building, tmp_path / "missing.xlsx")["applicable"]


def test_RE_AUD_atomic_failure(catalog: Any, tmp_path: Path) -> None:
    _, _, building, floor = catalog
    path = tmp_path / "input.xlsx"
    write_template(path, [("PB", "PB")], rows=[("PB", "001", "", "Sí"), ("PB", "002", "", "Sí")])
    plan = dry_run(building, path)
    before = AuditEvent.objects.count()

    def invalid_record(*args: Any, **kwargs: Any) -> None:
        AuditEvent.objects.bulk_create(
            [
                AuditEvent(
                    event_type="real_estate.office.created",
                    entity_type="office",
                    institution_id=uuid.uuid4(),
                    entity_id=uuid.uuid4(),
                    channel="local_admin",
                )
            ]
        )

    with patch("apps.real_estate.services.record", invalid_record), pytest.raises(DatabaseError):
        apply_import(building, path, plan)
    assert Office.objects.count() == 0 and AuditEvent.objects.count() == before
    # Fail the final import summary after all office rows and their events were inserted.
    with patch("apps.real_estate.excel.record", invalid_record), pytest.raises(DatabaseError):
        apply_import(building, path, plan)
    assert Office.objects.count() == 0 and AuditEvent.objects.count() == before
    for metadata in [
        {"secret": "x"},
        {"created": -1},
        {"old_active": "true"},
        {"fields": ["token"]},
        {"file_hash": "bad"},
    ]:
        with pytest.raises(ValidationError):
            validate_metadata(metadata)
    with pytest.raises(DatabaseError), transaction.atomic():
        AuditEvent.objects.bulk_create(
            [
                AuditEvent(
                    event_type="real_estate.office.created",
                    entity_type="office",
                    institution_id=uuid.uuid4(),
                    entity_id=uuid.uuid4(),
                    channel="local_admin",
                )
            ]
        )
    legacy = AuditEvent.objects.create(
        event_type="foundation.checked",
        entity_type="system",
        channel="system",
        institution_id=uuid.uuid4(),
    )
    assert legacy.institution_id is not None


@pytest.mark.parametrize("debug", [False, True])
def test_RE_API_deny_all(catalog: Any, debug: bool) -> None:
    client = APIClient()
    with override_settings(DEBUG=debug):
        for authenticated in [False, True]:
            if authenticated:
                client.force_authenticate(
                    User.objects.create_user(f"synthetic-{debug}@example.invalid")
                )
            for kind in ["institutions", "campuses", "buildings", "floors", "offices"]:
                for url in [
                    f"/api/v1/real-estate/{kind}/",
                    f"/api/v1/real-estate/{kind}/{uuid.uuid4()}/",
                ]:
                    for method in [client.get, client.post, client.patch, client.delete]:
                        assert method(url).status_code == 403


def test_RE_API_query_serializers(catalog: Any) -> None:
    from tests.identity_helpers import authorize_catalog_request

    institution, campus, building, floor = catalog
    office_at(floor)
    factory = APIRequestFactory()
    for kind in ["institution", "campus", "building", "floor", "office"]:
        view = CatalogViewSet()
        view.kind = kind
        view.request = Request(
            factory.get(
                "/",
                {
                    "institution": str(institution.id),
                    "campus": str(campus.id),
                    "building": str(building.id),
                    "floor": str(floor.id),
                    "is_active": "true",
                    "is_effectively_active": "true",
                    "ordering": "code",
                },
            )
        )
        authorize_catalog_request(view.request._request, institution.id)
        query = view.get_queryset()
        assert query.count() == 1
        page = CatalogPagination().paginate_queryset(query, view.request)
        assert page is not None and EntitySerializer(page, many=True).data[0]["id"]


def test_RE_UI_database_isolation(client: Client) -> None:
    with CaptureQueriesContext(connection) as queries:
        for params in [
            "",
            "?q=Thanos",
            "?q=espacio",
            "?floor=10",
            "?state=inactive",
            "?state=ancestor",
            "?state=active",
            "?q=nomatch",
        ]:
            response = client.get("/demo/real-estate/" + params)
            assert response.status_code == 200
            assert "Datos sintéticos" in response.content.decode()
    assert len(queries) == 0
    assert len(synthetic_offices()) == 250
    with override_settings(CATALOG_DEMO_ENABLED=False):
        assert client.get("/demo/real-estate/").status_code == 404
    assert client.get("/demo/real-estate/", REMOTE_ADDR="203.0.113.1").status_code == 404


def test_CLI_confirmations_and_operations(
    catalog: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    institution, _, building, floor = catalog
    out = io.StringIO()
    office = office_at(floor)
    with pytest.raises(CommandError):
        call_command("rename_office", "--id", str(office.id), "--identifier", "NEW", stdout=out)
    call_command(
        "rename_office", "--id", str(office.id), "--identifier", "NEW", "--confirm", stdout=out
    )
    call_command(
        "move_office", "--id", str(office.id), "--floor", str(floor.id), "--confirm", stdout=out
    )
    call_command(
        "set_real_estate_status",
        "--kind",
        "office",
        "--id",
        str(office.id),
        "--active",
        "false",
        "--confirm",
        stdout=out,
    )
    call_command(
        "update_real_estate",
        "--kind",
        "office",
        "--id",
        str(office.id),
        "--description",
        "Sintético",
        "--confirm",
        stdout=out,
    )
    call_command(
        "create_real_estate",
        "--kind",
        "office",
        "--parent",
        str(floor.id),
        "--identifier",
        "003",
        "--confirm",
        stdout=out,
    )
    for flags in [[], ["--building", str(building.id)], ["--institution", str(institution.id)]]:
        call_command("list_real_estate", *flags, stdout=out)
    path, report = tmp_path / "template.xlsx", tmp_path / "plan.json"
    call_command(
        "office_template", "--building", str(building.id), "--output", str(path), stdout=out
    )
    common = ["--building", str(building.id), "--file", str(path), "--report", str(report)]
    call_command("import_offices", *common, "--dry-run", stdout=out)
    call_command(
        "import_offices", *common, "--apply", "--plan", str(report), "--confirm", stdout=out
    )
    with pytest.raises(CommandError):
        call_command("import_offices", *common, "--apply", "--confirm", stdout=out)
    call_command("export_offices", "--output", str(tmp_path / "export.xlsx"), stdout=out)
    call_command("bootstrap_cmc_catalog", "--dry-run", stdout=out)
    monkeypatch.setenv("DJANGO_SETTINGS_MODULE", "config.settings.production")
    with pytest.raises(CommandError):
        call_command("list_real_estate", stdout=out)


def test_XLS_030_performance_250(catalog: Any, tmp_path: Path) -> None:
    institution, _, building, floor = catalog
    destination_dir = evidence_path("regression", output=True)
    destination_dir.mkdir(parents=True, exist_ok=True)
    path = destination_dir / "ejemplo-sintetico-consultorios-v1.xlsx"
    for number in range(1, 12):
        create_entity(
            "floor",
            context=LocalContext(),
            parent=building,
            code=str(number),
            name=f"Piso {number}",
            sort_order=number,
        )
    floors = [("PB", "Planta baja"), *[(str(i), f"Piso {i}") for i in range(1, 12)]]
    timing: dict[str, float | int] = {}
    started = time.perf_counter()
    write_template(
        path,
        floors,
        rows=[
            (
                "PB" if i % 12 == 0 else str(i % 12),
                f"DEMO-{i:03}",
                f"Espacio sintético {i:03}",
                "Sí" if i % 7 else "No",
            )
            for i in range(250)
        ],
    )
    timing["template_seconds"] = time.perf_counter() - started
    started = time.perf_counter()
    plan = dry_run(building, path)
    timing["dry_run_seconds"] = time.perf_counter() - started
    assert plan["counts"]["CREATE"] == 250
    save_report(plan, evidence_path("regression/import-dry-run-example.json"))
    started = time.perf_counter()
    applied = apply_import(building, path, plan)
    save_report(applied, evidence_path("regression/import-apply-example.json"))
    timing["apply_seconds"] = time.perf_counter() - started
    started = time.perf_counter()
    assert export_offices(destination_dir / "exportacion-sintetica-consulta.xlsx") == 250
    assert (
        export_offices(
            destination_dir / "exportacion-sintetica-importable.xlsx",
            filters={"building": str(building.id)},
            compatible=True,
        )
        == 250
    )
    timing["export_seconds"] = time.perf_counter() - started
    with CaptureQueriesContext(connection) as queries:
        started = time.perf_counter()
        assert hierarchy(institution.id)
        timing["hierarchy_seconds"] = time.perf_counter() - started
    timing["hierarchy_query_count"] = len(queries)
    assert len(queries) == 5
    with CaptureQueriesContext(connection) as queries:
        started = time.perf_counter()
        assert list(
            office_query(filters={"q": "sintético", "floor": str(floor.id), "is_active": "true"})
        )
        timing["search_filter_seconds"] = time.perf_counter() - started
    timing["search_filter_query_count"] = len(queries)
    assert len(queries) == 1
    destination = evidence_path("regression/performance.json")
    destination.write_text(
        json.dumps(
            {
                "status": "PASS",
                "count": 250,
                "scope": "Una ejecución local sintética, no escala productiva",
                "memory": "NOT RUN",
                **timing,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
