from typing import Any

from django.db.models import Q, QuerySet
from rest_framework import serializers, viewsets
from rest_framework.authentication import SessionAuthentication
from rest_framework.pagination import PageNumberPagination
from rest_framework.routers import SimpleRouter

from apps.identity.api_permissions import CatalogPermission
from apps.identity.authorization import request_context
from apps.identity.real_estate import scoped_query

from .models import Building, Campus, Entity, Floor, Institution, Office
from .queries import effectively_active, office_query


def contract(entity: Entity) -> dict[str, Any]:
    floor: Floor | None
    result: dict[str, Any] = {
        "id": str(entity.id),
        "is_active": entity.is_active,
        "is_effectively_active": effectively_active(entity),
        "updated_at": entity.updated_at.isoformat().replace("+00:00", "Z"),
    }
    if isinstance(entity, Office):
        result.update(
            office_id=str(entity.id), identifier=entity.identifier, description=entity.description
        )
        floor = entity.floor
    else:
        result.update(code=entity.code, name=entity.name)
        floor = entity if isinstance(entity, Floor) else None
    building = (
        entity.building
        if isinstance(entity, Office)
        else floor.building
        if floor
        else entity
        if isinstance(entity, Building)
        else None
    )
    campus = building.campus if building else entity if isinstance(entity, Campus) else None
    institution = (
        campus.institution if campus else entity if isinstance(entity, Institution) else None
    )
    for kind, item in [
        ("institution", institution),
        ("campus", campus),
        ("building", building),
        ("floor", floor),
    ]:
        if item:
            result[f"{kind}_id"] = str(item.id)
            result[f"{kind}_code"] = item.code
    if floor:
        result["sort_order"] = floor.sort_order
    return result


class EntitySerializer(serializers.BaseSerializer[Entity]):
    def to_representation(self, instance: Entity) -> dict[str, Any]:
        return contract(instance)


class CatalogPagination(PageNumberPagination):
    page_size = 25
    page_size_query_param = "page_size"
    max_page_size = 100


class CatalogViewSet(viewsets.ReadOnlyModelViewSet[Any]):
    permission_classes = [CatalogPermission]
    authentication_classes = [SessionAuthentication]
    serializer_class = EntitySerializer
    pagination_class = CatalogPagination
    lookup_value_regex = "[0-9a-fA-F-]{36}"
    kind = "institution"

    def get_queryset(self) -> QuerySet[Any]:
        scope_query = scoped_query(request_context(self.request._request), self.kind)
        for field in ["institution", "campus", "building", "floor"]:
            if value := self.request.query_params.get(field):
                serializers.UUIDField().run_validation(value)
        if self.kind == "office":
            return office_query(
                filters={key: str(value) for key, value in self.request.query_params.items()}
            ).filter(id__in=scope_query.values("id"))
        query = scope_query
        relation = {
            "institution": None,
            "campus": "institution",
            "building": "campus__institution",
            "floor": "building__campus__institution",
        }[self.kind]
        if relation:
            query = query.select_related(relation)
        levels = ["institution", "campus", "building", "floor"]
        index = levels.index(self.kind)
        for position, level in enumerate(levels[:index]):
            lookup = "__".join(reversed(levels[position:index])) + "_id"
            if value := self.request.query_params.get(level):
                query = query.filter(**{lookup: value})
        active = self.request.query_params.get("is_active")
        if active in {"true", "false"}:
            query = query.filter(is_active=active == "true")
        effective = self.request.query_params.get("is_effectively_active")
        if effective in {"true", "false"}:
            condition = Q(is_active=True)
            if relation:
                parts = relation.split("__")
                for length in range(1, len(parts) + 1):
                    condition &= Q(**{"__".join(parts[:length]) + "__is_active": True})
            query = query.filter(condition if effective == "true" else ~condition)
        ordering = {"code", "-code", "name", "-name"}
        if self.kind == "floor":
            ordering |= {"sort_order", "-sort_order"}
        if self.request.query_params.get("ordering") in ordering:
            query = query.order_by(self.request.query_params["ordering"], "id")
        return query


router = SimpleRouter()
for kind, plural in [
    ("institution", "institutions"),
    ("campus", "campuses"),
    ("building", "buildings"),
    ("floor", "floors"),
    ("office", "offices"),
]:
    view = type(f"{kind.title()}ViewSet", (CatalogViewSet,), {"kind": kind})
    router.register(plural, view, basename=kind)
urlpatterns = router.urls
