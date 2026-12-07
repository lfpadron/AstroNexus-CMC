"""Production XLSX export using the project's established Python interoperability engine."""

import hashlib
import io
import json
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.workbook.properties import CalcProperties
from openpyxl.worksheet.worksheet import Worksheet

from apps.core.models import User
from apps.identity.authorization import AccessContext, authorized, require_permission
from apps.real_estate.models import Institution

from .authorization import internal_visible
from .models import CLOSE_TYPES, PRIORITIES, STATES, ServiceTicket, TicketCycle
from .queries import (
    MAX_EXPORT_ROWS,
    MAX_EXPORT_TICKETS,
    TicketFilters,
    histories,
    hours,
    select_tickets,
)
from .services import MEXICO, event

FORMAT = "astronexus-tickets/1"
CYCLE_HEADERS = [
    "Folio",
    "Rebote",
    "Número de ciclo",
    "Título",
    "Área inicial del ciclo",
    "Área final del ciclo",
    "Prioridad actual",
    "Ubicación",
    "Estado actual del ticket",
    "Resultado del ciclo",
    "Creación del ticket",
    "Inicio del ciclo",
    "Rebote del ciclo",
    "Entrada a atención",
    "Resolución",
    "Límite de cierre",
    "Cierre definitivo",
    "Cancelación",
    "Tipo de cierre",
    "Motivo de rebote",
    "Duración del ciclo (horas)",
    "Responsable del ciclo",
]
TRANSITION_HEADERS = [
    "Folio",
    "Ciclo",
    "Número de secuencia",
    "Fecha y hora local",
    "Timestamp UTC ISO 8601",
    "Estado anterior",
    "Estado nuevo",
    "Tipo de transición",
    "Área al ocurrir",
    "Actor",
    "Tipo de actor",
    "Motivo visible",
    "Correlación",
]
TRANSITION_LABELS = {
    "CREATED": "Creación",
    "CLAIMED": "Entrada a atención",
    "RESOLVED": "Solución registrada",
    "REBOUNDED": "Rebote",
    "MANUAL_ACCEPTANCE": "Aceptación explícita",
    "AUTO_TIMEOUT": "Vencimiento sin aceptación explícita",
    "CANCELLED": "Cancelación",
}
RESULTS = {
    "ACTIVE": "Activo",
    "REBOUNCED": "Rebotado",
    "CLOSED": "Cerrado",
    "CANCELLED": "Cancelado",
}


def local(value: datetime | None) -> datetime | None:
    return value.astimezone(MEXICO).replace(tzinfo=None) if value else None


def actor_name(user: User | None) -> str:
    if user is None:
        return "Sistema"
    profile = getattr(user, "profile", None)
    return f"{profile.first_name} {profile.last_name}" if profile else "Persona autorizada"


def location_text(ticket: ServiceTicket) -> str:
    where = ticket.location_snapshot
    return " / ".join(
        str(where[key])
        for key in [
            "campus",
            "building",
            "floor",
            "identifier",
            "office_description",
            "description",
        ]
        if where.get(key)
    )


def cycle_row(ticket: ServiceTicket, cycle: TicketCycle) -> list[Any]:
    assigned = [
        item
        for item in ticket.assignments.all()
        if item.starts_at <= (cycle.ended_at or timezone.now())
        and (item.ends_at is None or item.ends_at >= cycle.started_at)
    ]
    responsible = actor_name(assigned[-1].membership.user) if assigned else None
    return [
        ticket.folio,
        "Original" if cycle.number == 0 else f"R{cycle.number}",
        cycle.number,
        ticket.title,
        cycle.initial_area.name,
        cycle.final_area.name,
        PRIORITIES[ticket.priority],
        location_text(ticket),
        STATES[ticket.state],
        RESULTS[cycle.result],
        local(ticket.opened_at),
        local(cycle.started_at),
        local(cycle.started_at) if cycle.number else None,
        local(cycle.in_progress_at),
        local(cycle.resolved_at),
        local(cycle.close_deadline),
        local(cycle.closed_at),
        local(cycle.cancelled_at),
        CLOSE_TYPES.get(cycle.close_type),
        cycle.rebound_reason or None,
        hours(cycle.started_at, cycle.ended_at),
        responsible,
    ]


