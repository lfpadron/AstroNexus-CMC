"""Bounded reading exports through the existing Python XLSX engine, with final reauthorization."""

import hashlib
import io
import json
import time
from datetime import UTC, date, datetime, timedelta
from datetime import time as daytime
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from django.core.exceptions import ValidationError
from django.db.models import Q
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.utils import get_column_letter
from openpyxl.workbook.properties import CalcProperties

from apps.core.models import User
from apps.identity.authorization import AccessContext, identity_transaction, require_permission
from apps.tickets.workbooks import actor_name, append, local, sheet

from . import audiences
from .audit import event
from .models import DocumentAccessEvent, DocumentAccessOfficeSnapshot, DocumentAcknowledgement
from .queries import state, visible_versions
from .validation import digest

MAX_ROWS, MAX_BYTES, MAX_SECONDS = 50000, 25 * 1024 * 1024, 30
MEXICO = ZoneInfo("America/Mexico_City")
UUID_FILTERS = {"category", "document", "version", "user", "office", "building", "floor"}


def normalize_filters(value: dict[str, Any]) -> dict[str, str]:
    if set(value) - (
        UUID_FILTERS | {"period_start", "period_end", "date_from", "date_to", "status", "event"}
    ):
        raise ValidationError("El reporte contiene filtros no definidos.")
    result = {}
    for key, item in value.items():
        if item in (None, ""):
            continue
        if not isinstance(item, str):
            raise ValidationError("El filtro no tiene un tipo válido.")
        try:
            if key in UUID_FILTERS:
                result[key] = str(UUID(item))
            elif key in {"period_start", "period_end", "date_from", "date_to"}:
                result[key] = date.fromisoformat(item).isoformat()
            elif (
                key == "status"
                and item in {"ACKNOWLEDGED", "PENDING", "HISTORICAL"}
                or key == "event"
                and item
                in {
                    "DOCUMENT_ACCESSED",
                    "DOCUMENT_DOWNLOADED",
                    "ACKNOWLEDGED",
                }
            ):
                result[key] = item
            else:
                raise ValueError
        except ValueError as exc:
            raise ValidationError("Un filtro contiene un valor no definido.") from exc
    for lower, upper in (("date_from", "date_to"), ("period_start", "period_end")):
        if lower in result and upper in result and result[lower] > result[upper]:
            raise ValidationError("El intervalo del reporte está invertido.")
    return result


def date_filter(filters: dict[str, str]) -> Q:
    result = Q()
    if "date_from" in filters:
        result &= Q(
            created_at__gte=datetime.combine(
                date.fromisoformat(filters["date_from"]), daytime(), MEXICO
            )
        )
    if "date_to" in filters:
        result &= Q(
            created_at__lt=datetime.combine(
                date.fromisoformat(filters["date_to"]) + timedelta(days=1), daytime(), MEXICO
            )
        )
    return result


def geographic_groups(
    groups: list[dict[str, Any]], filters: dict[str, str]
) -> list[dict[str, Any]]:
    result = []
    for group in groups:
        narrowed = dict(group)
        for key in ("office", "building", "floor"):
            if key not in filters:
                continue
            dimension = key + "s"
            if dimension in group and filters[key] not in group[dimension]:
                break
            narrowed[dimension] = [filters[key]]
        else:
            result.append(narrowed)
    return result


