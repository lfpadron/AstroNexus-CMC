from typing import Any
from uuid import UUID

from django.db.models import BooleanField, Case, Count, Q, QuerySet, Value, When

from .models import Building, Campus, Entity, Floor, Institution, Office

OFFICE_RELATIONS = "floor", "building__campus__institution"
EFFECTIVE_OFFICE = Q(
    is_active=True,
    floor__is_active=True,
    building__is_active=True,
    building__campus__is_active=True,
    building__campus__institution__is_active=True,
)


def office_query(
    *, building_id: UUID | None = None, filters: dict[str, str] | None = None
) -> QuerySet[Office]:
    query = Office.objects.select_related(*OFFICE_RELATIONS).annotate(
        is_effectively_active=Case(
            When(EFFECTIVE_OFFICE, then=Value(True)),
            default=Value(False),
            output_field=BooleanField(),
        )
    )
    if building_id is not None:
        query = query.filter(building_id=building_id)
    data = filters or {}
    for key, lookup in {
        "institution": "building__campus__institution_id",
        "campus": "building__campus_id",
        "building": "building_id",
        "floor": "floor_id",
    }.items():
        if data.get(key):
            query = query.filter(**{lookup: data[key]})
    if data.get("q"):
        query = query.filter(
            Q(identifier__icontains=data["q"]) | Q(description__icontains=data["q"])
        )
    for key in ["is_active", "is_effectively_active"]:
        if data.get(key) in {"true", "false"}:
            query = query.filter(**{key: data[key] == "true"})
    ordering = data.get("ordering", "floor")
    order = {
        "floor": ("floor__sort_order", "identifier", "id"),
        "identifier": ("identifier", "id"),
        "-identifier": ("-identifier", "id"),
    }
    return query.order_by(*order.get(ordering, order["floor"]))


def institution_for(entity: Entity) -> Institution:
    if isinstance(entity, Institution):
        return entity
    if isinstance(entity, Campus):
        return entity.institution
    if isinstance(entity, Building):
        return entity.campus.institution
    if isinstance(entity, Floor):
        return entity.building.campus.institution
    return entity.building.campus.institution


def effectively_active(entity: Entity) -> bool:
    if not entity.is_active:
        return False
    if isinstance(entity, Institution):
        return True
    if isinstance(entity, Campus):
        return effectively_active(entity.institution)
    if isinstance(entity, Building):
        return effectively_active(entity.campus)
    if isinstance(entity, Floor):
        return effectively_active(entity.building)
    return entity.floor.is_active and effectively_active(entity.building)


def catalog_summary(building_id: UUID) -> dict[str, int]:
    totals = office_query(building_id=building_id).aggregate(
        offices=Count("id"),
        active=Count("id", filter=Q(is_active=True)),
        inactive=Count("id", filter=Q(is_active=False)),
        unavailable_by_ancestor=Count("id", filter=Q(is_active=True, is_effectively_active=False)),
    )
    return {**totals, "floors": Floor.objects.filter(building_id=building_id).count()}


def hierarchy(institution_id: UUID) -> list[dict[str, Any]]:
    # Five bounded queries regardless of the number of offices.
    query = Institution.objects.filter(id=institution_id).prefetch_related(
        "campuses__buildings__floors__offices"
    )
    return [
        {
            "id": str(institution.id),
            "code": institution.code,
            "campuses": [
                {
                    "id": str(campus.id),
                    "code": campus.code,
                    "buildings": [
                        {
                            "id": str(building.id),
                            "code": building.code,
                            "floors": [
                                {
                                    "id": str(floor.id),
                                    "code": floor.code,
                                    "sort_order": floor.sort_order,
                                    "offices": [
                                        {
                                            "id": str(office.id),
                                            "identifier": office.identifier,
                                            "is_active": office.is_active,
                                            "is_effectively_active": all(
                                                item.is_active
                                                for item in [
                                                    institution,
                                                    campus,
                                                    building,
                                                    floor,
                                                    office,
                                                ]
                                            ),
                                        }
                                        for office in floor.offices.all()
                                    ],
                                }
                                for floor in building.floors.all()
                            ],
                        }
                        for building in campus.buildings.all()
                    ],
                }
                for campus in institution.campuses.all()
            ],
        }
        for institution in query
    ]
