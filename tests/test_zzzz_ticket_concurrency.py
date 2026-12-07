"""Real overlapping PostgreSQL transactions, both deterministic acquisition orders."""

import hashlib
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from functools import partial
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from apps.identity.authorization import identity_transaction
from apps.identity.models import RoleAssignment, StaffAssignment
from apps.tickets import administration, attachments, services, workbooks
from apps.tickets.models import ServiceTicket, TicketAttachment, TicketCycle, TicketTransition
from cryptography.fernet import Fernet
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError, connection
from django.utils import timezone

from scripts.evidence import evidence_path
from tests.test_ticket_attachments import synthetic_image
from tests.test_zz_identity_concurrency import isolated
from tests.ticket_helpers import new_ticket, ticket_world

pytestmark = pytest.mark.django_db


def ordered(
    pool: ThreadPoolExecutor, owner: Any, first: Any, second: Any
) -> tuple[list[str], list[int], bool]:
    held, release, ready = (threading.Event(), threading.Event(), threading.Event())
    pids: list[int] = []

    def pid() -> int:
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_backend_pid()")
            return int(cursor.fetchone()[0])

    def result(action: Any, lock_first: bool) -> str:
        pids.append(pid())
        try:
            if lock_first:
                with identity_transaction(institution_ids=[owner]):
                    held.set()
                    if not release.wait(10):
                        raise TimeoutError("Controlled lock was not released")
                    value = action()
            else:
                ready.set()
                value = action()
            return "no_op" if isinstance(value, dict) and value.get("closed") == 0 else "committed"
        except DatabaseError, ValidationError, PermissionDenied:
            return "rejected"

    a = pool.submit(isolated, lambda: result(first, True))
    assert held.wait(10)
    b = pool.submit(isolated, lambda: result(second, False))
    assert ready.wait(10)
    blocked = False
    deadline = time.monotonic() + 5
    try:
        while time.monotonic() < deadline:
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_stat_clear_snapshot()")
                cursor.execute(
                    "SELECT wait_event_type FROM pg_stat_activity WHERE pid=%s", [pids[1]]
                )
                row = cursor.fetchone()
            if row and row[0] == "Lock":
                blocked = True
                break
            if b.done():
                break
            time.sleep(0.01)
    finally:
        release.set()
    outcomes = [a.result(timeout=40), b.result(timeout=40)]
    assert len(set(pids)) == 2 and blocked
    return (outcomes, pids, blocked)


