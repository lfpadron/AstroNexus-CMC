"""Relationship revocation and audit failure with independently committed connections."""

import json
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from datetime import timedelta
from functools import partial
from pathlib import Path
from typing import Any
from unittest.mock import patch
from uuid import uuid4

import pytest
from apps.identity.provisioning import assign_initial_roles
from apps.real_estate.services import LocalContext, set_status
from apps.real_estate_relationships import services as registry
from apps.real_estate_relationships.models import RepresentationPower
from apps.tickets import services, workbooks
from apps.tickets.models import ServiceTicket, TicketCycle, TicketTransition
from cryptography.fernet import Fernet
from django.core.exceptions import ValidationError
from django.utils import timezone

from scripts.evidence import evidence_path
from tests.test_registry_foundation import office_for
from tests.test_ticket_authorization import linked_person, registry_admin
from tests.test_zz_identity_concurrency import isolated
from tests.test_zzzz_ticket_concurrency import ordered
from tests.ticket_helpers import new_ticket, ticket_world

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    "reverse", [False, True], ids=["first_before_second", "second_before_first"]
)
@pytest.mark.parametrize(
    "kind",
    ["representation_revocation", "committee_ending", "location_deactivation", "audit_failure"],
)
def test_CONC_TKT_relationships(kind: str, reverse: bool, settings: Any, tmp_path: Path) -> None:
    settings.IDENTITY_ENCRYPTION_KEYS = Fernet.generate_key().decode("ascii")
    settings.IDENTITY_PRIVATE_ROOT = tmp_path / "private"
    with ThreadPoolExecutor(max_workers=2) as pool:

        def run(action: Any) -> Any:
            return pool.submit(isolated, action).result(timeout=45)

        world = run(ticket_world)
        first: Any
        second: Any
        if kind == "audit_failure":

            def broken() -> Any:
                original = services.event
                failing_thread = threading.get_ident()

                def fail_here(*args: Any, **kwargs: Any) -> Any:
                    if threading.get_ident() == failing_thread:
                        raise ValidationError("Fallo de auditoría sintético")
                    return original(*args, **kwargs)

                with patch.object(services, "event", side_effect=fail_here):
                    return new_ticket(world)

            first, second = broken, partial(new_ticket, world)
        else:
            admin = run(lambda: registry_admin(world, lambda **kwargs: nullcontext()))
            if kind == "committee_ending":
                run(lambda: assign_initial_roles(world.other_membership, ["COMMITTEE_MEMBER"]))
                appointment = run(
                    lambda: registry.appoint_committee(
                        admin,
                        reference="COM-RACE",
                        membership_id=world.other_membership.id,
                        position="MEMBER",
                        starts_at=timezone.now() - timedelta(days=1),
                        reason="Nombramiento concurrente sintético",
                    )
                )
                run(lambda: new_ticket(world))
                first = partial(
                    registry.revise_relationship,
                    admin,
                    "committee",
                    appointment.id,
                    ends_at=timezone.now(),
                    reason="Fin concurrente del nombramiento",
                )
                second = partial(workbooks.export_tickets, world.other)
            else:
                person = run(lambda: linked_person(admin, world.owner_membership, "P-RACE"))
                office = run(lambda: office_for(admin))
                if kind == "location_deactivation":
                    run(
                        lambda: registry.create_ownership(
                            admin,
                            reference="OWN-RACE",
                            office_id=office.id,
                            person_id=person.id,
                            starts_at=timezone.now() - timedelta(days=1),
                            reason="Titularidad sintética",
                        )
                    )
                    first = partial(set_status, office, False, context=LocalContext())
                    second = partial(
                        services.create_ticket,
                        world.owner,
                        request_key=uuid4(),
                        title="Ubicación concurrente",
                        description="Descripción sintética",
                        area_id=world.area.id,
                        location_kind="OFFICE",
                        location_id=office.id,
                    )
                else:
                    entity = run(
                        lambda: registry.save_legal_entity(
                            admin, reference="LE-RACE", legal_name="Entidad sintética"
                        )
                    )
                    run(
                        lambda: registry.create_ownership(
                            admin,
                            reference="OWN-REP",
                            office_id=office.id,
                            legal_entity_id=entity.id,
                            starts_at=timezone.now() - timedelta(days=1),
                            reason="Titularidad moral sintética",
                        )
                    )
                    representation = run(
                        lambda: registry.create_representation(
                            admin,
                            reference="REP-RACE",
                            person_id=person.id,
                            legal_entity_id=entity.id,
                            scope_kind="ALL",
                            powers=["TICKET_CREATE", "TICKET_REBOUND"],
                            office_ids=[],
                            starts_at=timezone.now() - timedelta(days=1),
                            reason="Facultades expresas",
                        )
                    )
                    ticket = run(
                        lambda: services.create_ticket(
                            world.owner,
                            request_key=uuid4(),
                            title="Ticket representado",
                            description="Descripción sintética",
                            area_id=world.area.id,
                            location_kind="OFFICE",
                            location_id=office.id,
                            representation_id=representation.id,
                        )
                    )
                    run(lambda: services.assign_ticket(world.staff, ticket.id))
                    run(
                        lambda: services.resolve(
                            world.manager, ticket.id, solution="Solución representada"
                        )
                    )
                    first = partial(
                        RepresentationPower.objects.filter(
                            representation=representation, code="TICKET_REBOUND"
                        ).update,
                        is_active=False,
                    )
                    second = partial(
                        services.rebound,
                        world.owner,
                        ticket.id,
                        reason="Rebote con facultad vigente",
                    )
        if reverse:
            first, second = second, first
        outcomes, pids, blocked = ordered(pool, world.institution.id, first, second)
        if kind == "audit_failure":
            assert outcomes == (["committed", "rejected"] if reverse else ["rejected", "committed"])
            assert (
                run(lambda: ServiceTicket.objects.filter(institution=world.institution).count())
                == 1
            )
        else:
            assert outcomes == (
                ["committed", "committed"] if reverse else ["committed", "rejected"]
            )

        def snapshot() -> list[dict[str, Any]]:
            result = []
            for item in ServiceTicket.objects.filter(institution=world.institution):
                count = TicketTransition.objects.filter(ticket=item).count()
                assert count == item.transition_sequence
                assert (
                    TicketCycle.objects.filter(ticket=item).count() == item.current_cycle_number + 1
                )
                result.append(
                    {
                        "id": str(item.id),
                        "state": item.state,
                        "cycles": item.current_cycle_number + 1,
                        "transitions": count,
                    }
                )
            return result

        evidence_path(
            f"concurrency/f2-{kind}-{'reverse' if reverse else 'forward'}.json"
        ).write_text(
            json.dumps(
                {
                    "case": kind,
                    "order": "second_before_first" if reverse else "first_before_second",
                    "sessions": pids,
                    "observed_lock_wait": blocked,
                    "outcomes": outcomes,
                    "final_invariants": run(snapshot),
                    "status": "PASS",
                },
                indent=2,
            ),
            encoding="utf-8",
        )
