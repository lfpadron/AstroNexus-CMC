"""Bounded 5000-ticket capacity observation, never a production certification."""

import io
import json
import time
from pathlib import Path
from statistics import median
from typing import Any
from uuid import uuid4

import psutil
from apps.core.models import User
from apps.identity.models import InstitutionMembership
from apps.tickets import queries, services, workbooks
from apps.tickets.models import ServiceTicket
from django.db import connection
from openpyxl import load_workbook

from scripts.evidence import evidence_path
from tests.identity_helpers import context_for
from tests.registry_demonstration import measured


def measure_capacity(directory: Path) -> None:
    assert connection.settings_dict["NAME"].startswith("f2_demo_load_")
    fixture = json.loads((directory / "browser-ticket-fixture.json").read_text(encoding="utf-8"))
    owner = User.objects.get(id=fixture["users"]["owner"]["id"])
    membership = InstitutionMembership.objects.get(user=owner)
    initial = ServiceTicket.objects.count()
    available = psutil.virtual_memory().available
    if available <= 2 * 1024**3:
        path = evidence_path("performance-5000.json")
        path.write_text(
            json.dumps(
                {
                    "status": "NOT RUN",
                    "database": connection.settings_dict["NAME"],
                    "initial_tickets": initial,
                    "available_memory_before_bytes": available,
                    "required_available_memory_bytes": 2 * 1024**3,
                    "reason": "El escenario opcional requiere dos GiB disponibles.",
                    "capacity_certification": False,
                    "source_unchanged": True,
                    "retained_clone": True,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        print(json.dumps({"status": "NOT RUN", "report": str(path)}), flush=True)
        return
    start = time.perf_counter()
    for index in range(initial, 5000):
        if index % 100 == initial % 100:
            context = context_for(owner, membership)
        services.create_ticket(
            context,
            request_key=uuid4(),
            title=f"Capacidad sintética {index + 1:04d}",
            description="Escenario de carga local sintético",
            area_id=fixture["tickets"]["area_id"],
            location_description="Ubicación general sintética",
        )
        if (index + 1) % 500 == 0:
            print(json.dumps({"stage": "capacity", "tickets": index + 1}), flush=True)
    seed_seconds = time.perf_counter() - start
    supervisor = User.objects.get(id=fixture["users"]["supervisor"]["id"])
    supervisor_context = context_for(supervisor, InstitutionMembership.objects.get(user=supervisor))
    context = context_for(owner, membership)
    rounds: dict[str, list[dict[str, Any]]] = {}
    for label, operation in {
        "my_tickets_page": lambda: list(queries.select_tickets(context)[:25]),
        "global_metrics": lambda: queries.metrics(supervisor_context),
        "export_5000": lambda: workbooks.export_tickets(supervisor_context),
    }.items():
        rounds[label] = []
        for _ in range(3):
            result, metric = measured(operation)
            if label == "export_5000":
                book = load_workbook(io.BytesIO(result), read_only=True)
                rows = list(book["Incidentes y rebotes"].values)
                assert len({row[0] for row in rows[1:]}) == 5000
                metric["bytes"] = len(result)
                metric["cycle_rows"] = len(rows) - 1
            rounds[label].append(metric)
    report = {
        "status": "PASS",
        "database": connection.settings_dict["NAME"],
        "initial_tickets": initial,
        "tickets": 5000,
        "seed_seconds": seed_seconds,
        "available_memory_before_bytes": available,
        "rounds": rounds,
        "summary": {
            label: {
                "rounds": len(values),
                "median_seconds": median(v["seconds"] for v in values),
                "max_seconds": max(v["seconds"] for v in values),
                "max_queries": max(v["queries"] for v in values),
                "peak_rss_bytes": max(v["sampled_peak_rss_bytes"] for v in values),
            }
            for label, values in rounds.items()
        },
        "capacity_certification": False,
        "source_unchanged": True,
    }
    path = evidence_path("performance-5000.json")
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"status": "PASS", "report": str(path)}), flush=True)
