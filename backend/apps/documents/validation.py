"""Closed policy and draft schemas; publication dates and document periods are independent."""

import calendar
import hashlib
import json
import re
from datetime import date, datetime
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import MODALITIES

DIMENSIONS = (
    "institution",
    "campuses",
    "buildings",
    "floors",
    "offices",
    "roles",
    "relationships",
    "committee",
    "administrative",
)
DEFAULT_POLICY: dict[str, Any] = {
    "description": "",
    "formats": ["PDF"],
    "modality": "VERSIONED",
    "approval_required": True,
    "separation_required": True,
    "tracking_allowed": True,
    "acknowledgement_allowed": True,
    "history_allowed": True,
    "text_search": True,
    "max_file_bytes": 25 * 1024 * 1024,
    "audience_dimensions": list(DIMENSIONS),
    "publish_roles": ["PUBLISHER"],
    "revoke_roles": ["DOCUMENT_CUSTODIAN"],
}


def digest(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def text(value: object, maximum: int, *, required: bool = True) -> str:
    if (
        not isinstance(value, str)
        or len(value.strip()) > maximum
        or any(ord(c) < 32 and c not in "\n\t" for c in value)
    ):
        raise ValidationError("El texto contiene caracteres o una longitud no permitidos.")
    result = value.strip()
    if required and not result:
        raise ValidationError("Complete los campos obligatorios.")
    return result


def policy_data(value: object) -> dict[str, Any]:
    from apps.identity.policy import ROLE_GRANTS

    if not isinstance(value, dict) or value.keys() != DEFAULT_POLICY.keys():
        raise ValidationError("La política requiere exactamente los campos definidos.")
    result = dict(value)
    result["description"] = text(result["description"], 1000, required=False)
    for key in (
        "approval_required",
        "separation_required",
        "tracking_allowed",
        "acknowledgement_allowed",
        "history_allowed",
        "text_search",
    ):
        if type(result[key]) is not bool:
            raise ValidationError("Las opciones de política deben ser booleanas.")
    if result["modality"] not in MODALITIES:
        raise ValidationError("Seleccione una modalidad documental definida.")
    if (
        result["separation_required"]
        and not result["approval_required"]
        or result["acknowledgement_allowed"]
        and not result["tracking_allowed"]
    ):
        raise ValidationError(
            "La separación requiere aprobación y la confirmación requiere control de consultas."
        )
    if (
        type(result["max_file_bytes"]) is not int
        or not 1024 <= result["max_file_bytes"] <= 25 * 1024 * 1024
    ):
        raise ValidationError("El máximo por archivo debe estar entre 1 KiB y 25 MiB.")
    for key, choices in (
        ("formats", {"PDF", "XLSX"}),
        ("audience_dimensions", set(DIMENSIONS)),
        ("publish_roles", set(ROLE_GRANTS) - {"SYSTEM_ADMIN"}),
        ("revoke_roles", set(ROLE_GRANTS) - {"SYSTEM_ADMIN"}),
    ):
        values = result[key]
        if (
            not isinstance(values, list)
            or not values
            or any(not isinstance(item, str) for item in values)
            or len(set(values)) != len(values)
            or set(values) - choices
        ):
            raise ValidationError("La política incluye opciones vacías, duplicadas o no definidas.")
        result[key] = sorted(values)
    return result


def period_data(kind: str, start: date | None, end: date | None, modality: str) -> None:
    if not kind and start is None and end is None:
        if modality == "PERIODIC":
            raise ValidationError("Los documentos periódicos requieren un periodo.")
        return
    if kind not in {"MONTH", "QUARTER", "YEAR", "RANGE"} or not start or not end or start > end:
        raise ValidationError("El periodo documental no es válido.")
    if kind == "MONTH" and (
        start.day != 1
        or end != date(start.year, start.month, calendar.monthrange(start.year, start.month)[1])
    ):
        raise ValidationError("El periodo mensual debe abarcar un mes completo.")
    if kind == "QUARTER" and (
        start.day != 1
        or start.month not in {1, 4, 7, 10}
        or end
        != date(start.year, start.month + 2, calendar.monthrange(start.year, start.month + 2)[1])
    ):
        raise ValidationError("El periodo trimestral debe abarcar un trimestre completo.")
    if kind == "YEAR" and (start != date(start.year, 1, 1) or end != date(start.year, 12, 31)):
        raise ValidationError("El periodo anual debe abarcar un año completo.")


def instant(value: object) -> datetime | None:
    if value in (None, ""):
        return None
    if not isinstance(value, str):
        raise ValidationError("La fecha debe incluir su zona horaria.")
    try:
        result = datetime.fromisoformat(value)
    except ValueError as exc:
        raise ValidationError("La fecha no es válida.") from exc
    if timezone.is_naive(result):
        raise ValidationError("La fecha debe incluir su zona horaria.")
    return result


def audience_shape(value: object, policy: dict[str, Any]) -> list[dict[str, Any]]:
    from apps.identity.policy import ROLE_GRANTS

    if not isinstance(value, list) or not 1 <= len(value) <= 20:
        raise ValidationError("Defina entre uno y veinte grupos explícitos de audiencia.")
    result: list[dict[str, Any]] = []
    for group in value:
        if (
            not isinstance(group, dict)
            or not group
            or group.keys() - set(policy["audience_dimensions"])
        ):
            raise ValidationError("La audiencia incluye dimensiones no permitidas.")
        normalized: dict[str, Any] = {}
        for key, items in group.items():
            if key in {"institution", "committee", "administrative"}:
                if items is not True:
                    raise ValidationError(
                        "Las dimensiones generales deben seleccionarse explícitamente."
                    )
                normalized[key] = True
                continue
            if (
                not isinstance(items, list)
                or not 1 <= len(items) <= 1000
                or any(not isinstance(item, str) for item in items)
                or len(set(items)) != len(items)
            ):
                raise ValidationError(
                    "Seleccione valores distintos y no vacíos para cada dimensión."
                )
            if key == "roles":
                if set(items) - ROLE_GRANTS.keys() or "SYSTEM_ADMIN" in items:
                    raise ValidationError("El rol técnico no constituye una audiencia documental.")
            elif key == "relationships":
                if set(items) - {"OWNER", "OCCUPANT", "REPRESENTATIVE"}:
                    raise ValidationError("La relación de audiencia no está definida.")
            else:
                try:
                    items = [str(UUID(item)) for item in items]
                except ValueError as exc:
                    raise ValidationError(
                        "La audiencia contiene identificadores no válidos."
                    ) from exc
            normalized[key] = sorted(items)
        result.append(normalized)
    return result


def draft_data(value: object, policy: dict[str, Any]) -> dict[str, Any]:
    keys = {
        "title",
        "description",
        "document_date",
        "valid_from",
        "valid_until",
        "audience",
        "track",
        "acknowledge",
        "file_ids",
    }
    if not isinstance(value, dict) or value.keys() != keys:
        raise ValidationError("El borrador contiene campos ausentes o no admitidos.")
    result = dict(value)
    result["title"] = text(result["title"], 200)
    result["description"] = text(result["description"], 2000, required=False)
    for key in ("track", "acknowledge"):
        if type(result[key]) is not bool:
            raise ValidationError("Seleccione opciones de lectura válidas.")
    if (
        result["acknowledge"]
        and (not result["track"] or not policy["acknowledgement_allowed"])
        or result["track"]
        and not policy["tracking_allowed"]
    ):
        raise ValidationError("Las opciones de lectura no corresponden a la política.")
    start, end = instant(result["valid_from"]), instant(result["valid_until"])
    if end and (start and end <= start or end <= timezone.now()):
        raise ValidationError("El fin de vigencia debe ser posterior al inicio y a la preparación.")
    result["valid_from"], result["valid_until"] = (
        start.isoformat() if start else None,
        end.isoformat() if end else None,
    )
    try:
        result["document_date"] = (
            date.fromisoformat(result["document_date"]).isoformat()
            if result["document_date"]
            else None
        )
    except (ValueError, TypeError) as exc:
        raise ValidationError("La fecha del documento no es válida.") from exc
    result["audience"] = audience_shape(result["audience"], policy)
    files = result["file_ids"]
    if (
        not isinstance(files, list)
        or len(files) > 5
        or any(not isinstance(item, str) for item in files)
    ):
        raise ValidationError("El borrador admite hasta cinco archivos.")
    try:
        result["file_ids"] = [str(UUID(item)) for item in files]
    except ValueError as exc:
        raise ValidationError("El archivo temporal no es válido.") from exc
    if len(set(result["file_ids"])) != len(files):
        raise ValidationError("No repita archivos en una versión.")
    return result


def category_code(value: object) -> str:
    result = text(value, 32).upper()
    if not re.fullmatch(r"[A-Z][A-Z0-9_-]{0,31}", result):
        raise ValidationError("Use un código de categoría simple, en letras y números.")
    return result
