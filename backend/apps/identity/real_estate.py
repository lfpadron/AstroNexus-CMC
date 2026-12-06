"""Authorized catalog gateway and protected, server-owned Excel review receipts."""

import base64
import hashlib
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path
from typing import Any, cast
from uuid import UUID, uuid4

from cryptography.fernet import InvalidToken
from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import QuerySet
from django.utils import timezone

from apps.real_estate import excel, services
from apps.real_estate.access import access_transaction, building_for
from apps.real_estate.models import MODEL_TYPES, Building, Entity, Floor, Office

from .authorization import AccessContext, identity_transaction, require_permission
from .crypto import decrypt, encrypt
from .local_files import private_directory, private_write
from .models import ImportReview


def scoped_query(
    context: AccessContext, kind: str, *, permission: str = "real_estate.view"
) -> QuerySet[Any]:
    scope = require_permission(context, permission, collection=True, recent=False)
    if kind not in MODEL_TYPES:
        raise ValidationError("Tipo de entidad desconocido.")
    query: QuerySet[Any] = MODEL_TYPES[kind].objects.all()
    lookup = {
        "institution": "id",
        "campus": "institution_id",
        "building": "campus__institution_id",
        "floor": "building__campus__institution_id",
        "office": "building__campus__institution_id",
    }[kind]
    query = query.filter(**{lookup: context.institution_id})
    if not scope.unrestricted:
        if kind == "institution":
            query = query.filter(campuses__buildings__id__in=scope.buildings)
        elif kind == "campus":
            query = query.filter(buildings__id__in=scope.buildings)
        else:
            query = query.filter(
                **{"id__in" if kind == "building" else "building_id__in": scope.buildings}
            )
    return query.distinct()


def entity(context: AccessContext, kind: str, identifier: UUID) -> Entity:
    return cast(Entity, scoped_query(context, kind).get(id=identifier))


def create(
    context: AccessContext, kind: str, parent_kind: str, parent_id: UUID, **values: Any
) -> Entity:
    parent = entity(context, parent_kind, parent_id)
    with access_transaction(
        context, "real_estate.create", building_id=building_for(parent)
    ) as audit:
        parent.refresh_from_db()
        return services.create_entity(kind, parent=parent, context=audit, **values)


def modify(
    context: AccessContext, kind: str, entity_id: UUID, action: str, **values: Any
) -> Entity:
    target = entity(context, kind, entity_id)
    permissions = {
        "update": "real_estate.update",
        "status": "real_estate.change_status",
        "rename": "real_estate.rename_office",
        "move": "real_estate.move_office",
    }
    if action not in permissions:
        raise ValidationError("Operación inmobiliaria desconocida.")
    with access_transaction(
        context, permissions[action], building_id=building_for(target)
    ) as audit:
        if action == "update":
            return services.update_entity(target, context=audit, **values)
        if action == "status":
            return services.set_status(target, values["active"], context=audit)
        if not isinstance(target, Office):
            raise ValidationError("Esta operación requiere un consultorio.")
        if action == "rename":
            return services.rename_office(target, values["identifier"], context=audit)
        floor = Floor.objects.get(id=values["floor_id"], building_id=target.building_id)
        return services.move_office(target, floor, context=audit)


@contextmanager
def private_workbook(data: bytes | None = None) -> Iterator[Path]:
    directory = Path(settings.IDENTITY_PRIVATE_ROOT) / "work"
    private_directory(directory)
    path = directory / f"{uuid4()}.xlsx"
    if data is not None:
        private_write(path, data)
    try:
        yield path
    finally:
        path.unlink(missing_ok=True)


def upload_path(identifier: UUID) -> Path:
    # UUID is generated on the server. Neither a client filename nor path is accepted.
    directory = Path(settings.IDENTITY_PRIVATE_ROOT) / "imports"
    private_directory(directory)
    return directory / f"{identifier}.enc"


def prepare_import(
    context: AccessContext, building_id: UUID, data: bytes, *, clear_blank: bool = False
) -> ImportReview:
    if len(data) > excel.MAX_FILE:
        raise ValidationError("El archivo excede 5 MiB.")
    building = Building.objects.get(id=building_id, campus__institution_id=context.institution_id)
    review_id = uuid4()
    path = upload_path(review_id)
    try:
        with access_transaction(context, "real_estate.import", building_id=building_id):
            with private_workbook(data) as workbook:
                plan = excel.dry_run(building, workbook, clear_blank=clear_blank)
            review = ImportReview.objects.create(
                id=review_id,
                user_id=context.actor_id,
                institution_id=context.institution_id,
                building=building,
                file_hash=hashlib.sha256(data).hexdigest(),
                plan=plan,
                expires_at=timezone.now() + timedelta(seconds=settings.IDENTITY_UPLOAD_TTL),
            )
            private_write(path, encrypt(base64.b64encode(data).decode("ascii")).encode("ascii"))
        return review
    except Exception:
        # A failed transaction must not leave its unowned temporary upload behind.
        path.unlink(missing_ok=True)
        raise


