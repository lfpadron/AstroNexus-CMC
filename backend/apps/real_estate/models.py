import uuid
from typing import Any

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Lower, Trim


class CatalogEntity(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
        default_permissions = ("view",)

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        raise ValidationError("El catálogo conserva historial; utilice inactivación.")


class Institution(CatalogEntity):
    code = models.CharField(max_length=32)
    name = models.CharField(max_length=120)

    class Meta(CatalogEntity.Meta):
        abstract = False
        ordering = ["code", "id"]
        constraints = [
            models.UniqueConstraint(Lower(Trim("code")), name="re_institution_code_unique"),
            models.CheckConstraint(
                condition=~models.Q(code=""), name="re_institution_code_present"
            ),
        ]


class Campus(CatalogEntity):
    institution = models.ForeignKey(Institution, on_delete=models.PROTECT, related_name="campuses")
    code = models.CharField(max_length=32)
    name = models.CharField(max_length=120)
    address = models.CharField(max_length=300, blank=True, default="")

    class Meta(CatalogEntity.Meta):
        abstract = False
        ordering = ["code", "id"]
        constraints = [
            models.UniqueConstraint(
                Lower(Trim("code")), "institution", name="re_campus_code_unique"
            ),
            models.CheckConstraint(condition=~models.Q(code=""), name="re_campus_code_present"),
        ]


class Building(CatalogEntity):
    campus = models.ForeignKey(Campus, on_delete=models.PROTECT, related_name="buildings")
    code = models.CharField(max_length=32)
    name = models.CharField(max_length=120)

    class Meta(CatalogEntity.Meta):
        abstract = False
        ordering = ["code", "id"]
        constraints = [
            models.UniqueConstraint(Lower(Trim("code")), "campus", name="re_building_code_unique"),
            models.CheckConstraint(condition=~models.Q(code=""), name="re_building_code_present"),
        ]


class Floor(CatalogEntity):
    building = models.ForeignKey(Building, on_delete=models.PROTECT, related_name="floors")
    code = models.CharField(max_length=32)
    name = models.CharField(max_length=120)
    sort_order = models.IntegerField(default=0)

    class Meta(CatalogEntity.Meta):
        abstract = False
        ordering = ["sort_order", "code", "id"]
        constraints = [
            models.UniqueConstraint(Lower(Trim("code")), "building", name="re_floor_code_unique"),
            models.UniqueConstraint(fields=["id", "building"], name="re_floor_building_pair"),
            models.CheckConstraint(condition=~models.Q(code=""), name="re_floor_code_present"),
            models.CheckConstraint(
                condition=models.Q(sort_order__gte=-1000, sort_order__lte=1000),
                name="re_floor_order_range",
            ),
        ]


class Office(CatalogEntity):
    building = models.ForeignKey(Building, on_delete=models.PROTECT, related_name="offices")
    floor = models.ForeignKey(Floor, on_delete=models.PROTECT, related_name="offices")
    identifier = models.CharField(max_length=32)
    description = models.CharField(max_length=500, blank=True, default="")

    class Meta(CatalogEntity.Meta):
        abstract = False
        ordering = ["floor__sort_order", "identifier", "id"]
        constraints = [
            models.UniqueConstraint(
                Lower(Trim("identifier")), "building", name="re_office_identifier_unique"
            ),
            models.CheckConstraint(
                condition=~models.Q(identifier=""), name="re_office_identifier_present"
            ),
        ]


type Entity = Institution | Campus | Building | Floor | Office
MODEL_TYPES: dict[
    str, type[Institution] | type[Campus] | type[Building] | type[Floor] | type[Office]
] = {
    "institution": Institution,
    "campus": Campus,
    "building": Building,
    "floor": Floor,
    "office": Office,
}
