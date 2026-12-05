"""Synthetic provider intentionally imports neither models nor database helpers."""

from dataclasses import dataclass
from uuid import NAMESPACE_URL, uuid5

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe


@dataclass(frozen=True)
class DemoOffice:
    id: str
    identifier: str
    description: str
    floor: str
    is_active: bool
    is_effectively_active: bool


def synthetic_offices(count: int = 250) -> list[DemoOffice]:
    return [
        DemoOffice(
            str(uuid5(NAMESPACE_URL, f"astronexus.invalid/demo/office/{i}")),
            "N908" if i == 8 else f"DEMO-{i:03}",
            "Thanos · ejemplo ficticio"
            if i == 8
            else f"Espacio sintético {i:03} · área de demostración",
            "PB" if i % 12 == 0 else str(i % 12),
            i % 7 != 0,
            i % 7 != 0 and i % 12 != 10,
        )
        for i in range(1, count + 1)
    ]


@never_cache
@require_safe
def catalog_demo(request: HttpRequest) -> HttpResponse:
    if not getattr(settings, "CATALOG_DEMO_ENABLED", False) or request.META.get(
        "REMOTE_ADDR"
    ) not in {"127.0.0.1", "::1"}:
        return HttpResponse("Recurso no encontrado", status=404)
    all_offices = synthetic_offices()
    query = request.GET.get("q", "")[:100].strip()
    floor = request.GET.get("floor", "")
    state = request.GET.get("state", "")
    offices = [
        office
        for office in all_offices
        if (
            not query
            or query.casefold() in (office.identifier + " " + office.description).casefold()
        )
        and (not floor or office.floor == floor)
        and (
            not state
            or state == "active"
            and office.is_effectively_active
            or state == "inactive"
            and not office.is_active
            or state == "ancestor"
            and office.is_active
            and not office.is_effectively_active
        )
    ]
    return render(
        request,
        "real_estate/catalog.html",
        {
            "offices": offices,
            "q": query,
            "floor": floor,
            "state": state,
            "floors": [("PB", "Planta baja"), *[(str(i), f"Piso {i}") for i in range(1, 12)]],
            "total": len(all_offices),
            "active": sum(office.is_active for office in all_offices),
            "inactive": sum(not office.is_active for office in all_offices),
            "unavailable": sum(
                office.is_active and not office.is_effectively_active for office in all_offices
            ),
        },
    )