def reviewed_import(context: AccessContext, identifier: UUID) -> ImportReview:
    review = ImportReview.objects.filter(
        id=identifier, user_id=context.actor_id, institution_id=context.institution_id
    ).first()
    if review is None:
        raise PermissionDenied("Revisión fuera del ámbito autorizado.")
    require_permission(context, "real_estate.import", building_id=review.building_id, recent=False)
    if review.consumed_at or review.purged_at or review.expires_at <= timezone.now():
        raise ValidationError("La revisión venció o ya se aplicó. Cargue el archivo nuevamente.")
    return review


def upload_data(review: ImportReview) -> bytes:
    try:
        data = base64.b64decode(
            decrypt(upload_path(review.id).read_text(encoding="ascii")), validate=True
        )
    except (OSError, ValueError, InvalidToken) as exc:
        raise ValidationError("El archivo temporal no está disponible; repita la carga.") from exc
    if hashlib.sha256(data).hexdigest() != review.file_hash:
        raise ValidationError("El archivo temporal cambió; repita la carga.")
    return data


def readable_review(
    context: AccessContext, identifier: UUID
) -> tuple[ImportReview, list[dict[str, Any]]]:
    with identity_transaction(
        user_ids=[context.actor_id], institution_ids=[context.institution_id]
    ):
        review = reviewed_import(context, identifier)
        with services.locked(review.building):
            if review.plan.get("context_hash") != services.digest(excel.snapshot(review.building)):
                raise ValidationError(
                    "El catálogo cambió desde el dry-run; repita la carga y revisión."
                )
            return review, review_differences(review)


def review_differences(review: ImportReview) -> list[dict[str, Any]]:
    data = upload_data(review)
    with private_workbook(data) as path:
        try:
            _, rows = excel.read_xlsx(path)
        except ValidationError:
            rows = []
    entries = {row["row"]: row for row in review.plan["rows"]}
    offices = {
        office.identifier: office
        for office in Office.objects.filter(building_id=review.building_id)
    }
    differences = []
    for row in rows:
        if row.number not in entries:
            continue
        entry, before = entries[row.number], offices.get(row.identifier)
        after_description = (
            row.description
            if row.description or review.plan["clear_blank"] or not before
            else before.description
        )
        differences.append(
            {
                "row": row.number,
                "identifier": row.identifier,
                "floor": row.floor,
                "action": entry["action"],
                "error": entry.get("error", ""),
                "before_description": before.description if before else "—",
                "after_description": after_description,
                "before_active": before.is_active if before else None,
                "after_active": row.active,
            }
        )
    return differences


def apply_review(context: AccessContext, identifier: UUID) -> dict[str, Any]:
    review = reviewed_import(context, identifier)
    with access_transaction(context, "real_estate.import", building_id=review.building_id) as audit:
        review = ImportReview.objects.select_for_update().get(id=review.id)
        if review.consumed_at or review.expires_at <= timezone.now() or review.purged_at:
            raise ValidationError("La revisión ya no es aplicable.")
        if not review.plan.get("applicable") or review.plan.get("file_hash") != review.file_hash:
            raise ValidationError(
                "El dry-run contiene errores; corrija el archivo antes de aplicar."
            )
        with private_workbook(upload_data(review)) as workbook:
            result = excel.apply_import(
                review.building,
                workbook,
                review.plan,
                clear_blank=review.plan["clear_blank"],
                context=audit,
            )
        review.consumed_at = timezone.now()
        review.save(update_fields=["consumed_at", "updated_at"])
        return result


def export(
    context: AccessContext, building_id: UUID, *, template: bool = False, compatible: bool = True
) -> bytes:
    building = Building.objects.get(id=building_id, campus__institution_id=context.institution_id)
    with access_transaction(context, "real_estate.export", building_id=building.id) as audit:
        with services.locked(building), private_workbook() as path:
            if template:
                excel.write_template(path, list(building.floors.values_list("code", "name")))
                count = 0
            else:
                count = excel.export_offices(
                    path,
                    filters={
                        "institution": str(context.institution_id),
                        "building": str(building.id),
                    },
                    compatible=compatible,
                )
            data = path.read_bytes()
        services.record(
            building,
            "template.generated" if template else "export.completed",
            audit,
            **(
                {}
                if template
                else {"file_hash": hashlib.sha256(data).hexdigest(), "created": count}
            ),
        )
        return data
