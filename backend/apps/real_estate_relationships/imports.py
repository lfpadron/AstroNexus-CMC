"""Encrypted server-owned uploads, immutable plans, and atomic dependency application."""

import base64
import hashlib
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, cast
from uuid import UUID, uuid4

from cryptography.fernet import InvalidToken
from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from apps.identity.authorization import AccessContext, authorized, require_permission
from apps.identity.crypto import decrypt, encrypt
from apps.identity.local_files import private_directory, private_write
from apps.identity.real_estate import private_workbook
from apps.real_estate import excel as office_excel
from apps.real_estate.access import access_transaction
from apps.real_estate.models import Building, Institution, Office
from apps.real_estate.services import locked

from . import services
from .audit import fingerprint, registry_event
from .excel_plan import MAIN_MODES, build_plan, office_payload
from .excel_validation import parse_date
from .history import record_revision
from .history import snapshot as history_snapshot
from .models import RegistryImportReview
from .workbooks import MODE_SHEETS, SCHEMAS

MODE_PERMISSIONS = {
    "persons": ("registry.create_person", "registry.update_person"),
    "legal_entities": ("legal_entity.manage",),
    "ownership": ("ownership.manage",),
    "representatives": ("representation.manage",),
    "occupants": ("occupancy.manage",),
}


def require_mode(
    context: AccessContext, mode: str, building_id: UUID | None, *, recent: bool
) -> None:
    if mode not in MODE_SHEETS:
        raise ValidationError("Modalidad de importación desconocida.")
    require_permission(context, "registry.import", recent=recent)
    for group in MAIN_MODES if mode == "integral" else [mode]:
        for permission in MODE_PERMISSIONS[group]:
            require_permission(context, permission, recent=recent)
    if mode == "integral":
        if not building_id:
            raise ValidationError("Seleccione una torre para la importación integral.")
        Building.objects.get(id=building_id, campus__institution_id=context.institution_id)
        require_permission(context, "real_estate.import", building_id=building_id, recent=recent)


@contextmanager
def import_transaction(
    context: AccessContext, mode: str, building_id: UUID | None, *, recent: bool = True
) -> Iterator[None]:
    with authorized(context, "registry.import", recent=recent):
        require_mode(context, mode, building_id, recent=recent)
        # The institution row precedes catalog descendants. This also serializes
        # local F1.1 catalog writers, which do not use identity advisory locks.
        with locked(Institution.objects.get(id=context.institution_id)):
            yield


def upload_path(identifier: UUID) -> Path:
    directory = Path(settings.IDENTITY_PRIVATE_ROOT) / "registry-imports"
    private_directory(directory)
    return directory / f"{identifier}.enc"


def prepare_import(
    context: AccessContext, mode: str, data: bytes, *, building_id: UUID | None = None
) -> RegistryImportReview:
    if len(data) > office_excel.MAX_FILE:
        raise ValidationError("El archivo excede 5 MiB.")
    identifier = uuid4()
    path = upload_path(identifier)
    try:
        with import_transaction(context, mode, building_id):
            plan, _, _, _ = build_plan(context, mode, data, building_id)
            expires = timezone.now() + timedelta(seconds=settings.IDENTITY_UPLOAD_TTL)
            review = RegistryImportReview.objects.create(
                id=identifier,
                user_id=context.actor_id,
                institution_id=context.institution_id,
                building_id=building_id,
                mode=mode,
                file_hash=hashlib.sha256(data).hexdigest(),
                plan=plan,
                expires_at=expires,
            )
            private_write(path, encrypt(base64.b64encode(data).decode("ascii")).encode("ascii"))
            return review
    except Exception:
        path.unlink(missing_ok=True)
        raise


def reviewed_import(
    context: AccessContext, identifier: UUID, *, usable: bool = True
) -> RegistryImportReview:
    review = RegistryImportReview.objects.filter(
        id=identifier, user_id=context.actor_id, institution_id=context.institution_id
    ).first()
    if review is None:
        raise PermissionDenied("Revisión fuera del ámbito autorizado.")
    require_mode(context, review.mode, review.building_id, recent=False)
    if usable and (review.consumed_at or review.purged_at or review.expires_at <= timezone.now()):
        raise ValidationError("La revisión venció o ya se aplicó. Cargue el archivo nuevamente.")
    return review


