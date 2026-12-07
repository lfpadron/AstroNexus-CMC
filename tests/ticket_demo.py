"""Synthetic F2 scenario, isolated from every accepted source database."""

import hashlib
import json
import platform
from collections import defaultdict
from datetime import timedelta
from pathlib import Path
from statistics import median
from typing import Any
from unittest.mock import patch
from uuid import uuid4

import psutil
from apps.core.models import User
from apps.identity.accounts import invite_user
from apps.identity.directory import assign_staff
from apps.identity.local_files import private_write
from apps.identity.models import (
    Company,
    InstitutionMembership,
    RoleAssignment,
    ServiceArea,
    StaffAssignment,
)
from apps.real_estate.models import Office
from apps.real_estate_relationships.authorization import resolve_offices
from apps.real_estate_relationships.models import LegalEntity, PersonRecord
from apps.tickets import administration, attachments, queries, services, workbooks
from apps.tickets.models import (
    STATES,
    ServiceTicket,
    TicketAttachment,
    TicketCycle,
    TicketTransition,
)
from django.conf import settings
from django.db import connection
from django.utils import timezone

from scripts.evidence import ROOT, evidence_path
from tests.identity_helpers import activate, context_for, last_link
from tests.registry_demonstration import measured
from tests.test_identity_foundation import generated_password
from tests.test_ticket_attachments import synthetic_image


