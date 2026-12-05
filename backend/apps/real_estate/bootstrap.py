from typing import Any, cast

from django.db import connection, transaction

from .models import Building, Campus, Entity, Floor, Institution
from .services import LocalContext, create_entity

FLOORS = [("PB", "Planta baja", 0), *[(str(i), f"Piso {i}", i) for i in range(1, 12)]]


def bootstrap(*, apply: bool = False) -> dict[str, Any]:
    context = LocalContext()
    rows: list[dict[str, Any]] = []
    with transaction.atomic():
        if apply:
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_advisory_xact_lock(1101, 1225)")
        institution = Institution.objects.filter(code="CMC").first()
        campus = (
            Campus.objects.filter(institution=institution, code="REV1225").first()
            if institution
            else None
        )
        building = Building.objects.filter(campus=campus, code="CMC").first() if campus else None
        existing: Entity | None
        for kind, existing, parent, code, name in [
            ("institution", institution, None, "CMC", "CMC"),
            ("campus", campus, institution, "REV1225", "Revolución 1225"),
            ("building", building, campus, "CMC", "CMC"),
        ]:
            # Refresh parent references after creation in the preceding iteration.
            parent = institution if kind == "campus" else campus if kind == "building" else None
            row = {
                "kind": kind,
                "code": code,
                "action": "UNCHANGED" if existing else "CREATE",
                "discrepancy": bool(existing and (existing.name != name or not existing.is_active)),
            }
            if existing is None and apply:
                existing = create_entity(kind, context=context, parent=parent, code=code, name=name)
            if existing:
                row["id"] = str(existing.id)
            rows.append(row)
            if kind == "institution":
                institution = cast(Institution | None, existing)
            elif kind == "campus":
                campus = cast(Campus | None, existing)
            else:
                building = cast(Building | None, existing)
        for code, name, order in FLOORS:
            floor = Floor.objects.filter(building=building, code=code).first() if building else None
            row = {
                "kind": "floor",
                "code": code,
                "action": "UNCHANGED" if floor else "CREATE",
                "discrepancy": bool(
                    floor
                    and (floor.name != name or floor.sort_order != order or not floor.is_active)
                ),
            }
            if floor is None and apply:
                floor = cast(
                    Floor,
                    create_entity(
                        "floor",
                        context=context,
                        parent=building,
                        code=code,
                        name=name,
                        sort_order=order,
                    ),
                )
            if floor:
                row["id"] = str(floor.id)
            rows.append(row)
    return {"applied": apply, "rows": rows, "offices_created": 0}
