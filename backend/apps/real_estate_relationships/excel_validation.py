"""Pure staged validation: no business writes occur during dry-run."""

from collections import defaultdict
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.core.validators import validate_email

from apps.identity.directory import phone
from apps.real_estate.validators import validate_text

from .services import period, stable_reference
from .workbooks import CHOICES, SCHEMAS

LIMITS = {
    "first_name": 100,
    "last_name": 150,
    "email": 254,
    "primary_phone": 32,
    "legal_name": 200,
    "trade_name": 200,
    "tax_identifier": 12,
    "administrative_reference": 120,
    "primary_specialty": 32,
    "office": 32,
    "identifier": 32,
    "floor": 32,
    "description": 500,
}


def parse_date(value: str) -> datetime:
    try:
        result = datetime.fromisoformat(value)
    except ValueError as exc:
        raise ValidationError("Use una fecha ISO 8601 con zona horaria explícita.") from exc
    if result.tzinfo is None:
        raise ValidationError("La fecha requiere zona horaria explícita.")
    return result.astimezone(UTC)


def normalize_row(mode: str, row: dict[str, Any], before: dict[str, Any] | None) -> dict[str, Any]:
    values: dict[str, Any] = {}
    for key, _, required in SCHEMAS[mode].columns:
        raw = row.get(key)
        if raw is None or raw == "":
            if required:
                raise ValidationError("Falta un campo obligatorio.")
            values[key] = before.get(key, "") if before else ""
            continue
        if key == "percentage":
            try:
                number = Decimal(str(raw))
                if (
                    not number.is_finite()
                    or not 0 < number <= 100
                    or not isinstance(number.as_tuple().exponent, int)
                    or int(number.as_tuple().exponent) < -4
                ):
                    raise ValueError
            except (ValueError, InvalidOperation, TypeError) as exc:
                raise ValidationError(
                    "Porcentaje: mayor que cero, máximo 100 y hasta cuatro decimales."
                ) from exc
            values[key] = format(number.normalize(), "f")
            continue
        text = validate_text(raw, limit=LIMITS.get(key, 80))
        if key in CHOICES:
            if text not in CHOICES[key]:
                raise ValidationError("Un valor no pertenece al catálogo permitido.")
        elif key in {"starts_at", "ends_at"}:
            text = parse_date(text).isoformat()
        elif key in {"reference", "person", "owner", "legal_entity", "representation"}:
            text = stable_reference(text)
        elif key == "building":
            try:
                text = str(UUID(text))
            except ValueError as exc:
                raise ValidationError("La torre requiere su UUID del catálogo autorizado.") from exc
        elif key in {"primary_specialty", "specialty", "tax_identifier"}:
            text = text.upper()
        elif key == "email":
            validate_email(text)
            text = text.lower()
        elif key == "primary_phone":
            text = phone(text)
        values[key] = text
    if "starts_at" in values:
        period(
            parse_date(values["starts_at"]),
            parse_date(values["ends_at"]) if values["ends_at"] else None,
        )
    return values


def overlapping(a: dict[str, Any], b: dict[str, Any]) -> bool:
    return (not a["ends_at"] or parse_date(b["starts_at"]) < parse_date(a["ends_at"])) and (
        not b["ends_at"] or parse_date(a["starts_at"]) < parse_date(b["ends_at"])
    )


def relationship_errors(state: dict[str, Any]) -> list[tuple[str, str, str]]:
    errors: list[tuple[str, str, str]] = []
    for mode, group_fields in (
        ("ownership", ("building", "office", "owner_type", "owner")),
        ("occupants", ("building", "office", "person")),
        ("representatives", ("legal_entity", "person")),
    ):
        groups: dict[tuple[str, ...], list[dict[str, Any]]] = defaultdict(list)
        for row in state[mode].values():
            if row.get("is_active", True):
                groups[tuple(row[key] for key in group_fields)].append(row)
        for values in groups.values():
            values.sort(key=lambda row: parse_date(row["starts_at"]))
            for i, row in enumerate(values):
                for other in values[i + 1 :]:
                    if overlapping(row, other):
                        errors.extend(
                            (
                                mode,
                                value["reference"],
                                "Periodos incompatibles para la misma relación.",
                            )
                            for value in (row, other)
                        )
    offices: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for owner in state["ownership"].values():
        if owner.get("is_active", True):
            offices[(owner["building"], owner["office"])].append(owner)
    for owners in offices.values():
        for instant in {parse_date(owner["starts_at"]) for owner in owners}:
            current = [
                owner
                for owner in owners
                if parse_date(owner["starts_at"]) <= instant
                and (not owner["ends_at"] or instant < parse_date(owner["ends_at"]))
            ]
            if sum(Decimal(owner["percentage"]) for owner in current if owner["percentage"]) > 100:
                errors.extend(
                    (
                        "ownership",
                        owner["reference"],
                        "Los porcentajes informados superan 100 en un periodo.",
                    )
                    for owner in current
                )
    for occupancy in state["occupants"].values():
        if not occupancy.get("is_active", True) or occupancy["occupancy_type"] != "OWNER_OCCUPANT":
            continue
        owners = sorted(
            (
                owner
                for owner in offices.get((occupancy["building"], occupancy["office"]), [])
                if owner["owner_type"] == "PERSON" and owner["owner"] == occupancy["person"]
            ),
            key=lambda row: parse_date(row["starts_at"]),
        )
        cursor = parse_date(occupancy["starts_at"])
        end = (
            parse_date(occupancy["ends_at"])
            if occupancy["ends_at"]
            else datetime.max.replace(tzinfo=UTC)
        )
        for owner in owners:
            if parse_date(owner["starts_at"]) > cursor:
                break
            owner_end = (
                parse_date(owner["ends_at"])
                if owner["ends_at"]
                else datetime.max.replace(tzinfo=UTC)
            )
            cursor = max(cursor, owner_end)
        if cursor < end:
            errors.append(
                (
                    "occupants",
                    occupancy["reference"],
                    "La ocupación como propietario requiere titularidad durante todo su periodo.",
                )
            )
    for representation in state["representatives"].values():
        if not representation.get("is_active", True):
            continue
        reference = representation["reference"]
        powers, selected = (
            state["powers"].get(reference, set()),
            state["scope"].get(reference, set()),
        )
        if (
            not powers
            or (representation["scope_kind"] == "SELECTED" and not selected)
            or (representation["scope_kind"] == "ALL" and selected)
        ):
            errors.append(
                (
                    "representatives",
                    reference,
                    "La representación requiere facultades y ámbito explícitos compatibles.",
                )
            )
        # Existing historical representations survive a later end of legal ownership.
        if representation.get("id"):
            continue
        owned = {
            (owner["building"], owner["office"])
            for owner in state["ownership"].values()
            if owner.get("is_active", True)
            and owner["owner_type"] == "LEGAL_ENTITY"
            and owner["owner"] == representation["legal_entity"]
            and overlapping(owner, representation)
        }
        if not owned or selected - owned:
            errors.append(
                (
                    "representatives",
                    reference,
                    "La persona moral no tiene titularidad compatible con el ámbito solicitado.",
                )
            )
    return errors