def sheet(workbook: Workbook, name: str, headers: list[str], widths: list[int]) -> Any:
    item = workbook.create_sheet(name)
    item.sheet_view.showGridLines = False
    item.freeze_panes = "C2" if len(headers) > 2 else "A2"
    item.sheet_properties.pageSetUpPr.fitToPage = True
    item.page_setup.orientation = "landscape"
    item.page_setup.fitToWidth, item.page_setup.fitToHeight = 1, 0
    item.print_title_rows = "1:1"
    for index, width in enumerate(widths, 1):
        item.column_dimensions[get_column_letter(index)].width = width
    item.row_dimensions[1].height = 44
    append(item, headers, header=True)
    return item


def append(item: Worksheet, values: list[Any], *, header: bool = False) -> None:
    cells = []
    for value in values:
        cell = WriteOnlyCell(item, value)
        cell.font = Font(name="Helvetica Neue", size=10, bold=header, color="172C3A")
        cell.alignment = Alignment(
            vertical="center",
            wrap_text=True,
            horizontal="center" if header else "left" if isinstance(value, str) else "right",
        )
        if isinstance(value, str):
            cell.data_type = "s"
            cell.number_format = "@"
        elif isinstance(value, datetime):
            cell.number_format = "dd/mm/yyyy hh:mm:ss"
        elif isinstance(value, float):
            cell.number_format = "0.00"
        if header:
            cell.fill = PatternFill("solid", fgColor="F2F2F2")
        cells.append(cell)
    item.append(cells)


