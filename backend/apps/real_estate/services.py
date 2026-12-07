"""Atomic local administration. Locks always run from institution to building."""

import hashlib
import json
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID, uuid4

from django.core.exceptions import ValidationError
from django.db import connection, transaction

from apps.audit.models import AuditEvent
from apps.identity.authorization import identity_transaction

from .access import AuthenticatedContext, verify_context
from .models import MODEL_TYPES, Building, Campus, Entity, Floor, Institution, Office
from .queries import effectively_active, institution_for
from .validators import normalize_code, validate_text


@dataclass(frozen=True)
class LocalContext:
    correlation_id: UUID = field(default_factory=uuid4)


def digest(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode()
    ).hexdigest()


def record(
    entity: Entity, event: str, context: LocalContext | AuthenticatedContext, **metadata: Any
) -> None:
    if isinstance(context, AuthenticatedContext):
        verify_context(context, "", entity)
    AuditEvent.objects.create(
        event_type=f"real_estate.{event}",
        actor_id=context.access.actor_id if isinstance(context, AuthenticatedContext) else None,
        institution_id=institution_for(entity).id,
        entity_type=str(entity._meta.model_name),
        entity_id=entity.id,
        correlation_id=context.correlation_id,
        channel=context.access.channel
        if isinstance(context, AuthenticatedContext)
        else "local_admin",
        metadata={"outcome": "success", **metadata},
    )


def ancestors(entity: Entity) -> list[Entity]:
    if isinstance(entity, Institution):
        return [entity]
    parent = (
        entity.institution
        if isinstance(entity, Campus)
        else entity.campus
        if isinstance(entity, Building)
        else entity.building
    )
    return [*ancestors(parent), entity]


@contextmanager
def locked(entity: Entity, *, exclusive: bool = True) -> Iterator[Entity]:
    """Shared ancestor locks allow independent buildings to progress concurrently."""
    with transaction.atomic():
        chain = ancestors(entity)
        for item in chain:
            mode = (
                "UPDATE"
                if isinstance(item, Building) or (item == entity and exclusive)
                else "SHARE"
            )
            # Table identifiers are exclusively Django model metadata, never user input.
            table = connection.ops.quote_name(item._meta.db_table)
            with connection.cursor() as cursor:
                cursor.execute(f"SELECT id FROM {table} WHERE id = %s FOR {mode}", [item.id])
                if cursor.fetchone() is None:
                    raise ValidationError("La entidad ya no existe.")
        entity.refresh_from_db()
        yield entity


def require_active(entity: Entity) -> None:
    if not effectively_active(entity):
        raise ValidationError("La entidad o un ancestro está inactivo.")


def create_entity(
    kind: str,
    *,
    context: LocalContext | AuthenticatedContext,
    parent: Entity | None = None,
    **values: Any,
) -> Entity:
    if isinstance(context, AuthenticatedContext):
        verify_context(context, "real_estate.create", parent)
    if kind not in MODEL_TYPES:
        raise ValidationError("Tipo de entidad desconocido.")
    model = MODEL_TYPES[kind]
    expected = {"campus": Institution, "building": Campus, "floor": Building, "office": Floor}
    if kind != "institution" and not isinstance(parent, expected[kind]):
        raise ValidationError("La entidad superior no corresponde.")
    allowed = (
        {"identifier", "description", "is_active"}
        if kind == "office"
        else {"code", "name", "is_active"}
    )
    allowed |= {"address"} if kind == "campus" else {"sort_order"} if kind == "floor" else set()
    if set(values) - allowed:
        raise ValidationError("Campo no permitido.")
    key = "identifier" if kind == "office" else "code"
    values[key] = normalize_code(values.get(key))
    if kind != "office":
        values["name"] = validate_text(values.get("name"), limit=120)
    for text_field, limit in [("description", 500), ("address", 300)]:
        if text_field in values:
            values[text_field] = validate_text(values[text_field], limit=limit, required=False)
    if "is_active" in values and type(values["is_active"]) is not bool:
        raise ValidationError("El estado debe ser booleano.")
    if "sort_order" in values and (
        type(values["sort_order"]) is not int or not -1000 <= values["sort_order"] <= 1000
    ):
        raise ValidationError("Orden de piso fuera de rango.")

    def insert() -> Entity:
        if parent is not None:
            require_active(parent)
            values[
                {
                    "campus": "institution",
                    "building": "campus",
                    "floor": "building",
                    "office": "floor",
                }[kind]
            ] = parent
            if isinstance(parent, Floor):
                values["building_id"] = parent.building_id
        entity = model.objects.create(**values)
        record(entity, f"{kind}.created", context)
        entity.refresh_from_db()
        return entity

    if parent is None:
        with transaction.atomic():
            return insert()
    with locked(parent, exclusive=False):
        return insert()