def upload_data(review: RegistryImportReview) -> bytes:
    try:
        data = base64.b64decode(
            decrypt(upload_path(review.id).read_text(encoding="ascii")), validate=True
        )
    except (OSError, ValueError, InvalidToken) as exc:
        raise ValidationError("El archivo privado no está disponible; repita la carga.") from exc
    if hashlib.sha256(data).hexdigest() != review.file_hash:
        raise ValidationError("El archivo privado cambió; repita la carga.")
    return data


def checked_plan(
    context: AccessContext, review: RegistryImportReview
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, list[dict[str, Any]]]]:
    current, before, staged, raw = build_plan(
        context, review.mode, upload_data(review), review.building_id
    )
    if (
        current["plan_hash"] != review.plan.get("plan_hash")
        or current["file_hash"] != review.file_hash
    ):
        raise ValidationError(
            "El contexto o los datos cambiaron desde la simulación. Repita la carga y revisión."
        )
    return current, before, staged, raw


def readable_review(
    context: AccessContext, identifier: UUID
) -> tuple[RegistryImportReview, list[dict[str, Any]]]:
    review = reviewed_import(context, identifier)
    with import_transaction(context, review.mode, review.building_id, recent=False):
        review = reviewed_import(context, identifier)
        plan, before, staged, raw = checked_plan(context, review)
        differences = []
        indexed = {(item["sheet"], item["row"]): item for item in plan["rows"]}
        for group, rows in raw.items():
            for row in rows:
                entry = indexed[(SCHEMAS[group].title, row["row"])]
                reference = row.get("reference")
                normalized = reference.strip().upper() if isinstance(reference, str) else ""
                previous = before.get(group, {}).get(normalized, {})
                after = staged.get(group, {}).get(normalized, row)
                if group == "offices":
                    office_key = (
                        str(review.building_id),
                        str(row.get("identifier", "")).strip().upper(),
                    )
                    previous = before["offices"].get(office_key, {})
                    after = staged["offices"].get(office_key, row)
                differences.append(
                    {
                        **entry,
                        "fields": [
                            {
                                "label": label,
                                "before": previous.get(key, ""),
                                "after": after.get(key, ""),
                            }
                            for key, label, _ in SCHEMAS[group].columns
                        ],
                    }
                )
        return review, differences