def seed_tickets(directory: Path) -> dict[str, Any]:
    if (
        not connection.settings_dict["NAME"].startswith("f2_demo_")
        or ServiceTicket.objects.exists()
    ):
        raise ValueError("A new isolated F2 demonstration is required")
    fixture = json.loads((directory / "browser-fixture.json").read_text(encoding="utf-8"))
    users = fixture["users"]

    def context(label: str) -> Any:
        user = User.objects.get(id=users[label]["id"])
        return context_for(
            user, InstitutionMembership.objects.get(user=user), mfa="secret" in users[label]
        )

    admin = context("admin")
    for label, role in [
        ("coordinator", "TICKET_COORDINATOR"),
        ("supervisor", "TICKET_SUPERVISOR"),
        ("receiver", "AREA_MANAGER"),
    ]:
        invite_user(admin, f"{label}@example.test", [role])
        password = generated_password()
        user = activate(last_link("invitation"), password)
        user.profile.first_name = {
            "coordinator": "Coordinación",
            "supervisor": "Supervisión",
            "receiver": "Responsable receptor",
        }[label]
        user.profile.save(update_fields=["first_name", "updated_at"])
        users[label] = {"id": str(user.id), "email": user.email, "password": password}
    coordinator = context("coordinator")
    area = ServiceArea.objects.get(code="SYN-AREA", institution_id=admin.institution_id)
    other = administration.save_area(
        coordinator, code="CLEAN", name="Limpieza sintética", sort_order=2
    )
    administration.save_area(
        coordinator, code="SEC", name="Seguridad institucional sintética", sort_order=3
    )
    administration.save_area(
        coordinator, code="IT", name="Soporte tecnológico sintético", sort_order=4
    )
    receiver = InstitutionMembership.objects.get(user_id=users["receiver"]["id"])
    company = Company.objects.filter(institution_id=admin.institution_id, is_active=True).first()
    assert company
    assign_staff(admin, receiver.id, company.id, other.id, is_manager=True)
    # Only the clone's synthetic assignment periods are backdated for historical scenarios.
    anchor = timezone.now() - timedelta(days=14)
    InstitutionMembership.objects.filter(institution_id=admin.institution_id).update(
        starts_at=anchor - timedelta(days=1)
    )
    RoleAssignment.objects.filter(membership__institution_id=admin.institution_id).update(
        starts_at=anchor - timedelta(days=1)
    )
    StaffAssignment.objects.filter(membership__institution_id=admin.institution_id).update(
        starts_at=anchor - timedelta(days=1)
    )
    timings: dict[str, list[dict[str, Any]]] = defaultdict(list)
    examples: dict[str, str] = {}
    all_ids = []
    image = synthetic_image()
    settings.TICKETS_SYNTHETIC_UPLOADS = True
    settings.TICKETS_SYNTHETIC_HASHES = (hashlib.sha256(image).hexdigest(),)
    private_write(directory / "synthetic-evidence.png", image)
    current = anchor
    clock = type("Clock", (), {"now": staticmethod(lambda: current)})

    def record(label: str, action: Any) -> Any:
        if len(timings[label]) < 3:
            result, metric = measured(action)
            timings[label].append(metric)
            return result
        return action()

    with patch.object(services, "timezone", clock):
        for index in range(500):
            if index % 50 == 0:
                actors = {
                    label: context(label)
                    for label in [
                        "owner",
                        "doctor",
                        "multiple",
                        "staff",
                        "manager",
                        "receiver",
                        "coordinator",
                        "supervisor",
                    ]
                }
                print(json.dumps({"stage": "tickets", "completed": index}), flush=True)
            # Three resolved examples remain inside the real five-day review window.
            current = (
                (timezone.now() - timedelta(hours=2))
                if index in [2, 12, 22]
                else anchor + timedelta(minutes=index * 2)
            )
            requester_label = ["owner", "doctor", "multiple"][index % 3]
            if index < 30:
                requester_label = "owner"
            actor = actors[requester_label]
            ticket = record(
                "create",
                lambda actor=actor, index=index: services.create_ticket(
                    actor,
                    request_key=uuid4(),
                    title=f"Incidencia sintética {index + 1:03d}",
                    description=(
                        "Escenario ficticio de mantenimiento institucional. "
                        "Sin datos personales reales ni clínicos."
                    ),
                    area_id=area.id,
                    priority=list(services.PRIORITIES)[index % 4],
                    location_description=f"Zona común sintética {index % 12 + 1}",
                ),
            )
            all_ids.append(str(ticket.id))
            mode = index % 10
            if mode == 0:
                examples.setdefault("open", str(ticket.id))
                continue
            if mode == 9:
                services.cancel(actor, ticket.id, reason="Solicitud sintética retirada")
                examples.setdefault("cancelled", str(ticket.id))
                continue
            current += timedelta(seconds=15)
            record(
                "claim",
                lambda actors=actors, ticket=ticket: services.assign_ticket(
                    actors["staff"], ticket.id
                ),
            )
            record(
                "progress",
                lambda actors=actors, ticket=ticket: services.add_entry(
                    actors["staff"], ticket.id, content="Revisión sintética en sitio"
                ),
            )
            if index % 7 == 0:
                services.add_entry(
                    actors["staff"],
                    ticket.id,
                    content="Nota interna sintética de coordinación",
                    internal=True,
                )
            if mode in [1, 6]:
                examples.setdefault("in_progress", str(ticket.id))
                if mode == 6:
                    request = services.request_information(
                        actors["staff"],
                        ticket.id,
                        question="¿En qué horario ocurre la incidencia sintética?",
                    )
                    examples.setdefault("information", str(ticket.id))
                    if index % 20 == 16:
                        services.respond_information(
                            actor,
                            ticket.id,
                            request_id=request.id,
                            response="Durante la mañana del escenario ficticio",
                        )
                        examples.setdefault("response", str(ticket.id))
                continue
            resolver = actors["manager"]
            if mode == 7:
                services.assign_ticket(
                    resolver,
                    ticket.id,
                    membership_id=InstitutionMembership.objects.get(
                        user_id=users["manager"]["id"]
                    ).id,
                    reason="Reasignación sintética",
                )
                services.transfer(
                    actors["coordinator"],
                    ticket.id,
                    area_id=other.id,
                    reason="Transferencia sintética",
                )
                services.assign_ticket(actors["receiver"], ticket.id)
                resolver = actors["receiver"]
                examples.setdefault("transferred", str(ticket.id))
            rebounds = 20 if index == 8 else 2 if mode == 4 else 1 if mode == 3 else 0
            for _ in range(rebounds):
                current += timedelta(minutes=1)
                record(
                    "resolve",
                    lambda resolver=resolver, ticket=ticket: services.resolve(
                        resolver, ticket.id, solution="Solución sintética que requiere revisión"
                    ),
                )
                current += timedelta(minutes=1)
                record(
                    "rebound",
                    lambda actor=actor, ticket=ticket: services.rebound(
                        actor, ticket.id, reason="La prueba sintética requiere otro ajuste"
                    ),
                )
            if rebounds >= 2:
                examples.setdefault("multiple_cycles", str(ticket.id))
            current += timedelta(minutes=1)
            record(
                "resolve",
                lambda resolver=resolver, ticket=ticket: services.resolve(
                    resolver, ticket.id, solution="Solución final sintética registrada"
                ),
            )
            if index in [2, 12, 22]:
                examples.setdefault("resolved", str(ticket.id))
            elif mode in [3, 4, 5, 8]:
                current += timedelta(minutes=1)
                record(
                    "manual_close",
                    lambda actor=actor, ticket=ticket: services.accept(actor, ticket.id),
                )
                examples.setdefault("closed_manual", str(ticket.id))
        current = timezone.now()
        auto = record(
            "automatic_close",
            lambda: services.automatic_close(
                apply=True, confirmed=True, limit=1000, institution_id=admin.institution_id
            ),
        )
    coordinator = context("coordinator")
    services.relate(
        coordinator,
        examples["open"],
        target_id=examples["closed_manual"],
        kind="RELATED_TO",
        reason="Incidencias sintéticas relacionadas",
    )
    owner = context("owner")
    for visibility, actor in [("REQUESTER_VISIBLE", owner), ("INTERNAL", context("staff"))]:
        staged = attachments.stage_files(
            actor,
            examples["in_progress"],
            [("evidencia-sintetica.png", image, "image/png")],
            visibility=visibility,
        )
        attachments.publish_files(
            actor, examples["in_progress"], [staged[0].id], caption="Evidencia sintética segura"
        )
    attachment = TicketAttachment.objects.filter(
        ticket_id=examples["in_progress"], visibility="REQUESTER_VISIBLE"
    ).first()
    assert attachment
    supervisor = context("supervisor")
    for label, operation in {
        "my_tickets": lambda: list(queries.select_tickets(owner)[:25]),
        "area_queue": lambda: list(queries.select_tickets(context("staff"))[:25]),
        "global_metrics": lambda: queries.metrics(supervisor),
        "multiple_cycle_detail": lambda: queries.detail(owner, examples["multiple_cycles"]),
        "authorized_download": lambda: attachments.download(
            owner, examples["in_progress"], attachment.id
        ),
        "export": lambda: workbooks.export_tickets(supervisor),
        "office_selector": lambda: resolve_offices(owner),
        "automatic_close_no_op": lambda: services.automatic_close(apply=True, confirmed=True),
    }.items():
        timings[label] = [measured(operation)[1] for _ in range(3)]
    workbook = workbooks.export_tickets(supervisor)
    export_path = evidence_path("demo/ejemplo-sintetico-incidentes-y-rebotes.xlsx", output=True)
    export_path.parent.mkdir(parents=True, exist_ok=True)
    with export_path.open("xb") as output:
        output.write(workbook)
    delivery = ROOT / "outputs/F2/ejemplo-sintetico-incidentes-y-rebotes.xlsx"
    if not delivery.exists():
        with delivery.open("xb") as output:
            output.write(workbook)
    fixture["tickets"] = {
        "examples": examples,
        "ids": all_ids,
        "area_id": str(area.id),
        "other_area_id": str(other.id),
        "attachment_id": str(attachment.id),
        "synthetic_hashes": list(settings.TICKETS_SYNTHETIC_HASHES),
    }
    private_write(directory / "browser-ticket-fixture.json", json.dumps(fixture).encode())
    counts = {
        "tickets": ServiceTicket.objects.count(),
        "cycles": TicketCycle.objects.count(),
        "transitions": TicketTransition.objects.count(),
        "offices": Office.objects.count(),
        "persons": PersonRecord.objects.count(),
        "legal_entities": LegalEntity.objects.count(),
        "users": User.objects.count(),
    }
    performance = {
        "status": "PASS",
        "synthetic_only": True,
        "capacity_certification": False,
        "counts": counts,
        "rounds": timings,
        "summary": {
            label: {
                "rounds": len(rows),
                "median_seconds": median(r["seconds"] for r in rows),
                "max_seconds": max(r["seconds"] for r in rows),
                "max_queries": max(r["queries"] for r in rows),
                "peak_rss_bytes": max(r["sampled_peak_rss_bytes"] for r in rows),
            }
            for label, rows in timings.items()
        },
        "hardware": {
            "platform": platform.platform(),
            "cpu": platform.processor(),
            "logical_cpus": psutil.cpu_count(),
            "memory_bytes": psutil.virtual_memory().total,
        },
        "5000_ticket_scenario": "NOT RUN; pendiente de evaluación tras la regresión",
    }
    evidence_path("performance-500.json").write_text(
        json.dumps(performance, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return {
        "status": "PASS",
        "synthetic_only": True,
        "counts": counts,
        "examples": examples,
        "automatic_close": auto,
        "states": {state: ServiceTicket.objects.filter(state=state).count() for state in STATES},
        "export_sha256": hashlib.sha256(workbook).hexdigest(),
        "backdated_clone_only": ["InstitutionMembership", "RoleAssignment", "StaffAssignment"],
        "scanner": "SYNTHETIC_ONLY",
    }