def export(
    context: AccessContext, filters: dict[str, Any], *, nominal: bool, history: bool = False
) -> bytes:
    filters = normalize_filters(filters)
    if "user" in filters and not nominal:
        raise ValidationError("El filtro por persona requiere exportación nominal autorizada.")
    permission = "document.export_nominal" if nominal else "document.export_aggregate"
    started = time.monotonic()
    summary: list[list[Any]] = []
    users: list[list[Any]] = []
    events: list[list[Any]] = []
    relationships: list[list[Any]] = []
    with identity_transaction(
        user_ids=[context.actor_id], institution_ids=[context.institution_id]
    ):
        require_permission(context, permission, collection=True, recent=False)
        versions = visible_versions(context, history=history, permission=permission)
        for key, field in {
            "category": "document__category_id",
            "document": "document_id",
            "version": "id",
            "period_start": "document__period_start",
            "period_end": "document__period_end",
        }.items():
            if key in filters:
                versions = versions.filter(**{field: filters[key]})
        selected = list(versions[:501])
        if len(selected) > 500:
            raise ValidationError("El reporte supera 500 versiones. Acote los filtros.")
        if not selected:
            raise ValidationError("No hay versiones autorizadas para los filtros seleccionados.")
        cutoff = timezone.now()
        for version in selected:
            current = (
                set(audiences.current_recipients(context.institution_id, version.audience.groups))
                if state(version) == "PUBLISHED"
                else set()
            )
            acknowledgements = {item.actor_id: item for item in version.acknowledgements.all()}
            original = set(
                version.recipients.filter(kind="ORIGINAL").values_list("user_id", flat=True)
            )
            historical_actors = set(version.access_events.values_list("actor_id", flat=True))
            population = current | set(acknowledgements) | historical_actors
            current_geography = set(current)
            geography = {}
            if "user" in filters:
                population &= {UUID(filters["user"])}
            if any(key in filters for key in ("office", "building", "floor")):
                geo = {"office": "offices", "building": "buildings", "floor": "floors"}
                groups = [{geo[key]: [filters[key]] for key in geo if key in filters}]
                current_geography = {
                    user_id
                    for user_id in current
                    if audiences.match_user(user_id, context.institution_id, groups).allowed
                }
                geography = {
                    attr: UUID(filters[key])
                    for key, attr in {
                        "office": "office_id",
                        "building": "building_id_snapshot",
                        "floor": "floor_id_snapshot",
                    }.items()
                    if key in filters
                }
                snapshots = DocumentAccessOfficeSnapshot.objects.filter(
                    Q(access__version=version) | Q(acknowledgement__version=version), **geography
                )
                historical_geography = set(
                    snapshots.exclude(access__isnull=True).values_list(
                        "access__actor_id", flat=True
                    )
                )
                historical_geography.update(
                    snapshots.exclude(acknowledgement__isnull=True).values_list(
                        "acknowledgement__actor_id", flat=True
                    )
                )
                population &= current_geography | historical_geography
            selected_current = current & current_geography
            if filters.get("status") == "ACKNOWLEDGED":
                population &= selected_current & set(acknowledgements)
            elif filters.get("status") == "PENDING":
                population &= selected_current - set(acknowledgements)
            elif filters.get("status") == "HISTORICAL":
                population -= selected_current
            eligible = selected_current & population
            confirmed = eligible & set(acknowledgements)
            denominator = len(eligible) if version.reading.acknowledge else 0
            access_query = version.access_events.filter(
                date_filter(filters), actor_id__in=population
            )
            if geography:
                access_query = access_query.filter(
                    **{"offices__" + key: value for key, value in geography.items()}
                ).distinct()
            if filters.get("event") in {"DOCUMENT_ACCESSED", "DOCUMENT_DOWNLOADED"}:
                access_query = access_query.filter(kind=filters["event"])
            elif filters.get("event") == "ACKNOWLEDGED":
                access_query = access_query.none()
            base = [
                str(version.document_id),
                version.document.identifier,
                str(version.id),
                version.number,
                version.title,
                version.document.category.name,
                version.document.period_start,
                version.document.period_end,
            ]
            summary.append(
                base
                + [
                    len(original & population),
                    len(eligible),
                    len(eligible - original),
                    len(
                        audiences.people_without_accounts(
                            context.institution_id,
                            geographic_groups(version.audience.groups, filters),
                        )
                    )
                    if "user" not in filters
                    else 0,
                    access_query.values("actor_id").distinct().count(),
                    len(confirmed),
                    denominator - len(confirmed) if denominator else 0,
                    len((set(acknowledgements) - selected_current) & population),
                    denominator,
                    len(confirmed) / denominator if denominator else "No aplica",
                ]
            )
            if nominal:
                user_records = User.objects.filter(id__in=population).select_related("profile")
                for user in user_records:
                    ack = acknowledgements.get(user.id)
                    users.append(
                        base[:4]
                        + [
                            str(user.id),
                            actor_name(user),
                            "Actual" if user.id in selected_current else "Histórico",
                            "Original" if user.id in original else "Posterior",
                            "Confirmado"
                            if ack
                            else "Pendiente"
                            if version.reading.acknowledge and user.id in selected_current
                            else "No aplica",
                            local(ack.created_at) if ack else None,
                            ack.created_at.astimezone(UTC).isoformat() if ack else None,
                        ]
                    )
                ack_query = DocumentAcknowledgement.objects.filter(
                    date_filter(filters), version=version, actor_id__in=population
                )
                if geography:
                    ack_query = ack_query.filter(
                        **{"offices__" + key: value for key, value in geography.items()}
                    ).distinct()
                if filters.get("event") in {"DOCUMENT_ACCESSED", "DOCUMENT_DOWNLOADED"}:
                    ack_query = ack_query.none()
                snapshot_query = DocumentAccessOfficeSnapshot.objects.filter(
                    Q(access_id__in=access_query.values("id"))
                    | Q(acknowledgement_id__in=ack_query.values("id")),
                    **geography,
                )
                expected_rows = (
                    sum(map(len, (summary, users, events, relationships)))
                    + access_query.count()
                    + ack_query.count()
                    + snapshot_query.count()
                )
                if expected_rows > MAX_ROWS or time.monotonic() - started > MAX_SECONDS:
                    raise ValidationError("El reporte supera sus límites. Acote los filtros.")
                accesses = list(
                    access_query.select_related("actor__profile").prefetch_related("offices")
                )
                acks = list(ack_query.select_related("actor__profile").prefetch_related("offices"))
                combined: list[DocumentAccessEvent | DocumentAcknowledgement] = [*accesses, *acks]
                for item in combined:
                    if time.monotonic() - started > MAX_SECONDS:
                        raise ValidationError("El reporte supera sus límites. Acote los filtros.")
                    kind = item.kind if isinstance(item, DocumentAccessEvent) else "ACKNOWLEDGED"
                    events.append(
                        base[:4]
                        + [
                            str(item.id),
                            str(item.actor_id),
                            actor_name(item.actor),
                            kind,
                            local(item.created_at),
                            item.created_at.astimezone(UTC).isoformat(),
                        ]
                    )
                    for association in item.offices.all():
                        if any(
                            key in filters and str(getattr(association, attr)) != filters[key]
                            for key, attr in {
                                "office": "office_id",
                                "building": "building_id_snapshot",
                                "floor": "floor_id_snapshot",
                            }.items()
                        ):
                            continue
                        relationships.append(
                            [
                                str(version.id),
                                str(item.id),
                                str(item.actor_id),
                                str(association.office_id),
                                association.office_code,
                                str(association.building_id_snapshot),
                                str(association.floor_id_snapshot),
                                association.relationship_kind,
                                str(association.relationship_id),
                                str(association.represented_entity_id)
                                if association.represented_entity_id
                                else None,
                                association.provided_access,
                            ]
                        )
            if (
                sum(map(len, (summary, users, events, relationships))) > MAX_ROWS
                or time.monotonic() - started > MAX_SECONDS
            ):
                raise ValidationError(
                    "El reporte excede el límite de filas o tiempo. Acote los filtros."
                )
        authorization_ids = {item.id for item in selected}
    # Workbook serialization is outside the institutional lock.
    workbook = Workbook(write_only=True)
    workbook.calculation = CalcProperties(
        calcMode="autoNoTable",
        fullCalcOnLoad=True,
        forceFullCalc=True,
        iterate=True,
        iterateCount=100,
        iterateDelta=0.001,
    )
    base_headers = ["Documento UUID", "Identificador", "Versión UUID", "Número de versión"]
    tables: list[tuple[str, list[str], list[list[Any]]]] = [
        (
            "Resumen",
            base_headers
            + [
                "Título",
                "Categoría",
                "Inicio del periodo",
                "Fin del periodo",
                "Destinatarios originales",
                "Destinatarios actuales",
                "Incorporaciones posteriores",
                "Personas sin cuenta",
                "Usuarios con entrega iniciada",
                "Confirmaciones actuales",
                "Pendientes actuales",
                "Confirmaciones históricas",
                "Denominador",
                "Proporción confirmada",
            ],
            summary,
        ),
        (
            "Usuarios y confirmaciones",
            base_headers
            + [
                "Usuario UUID",
                "Nombre",
                "Audiencia",
                "Incorporación",
                "Confirmación",
                "Fecha local",
                "Timestamp UTC",
            ],
            users,
        ),
        (
            "Consultas y descargas",
            base_headers
            + [
                "Evento UUID",
                "Usuario UUID",
                "Nombre",
                "Tipo de evento",
                "Fecha local",
                "Timestamp UTC",
            ],
            events,
        ),
        (
            "Relaciones inmobiliarias",
            [
                "Versión UUID",
                "Evento UUID",
                "Usuario UUID",
                "Consultorio UUID",
                "Código histórico",
                "Torre UUID",
                "Piso UUID",
                "Relación",
                "Relación UUID",
                "Representado UUID",
                "Concedió acceso",
            ],
            relationships,
        ),
        (
            "Parámetros",
            ["Parámetro", "Valor"],
            [
                ["Corte UTC", cutoff.astimezone(UTC).isoformat()],
                ["Zona horaria", "America/Mexico_City"],
                [
                    "Reporte",
                    "Nominal autorizado" if nominal else "Agregado; hojas nominales vacías",
                ],
                ["Filtros normalizados", json.dumps(filters, ensure_ascii=False, sort_keys=True)],
                ["Versiones", len(selected)],
                [
                    "Denominador",
                    "Usuarios actuales seleccionados de una versión vigente que solicita "
                    "confirmación. Excluye personas sin cuenta.",
                ],
                [
                    "Entrega",
                    "Consulta o descarga autorizada iniciada. "
                    "No acredita descarga completa ni comprensión.",
                ],
                [
                    "Representación",
                    "La confirmación pertenece a la persona que actuó; "
                    "no se atribuye al representado.",
                ],
                [
                    "Fechas del filtro",
                    "Aplican a eventos. La audiencia y los pendientes "
                    "corresponden al corte actual.",
                ],
                [
                    "Relaciones",
                    "Fotografía histórica de todas las asociaciones activas al ocurrir el evento.",
                ],
                ["Uso", "Reporte privado de consulta; no admite importación."],
            ],
        ),
    ]
    for name, headers, rows in tables:
        item = sheet(
            workbook,
            name,
            headers,
            [
                40 if "UUID" in title or title in {"Título", "Valor", "Nombre", "Parámetro"} else 25
                for title in headers
            ],
        )
        for row in rows:
            append(item, row)
        item.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{len(rows) + 1}"
    output = io.BytesIO()
    workbook.save(output)
    content = output.getvalue()
    if len(content) > MAX_BYTES or time.monotonic() - started > MAX_SECONDS:
        raise ValidationError("El reporte excede el límite de tamaño o tiempo. Acote los filtros.")
    with identity_transaction(
        user_ids=[context.actor_id], institution_ids=[context.institution_id]
    ):
        require_permission(context, permission, collection=True, recent=False)
        current_ids = set(
            visible_versions(context, history=history, permission=permission)
            .filter(id__in=authorization_ids)
            .values_list("id", flat=True)
        )
        if current_ids != authorization_ids:
            raise ValidationError(
                "La autorización o el estado documental cambió durante la exportación."
            )
        for version in selected:
            event(
                context,
                "exported",
                version,
                metadata={
                    "file_hash": hashlib.sha256(content).hexdigest(),
                    "plan_hash": digest(filters),
                    "created": len(summary),
                    "cycles": len(users),
                    "transitions": len(events),
                    "relationships": len(relationships),
                },
            )
            # Separate bounded entries retain normalized values without relaxing 512 bytes.
            # Correlation, result hash and plan hash tie them to the same export.
            for key, value in sorted({**filters, "nominal": nominal, "history": history}.items()):
                event(
                    context,
                    "exported",
                    version,
                    metadata={
                        "file_hash": hashlib.sha256(content).hexdigest(),
                        "plan_hash": digest(filters),
                        "doc_filters": {key: value},
                    },
                )
    return content