def update_entity(
    entity: Entity, *, context: LocalContext | AuthenticatedContext, **changes: Any
) -> Entity:
    if isinstance(context, AuthenticatedContext):
        verify_context(context, "real_estate.update", entity)
    allowed = {"description"} if isinstance(entity, Office) else {"name"}
    allowed |= (
        {"address"}
        if isinstance(entity, Campus)
        else {"sort_order"}
        if isinstance(entity, Floor)
        else set()
    )
    if set(changes) - allowed:
        raise ValidationError(
            "Use una operación explícita para cambios de identidad, ubicación o estado."
        )
    with locked(entity):
        before: dict[str, Any] = {}
        after: dict[str, Any] = {}
        for key, value in changes.items():
            if key == "sort_order":
                if type(value) is not int or not -1000 <= value <= 1000:
                    raise ValidationError("Orden de piso fuera de rango.")
            else:
                value = validate_text(
                    value,
                    limit={"name": 120, "address": 300, "description": 500}[key],
                    required=key == "name",
                )
            if getattr(entity, key) != value:
                before[key], after[key] = getattr(entity, key), value
                setattr(entity, key, value)
        if after:
            entity.save(update_fields=[*after, "updated_at"])
            record(
                entity,
                "entity.updated",
                context,
                fields=sorted(after),
                before_hash=digest(before),
                after_hash=digest(after),
            )
        return entity


def set_status(
    entity: Entity, active: bool, *, context: LocalContext | AuthenticatedContext
) -> Entity:
    if isinstance(context, AuthenticatedContext):
        verify_context(context, "real_estate.change_status", entity)
    if type(active) is not bool:
        raise ValidationError("El estado debe ser booleano.")
    # Local catalog commands share the authorization lock with ticket creation.
    # Recheck the location after either a deactivation or a creation commits.
    with identity_transaction(institution_ids=[institution_for(entity).id]), locked(entity):
        if entity.is_active != active:
            entity.is_active = active
            entity.save(update_fields=["is_active", "updated_at"])
            record(
                entity,
                "entity.activated" if active else "entity.deactivated",
                context,
                old_active=not active,
                new_active=active,
            )
        return entity


def rename_office(
    office: Office, identifier: str, *, context: LocalContext | AuthenticatedContext
) -> Office:
    if isinstance(context, AuthenticatedContext):
        verify_context(context, "real_estate.rename_office", office)
    identifier = normalize_code(identifier)
    with locked(office):
        old = office.identifier
        if old != identifier:
            office.identifier = identifier
            office.save(update_fields=["identifier", "updated_at"])
            record(office, "office.renamed", context, old_code=old, new_code=identifier)
        return office


def move_office(
    office: Office, floor: Floor, *, context: LocalContext | AuthenticatedContext
) -> Office:
    if isinstance(context, AuthenticatedContext):
        verify_context(context, "real_estate.move_office", office)
        verify_context(context, "real_estate.move_office", floor)
    with locked(office):
        floor.refresh_from_db()
        if office.building_id != floor.building_id:
            raise ValidationError("El movimiento debe permanecer en el mismo edificio.")
        require_active(floor)
        if office.floor_id != floor.id:
            old = str(office.floor_id)
            office.floor = floor
            office.save(update_fields=["floor", "updated_at"])
            record(office, "office.moved", context, old_floor=old, new_floor=str(floor.id))
        return office