@pytest.mark.parametrize(
    "reverse", [False, True], ids=["first_before_second", "second_before_first"]
)
@pytest.mark.parametrize(
    "kind",
    [
        "folios",
        "duplicate_submission",
        "two_claims",
        "reassignment",
        "transfer_progress",
        "transfer_resolve",
        "two_resolutions",
        "two_rebounds",
        "rebound_manual",
        "rebound_automatic",
        "manual_automatic",
        "two_automatic",
        "cancel_claim",
        "cancel_resolve",
        "role_revocation",
        "staff_removal",
        "area_deactivation",
        "upload_consumption",
        "download_revocation",
        "export_revocation",
    ],
)
def test_CONC_TKT_ordered_transactions(
    kind: str, reverse: bool, settings: Any, tmp_path: Path, monkeypatch: Any
) -> None:
    settings.IDENTITY_ENCRYPTION_KEYS = Fernet.generate_key().decode("ascii")
    settings.IDENTITY_PRIVATE_ROOT = tmp_path / "private"
    content = synthetic_image()
    settings.TICKETS_SYNTHETIC_UPLOADS = True
    settings.TICKETS_SYNTHETIC_HASHES = [hashlib.sha256(content).hexdigest()]
    clock = threading.local()
    real_now = timezone.now
    monkeypatch.setattr(
        services,
        "timezone",
        type("Clock", (), {"now": staticmethod(lambda: getattr(clock, "now", None) or real_now())}),
    )

    def at(moment: Any, action: Any) -> Any:
        clock.now = moment
        try:
            return action()
        finally:
            clock.now = None

    with ThreadPoolExecutor(max_workers=2) as pool:

        def run(action: Any) -> Any:
            return pool.submit(isolated, action).result(timeout=45)

        world = run(ticket_world)
        ticket = None
        if kind not in {"folios", "duplicate_submission", "area_deactivation"}:
            ticket = run(lambda: new_ticket(world))
        if kind in {
            "reassignment",
            "transfer_progress",
            "transfer_resolve",
            "two_resolutions",
            "two_rebounds",
            "rebound_manual",
            "rebound_automatic",
            "manual_automatic",
            "two_automatic",
            "cancel_resolve",
            "role_revocation",
            "staff_removal",
        }:
            ticket = run(lambda: services.assign_ticket(world.staff, ticket.id))
        if kind in {
            "two_rebounds",
            "rebound_manual",
            "rebound_automatic",
            "manual_automatic",
            "two_automatic",
        }:
            ticket = run(
                lambda: services.resolve(
                    world.manager, ticket.id, solution="Solución previa sintética"
                )
            )
        if kind == "folios":
            first = second = partial(new_ticket, world)
        elif kind == "duplicate_submission":
            key = uuid4()
            first = second = partial(new_ticket, world, request_key=key)
        elif kind == "two_claims":
            first = partial(services.assign_ticket, world.staff, ticket.id)
            second = partial(services.assign_ticket, world.manager, ticket.id)
        elif kind == "reassignment":
            first = partial(
                services.assign_ticket,
                world.manager,
                ticket.id,
                membership_id=world.manager_membership.id,
                reason="Reasignación uno",
                expected_version=ticket.version,
            )
            second = partial(
                services.assign_ticket,
                world.coordinator,
                ticket.id,
                membership_id=world.staff_membership.id,
                reason="Reasignación dos",
                expected_version=ticket.version,
            )
        elif kind.startswith("transfer_"):
            first = partial(
                services.transfer,
                world.coordinator,
                ticket.id,
                area_id=world.other_area.id,
                reason="Transferencia concurrente",
            )
            second = (
                (lambda: services.add_entry(world.staff, ticket.id, content="Avance concurrente"))
                if kind == "transfer_progress"
                else lambda: services.resolve(
                    world.manager, ticket.id, solution="Resolución concurrente"
                )
            )
        elif kind == "two_resolutions":
            first = second = partial(
                services.resolve, world.manager, ticket.id, solution="Resolución concurrente"
            )
        elif kind == "two_rebounds":
            first = second = partial(
                services.rebound, world.owner, ticket.id, reason="Rebote concurrente"
            )
        elif kind == "rebound_manual":
            first = partial(services.rebound, world.owner, ticket.id, reason="Rebote concurrente")
            second = partial(services.accept, world.owner, ticket.id)
        elif kind in {"rebound_automatic", "manual_automatic", "two_automatic"}:
            boundary = ticket.close_deadline
            automatic = partial(
                at,
                boundary,
                lambda: services.automatic_close(
                    apply=True, confirmed=True, institution_id=world.institution.id
                ),
            )
            if kind == "two_automatic":
                first = second = automatic
            else:
                human = (
                    (lambda: services.rebound(world.owner, ticket.id, reason="Antes del límite"))
                    if kind == "rebound_automatic"
                    else lambda: services.accept(world.owner, ticket.id)
                )
                first = partial(at, boundary - timedelta(microseconds=1), human)
                second = automatic
        elif kind == "cancel_claim":
            first = partial(
                services.cancel, world.owner, ticket.id, reason="Cancelación concurrente"
            )
            second = partial(services.assign_ticket, world.staff, ticket.id)
        elif kind == "cancel_resolve":
            first = partial(
                services.cancel,
                world.coordinator,
                ticket.id,
                reason="Cancelación autorizada concurrente",
            )
            second = partial(
                services.resolve, world.manager, ticket.id, solution="Solución concurrente"
            )
        elif kind == "role_revocation":
            first = partial(
                RoleAssignment.objects.filter(membership=world.manager_membership).update,
                is_active=False,
            )
            second = partial(
                services.resolve, world.manager, ticket.id, solution="Facultad revocada"
            )
        elif kind == "staff_removal":
            first = partial(
                StaffAssignment.objects.filter(membership=world.manager_membership).update,
                is_active=False,
            )
            second = partial(
                services.resolve, world.manager, ticket.id, solution="Asignación retirada"
            )
        elif kind == "area_deactivation":
            first = partial(
                administration.save_area,
                world.coordinator,
                identifier=world.area.id,
                code=world.area.code,
                name=world.area.name,
                active=False,
            )
            second = partial(new_ticket, world)
        elif kind in {"upload_consumption", "download_revocation"}:
            upload = run(
                lambda: attachments.stage_files(
                    world.owner,
                    ticket.id,
                    [("sintetico.png", content, "image/png")],
                    visibility="REQUESTER_VISIBLE",
                )
            )[0]
            if kind == "upload_consumption":
                first = second = partial(
                    attachments.publish_files,
                    world.owner,
                    ticket.id,
                    [upload.id],
                    caption="Consumo concurrente",
                )
            else:
                run(
                    lambda: attachments.publish_files(
                        world.owner, ticket.id, [upload.id], caption="Evidencia publicada"
                    )
                )
                published = run(lambda: TicketAttachment.objects.get(upload=upload))
                first = partial(
                    RoleAssignment.objects.filter(membership=world.owner_membership).update,
                    is_active=False,
                )
                second = partial(attachments.download, world.owner, ticket.id, published.id)
        else:
            first = partial(
                RoleAssignment.objects.filter(membership=world.supervisor_membership).update,
                is_active=False,
            )
            second = partial(workbooks.export_tickets, world.supervisor)
        if reverse:
            first, second = (second, first)
        outcomes, pids, blocked = ordered(pool, world.institution.id, first, second)
        records = run(lambda: list(ServiceTicket.objects.filter(institution=world.institution)))
        invariant = []
        for record in records:

            def check(record: Any = record) -> dict[str, Any]:
                transitions = list(
                    TicketTransition.objects.filter(ticket=record).order_by("sequence")
                )
                active = TicketCycle.objects.filter(ticket=record, result="ACTIVE").count()
                assert len(transitions) == record.transition_sequence
                assert [item.sequence for item in transitions] == list(
                    range(1, len(transitions) + 1)
                )
                assert transitions[-1].after_state == record.state
                assert active == (0 if record.state in {"CLOSED", "CANCELLED"} else 1)
                assert record.assignments.filter(ends_at__isnull=True).count() <= 1
                assert record.cycles.count() == record.current_cycle_number + 1
                return {
                    "id": str(record.id),
                    "state": record.state,
                    "cycles": record.cycles.count(),
                    "transitions": len(transitions),
                    "version": record.version,
                    "active_cycles": active,
                    "active_assignments": record.assignments.filter(ends_at__isnull=True).count(),
                }

            invariant.append(run(check))
        if kind == "folios":
            assert (
                outcomes == ["committed", "committed"]
                and len({item.folio for item in records}) == 2
            )
        elif kind == "duplicate_submission":
            assert outcomes == ["committed", "committed"] and len(records) == 1
        elif kind in {
            "two_claims",
            "reassignment",
            "two_resolutions",
            "two_rebounds",
            "rebound_manual",
            "cancel_claim",
            "area_deactivation",
            "upload_consumption",
            "transfer_resolve",
        }:
            assert outcomes.count("committed") == 1 and outcomes.count("rejected") == 1
        elif kind == "two_automatic":
            assert outcomes == ["committed", "no_op"] and records[0].state == "CLOSED"
        elif kind in {"rebound_automatic", "manual_automatic"}:
            assert outcomes == (["committed", "rejected"] if reverse else ["committed", "no_op"])
        elif kind in {
            "role_revocation",
            "staff_removal",
            "download_revocation",
            "export_revocation",
            "transfer_progress",
            "cancel_resolve",
        }:
            assert outcomes == (
                ["committed", "committed"] if reverse else ["committed", "rejected"]
            )
        if kind == "upload_consumption":
            assert run(lambda: TicketAttachment.objects.filter(ticket=ticket).count()) == 1
        evidence_path(
            f"concurrency/f2-{kind}-{('reverse' if reverse else 'forward')}.json"
        ).write_text(
            json.dumps(
                {
                    "case": kind,
                    "order": "second_before_first" if reverse else "first_before_second",
                    "sessions": pids,
                    "observed_lock_wait": blocked,
                    "outcomes": outcomes,
                    "final_invariants": invariant,
                    "scope": "Two controlled acquisition orders; not all possible interleavings.",
                    "status": "PASS",
                },
                indent=2,
            ),
            encoding="utf-8",
        )
