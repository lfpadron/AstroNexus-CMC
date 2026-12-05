"""Authenticated capability around the existing local catalog primitives."""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from uuid import UUID

from django.core.exceptions import PermissionDenied

from apps.identity.authorization import AccessContext, authorized

from .models import Building, Entity, Floor, Office
from .queries import institution_for


@dataclass(frozen=True)
class AuthenticatedContext:
    access: AccessContext

    @property
    def correlation_id(self) -> UUID:
        return self.access.correlation_id


_capability: ContextVar[tuple[AccessContext, str, UUID | None] | None] = ContextVar(
    "real_estate_capability", default=None
)


def building_for(entity: Entity) -> UUID | None:
    if isinstance(entity, Building):
        return entity.id
    if isinstance(entity, Floor | Office):
        return entity.building_id
    return None


@contextmanager
def access_transaction(
    context: AccessContext,
    permission: str,
    *,
    building_id: UUID | None = None,
) -> Iterator[AuthenticatedContext]:
    with authorized(context, permission, building_id=building_id):
        token = _capability.set((context, permission, building_id))
        try:
            yield AuthenticatedContext(context)
        finally:
            _capability.reset(token)


def verify_context(context: AuthenticatedContext, permission: str, entity: Entity | None) -> None:
    current = _capability.get()
    if not current or current[0] != context.access:
        raise PermissionDenied("La operación requiere autorización transaccional.")
    delegated = current[1] == "real_estate.import" and permission in {
        "real_estate.create",
        "real_estate.update",
        "real_estate.change_status",
    }
    if permission and current[1] != permission and not delegated:
        raise PermissionDenied("La operación excede el permiso autorizado.")
    if entity is None or institution_for(entity).id != context.access.institution_id:
        raise PermissionDenied("Entidad fuera de la institución autorizada.")
    if current[2] is not None and building_for(entity) != current[2]:
        raise PermissionDenied("Entidad fuera del edificio autorizado.")