def export_tickets(
    context: AccessContext, filters: TicketFilters | None = None, *, include_internal: bool = False
) -> bytes:
    filters = filters or TicketFilters()
    context = replace(context, correlation_id=uuid4())
    with authorized(context, "ticket.export", collection=True) as scope:
        query = select_tickets(context, filters, permission="ticket.export")
        total = query.count()
        if total > MAX_EXPORT_TICKETS:
            raise ValidationError("La exportación admite hasta 5000 tickets. Acote los filtros.")
        rows = list(histories(query))
        cycles = sum(len(item.cycles.all()) for item in rows)
        transitions = sum(len(item.transitions.all()) for item in rows)
        if cycles + transitions > MAX_EXPORT_ROWS:
            raise ValidationError("El historial supera el límite de filas; acote los filtros.")
        internal_rows = []
        if include_internal:
            require_permission(context, "ticket.export_internal", collection=True)
            for item in rows:
                require_permission(
                    context,
                    "ticket.export_internal",
                    building_id=item.building_id,
                    area_id=item.area_id,
                )
                if not internal_visible(context, item):
                    raise ValidationError(
                        "La exportación interna requiere autorización sobre cada ticket."
                    )
                for log in (
                    item.entries.filter(visibility="INTERNAL")
                    .select_related("cycle", "actor__profile")
                    .order_by("occurred_at", "id")
                ):
                    internal_rows.append(
                        [
                            item.folio,
                            log.cycle.number,
                            local(log.occurred_at),
                            actor_name(log.actor),
                            log.text,
                        ]
                    )
                    if len(internal_rows) + cycles + transitions > MAX_EXPORT_ROWS:
                        raise ValidationError("El historial interno supera el límite de filas.")
        workbook = Workbook(write_only=True)
        workbook.calculation = CalcProperties(
            calcMode="autoNoTable", iterate=True, iterateCount=100, iterateDelta=0.001
        )
        incidents = sheet(
            workbook,
            "Incidentes y rebotes",
            CYCLE_HEADERS,
            [25, 12, 12, 40, 25, 25, 15, 42, 20, 18] + [23] * 8 + [35, 48, 20, 28],
        )
        changes = sheet(
            workbook,
            "Transiciones",
            TRANSITION_HEADERS,
            [25, 12, 12, 23, 35, 20, 20, 35, 25, 28, 16, 48, 40],
        )
        parameters = sheet(workbook, "Parámetros", ["Parámetro", "Valor"], [34, 110])
        for ticket in rows:
            for cycle in ticket.cycles.all():
                append(incidents, cycle_row(ticket, cycle))
            for change in ticket.transitions.all():
                append(
                    changes,
                    [
                        ticket.folio,
                        change.cycle.number,
                        change.sequence,
                        local(change.occurred_at),
                        change.occurred_at.astimezone(UTC).isoformat(),
                        STATES.get(change.before_state),
                        STATES[change.after_state],
                        TRANSITION_LABELS[change.kind],
                        change.area.name,
                        actor_name(change.actor),
                        "Sistema" if change.actor_kind == "SYSTEM" else "Humano",
                        change.reason,
                        str(change.correlation_id),
                    ],
                )
        incidents.auto_filter.ref = f"A1:V{cycles + 1}"
        changes.auto_filter.ref = f"A1:M{transitions + 1}"
        institution = Institution.objects.get(id=context.institution_id)
        now = timezone.now()
        values = [
            ("Institución", institution.name),
            ("Generación local", local(now)),
            ("Generación UTC", now.astimezone(UTC).isoformat()),
            ("Zona horaria", "America/Mexico_City"),
            ("Versión", FORMAT),
            ("Filtros", json.dumps(filters.display(), ensure_ascii=False)),
            (
                "Semántica temporal",
                "El filtro selecciona tickets; se incluyen todos sus ciclos y transiciones, "
                "aunque ocurran fuera del intervalo. Días locales completos, "
                "extremo final exclusivo al día siguiente.",
            ),
            (
                "Alcance",
                "Institución autorizada"
                if scope.unrestricted
                else json.dumps(
                    {
                        "buildings": sorted(map(str, scope.buildings)),
                        "service_areas": sorted(map(str, scope.service_areas)),
                    }
                ),
            ),
            ("Tickets únicos", total),
            ("Ciclos", cycles),
            ("Rebotes", sum(item.current_cycle_number for item in rows)),
            ("Transiciones", transitions),
            (
                "Resultado del ciclo",
                "Activo, rebotado, cerrado o cancelado. Es distinto del estado actual del ticket.",
            ),
            (
                "Duración del ciclo",
                "Horas transcurridas entre inicio y fin del ciclo. "
                "Vacío si el ciclo no ha terminado.",
            ),
            (
                "Responsable del ciclo",
                "Última asignación principal que coincide con la vigencia del ciclo. "
                "Nombre institucional, sin correo ni credenciales.",
            ),
            (
                "Valores vacíos",
                "Evento no ocurrido o información no disponible. No significa cero.",
            ),
            (
                "Cierre manual",
                "Aceptación explícita del solicitante antes del límite. "
                "Se muestra únicamente en el ciclo final.",
            ),
            (
                "Cierre automático",
                "Vencimiento de cinco días naturales en México sin aceptación explícita. "
                "No representa satisfacción.",
            ),
            ("Uso", "Consulta y análisis. Este archivo no admite reimportación."),
            (
                "Confidencialidad",
                "Documento institucional privado. Compartir únicamente con personas autorizadas.",
            ),
            (
                "Notas internas",
                "Incluidas con permiso separado; documento confidencial."
                if include_internal
                else "Excluidas de esta exportación ordinaria.",
            ),
        ]
        for key, value in values:
            append(parameters, [key, value])
        parameters.auto_filter.ref = f"A1:B{len(values) + 1}"
        if include_internal:
            notes = sheet(
                workbook,
                "Notas internas",
                ["Folio", "Ciclo", "Fecha local", "Actor", "Nota confidencial"],
                [25, 12, 23, 28, 100],
            )
            for row in internal_rows:
                append(notes, row)
            notes.auto_filter.ref = f"A1:E{len(internal_rows) + 1}"
        output = io.BytesIO()
        workbook.save(output)
        content = output.getvalue()
        if len(content) > 25 * 1024 * 1024:
            raise ValidationError("La exportación supera 25 MiB. Acote los filtros.")
        # Authorization and generation share the institutional lock. No temporary public file.
        require_permission(context, "ticket.export", collection=True)
        event(
            context,
            "exported",
            institution,
            institution_id=context.institution_id,
            metadata={
                "file_hash": hashlib.sha256(content).hexdigest(),
                "created": total,
                "cycles": cycles,
                "transitions": transitions,
            },
        )
        # Separate bounded records share one export correlation; no free-text search in audit.
        normalized = {k: v for k, v in filters.display().items() if v is not None and v != ""}
        if "folio" in normalized:
            normalized["folio_hash"] = hashlib.sha256(normalized.pop("folio").encode()).hexdigest()
        for key, value in normalized.items():
            event(
                context,
                "exported",
                institution,
                institution_id=context.institution_id,
                metadata={"filters": {key: value}},
            )
        return content