def apply_staged(
    context: AccessContext,
    plan: dict[str, Any],
    before: dict[str, Any],
    staged: dict[str, Any],
    raw: dict[str, list[dict[str, Any]]],
) -> None:
    entries = {(item["sheet"], item["row"]): item for item in plan["rows"]}
    if "offices" in raw:
        building = Building.objects.get(id=plan["building_id"])
        with (
            access_transaction(context, "real_estate.import", building_id=building.id) as audit,
            private_workbook(office_payload(building, raw["offices"])) as path,
        ):
            office_excel.apply_import(building, path, plan["office_plan"], context=audit)
    offices = {
        (str(item.building_id), item.identifier): item.id
        for item in Office.objects.filter(building__campus__institution_id=context.institution_id)
    }
    # Auxiliary specialties can add to an existing person without repeating their primary data.
    person_references = {
        services.stable_reference(row["reference"]) for row in raw.get("persons", [])
    }
    person_references.update(
        services.stable_reference(row["person"]) for row in raw.get("specialties", [])
    )
    for reference in sorted(person_references):
        row = staged["persons"][reference]
        if before["persons"].get(reference) == row and before["additional"].get(
            reference, set()
        ) == staged["additional"].get(reference, set()):
            continue
        person = services.save_person(
            context,
            reference=reference,
            first_name=row["first_name"],
            last_name=row["last_name"],
            email=row["email"],
            primary_phone=row["primary_phone"],
            is_doctor=row["is_doctor"] == "Sí",
            is_owner=row["is_owner"] == "Sí",
            is_active=row["is_active"] == "Sí",
            primary_specialty_id=UUID(staged["specialties"][row["primary_specialty"]]["id"])
            if row["primary_specialty"]
            else None,
            additional_specialty_ids=[
                UUID(staged["specialties"][code]["id"])
                for code in sorted(staged["additional"].get(reference, set()))
            ],
            identifier=UUID(row["id"]) if row.get("id") else None,
        )
        row["id"] = str(person.id)
    for group in MAIN_MODES[1:]:
        for source in raw.get(group, []):
            entry = entries[(SCHEMAS[group].title, source["row"])]
            reference = services.stable_reference(source["reference"])
            row = staged[group][reference]
            if entry["action"] == "UNCHANGED":
                continue
            if group == "legal_entities":
                entity = services.save_legal_entity(
                    context,
                    **{
                        key: row[key]
                        for key in (
                            "reference",
                            "legal_name",
                            "trade_name",
                            "tax_identifier",
                            "email",
                            "primary_phone",
                        )
                    },
                    is_active=row["is_active"] == "Sí",
                    identifier=UUID(row["id"]) if row.get("id") else None,
                )
                row["id"] = str(entity.id)
                continue
            if row.get("id"):
                kind = {
                    "ownership": "ownership",
                    "representatives": "representation",
                    "occupants": "occupancy",
                }[group]
                model, _, event = services.RELATIONSHIPS[kind]
                item = cast(Any, model).objects.get(
                    id=row["id"], institution_id=context.institution_id
                )
                previous_hash = fingerprint(item)
                prior = history_snapshot(item)
                item.administrative_reference = row["administrative_reference"]
                item.reason = (
                    "Referencia administrativa actualizada mediante importación confirmada"
                )
                item.full_clean()
                item.save()
                record_revision(context, item, prior)
                registry_event(
                    context,
                    event + (".changed" if kind == "representation" else ".corrected"),
                    item,
                    before_hash=previous_hash,
                    after_hash=fingerprint(item),
                )
                continue
            values = {
                "reference": reference,
                "starts_at": parse_date(row["starts_at"]),
                "ends_at": parse_date(row["ends_at"]) if row["ends_at"] else None,
                "administrative_reference": row["administrative_reference"],
                "reason": "Importación administrativa confirmada",
            }
            if group == "ownership":
                services.create_ownership(
                    context,
                    **values,
                    office_id=offices[(row["building"], row["office"])],
                    person_id=UUID(staged["persons"][row["owner"]]["id"])
                    if row["owner_type"] == "PERSON"
                    else None,
                    legal_entity_id=UUID(staged["legal_entities"][row["owner"]]["id"])
                    if row["owner_type"] == "LEGAL_ENTITY"
                    else None,
                    percentage=Decimal(row["percentage"]) if row["percentage"] else None,
                    historical=bool(
                        row["ends_at"] and parse_date(row["ends_at"]) <= timezone.now()
                    ),
                )
            elif group == "representatives":
                services.create_representation(
                    context,
                    **values,
                    person_id=UUID(staged["persons"][row["person"]]["id"]),
                    legal_entity_id=UUID(staged["legal_entities"][row["legal_entity"]]["id"]),
                    scope_kind=row["scope_kind"],
                    powers=sorted(staged["powers"][reference]),
                    office_ids=[
                        offices[key] for key in sorted(staged["scope"].get(reference, set()))
                    ],
                )
            else:
                services.create_occupancy(
                    context,
                    **values,
                    office_id=offices[(row["building"], row["office"])],
                    person_id=UUID(staged["persons"][row["person"]]["id"]),
                    occupancy_type=row["occupancy_type"],
                    historical=bool(
                        row["ends_at"] and parse_date(row["ends_at"]) <= timezone.now()
                    ),
                )


def apply_review(context: AccessContext, identifier: UUID, *, confirmed: bool) -> dict[str, Any]:
    if not confirmed:
        raise ValidationError("Confirme expresamente la aplicación de la simulación revisada.")
    initial = reviewed_import(context, identifier)
    with import_transaction(context, initial.mode, initial.building_id):
        review = reviewed_import(context, identifier)
        plan, before, staged, raw = checked_plan(context, review)
        if not plan["applicable"]:
            raise ValidationError(
                "La simulación contiene errores; corrija el archivo antes de aplicar."
            )
        apply_staged(context, plan, before, staged, raw)
        review.consumed_at = timezone.now()
        review.save(update_fields=["consumed_at", "updated_at"])
        registry_event(
            context,
            "import.applied",
            review,
            file_hash=review.file_hash,
            plan_hash=plan["plan_hash"],
        )
        return {
            "review_id": str(review.id),
            "counts": plan["counts"],
            "counts_by_sheet": plan["counts_by_sheet"],
            "file_hash": review.file_hash,
        }
