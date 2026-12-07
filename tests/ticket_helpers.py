"""Synthetic actors with explicit roles; sessions still use production authorization."""

from types import SimpleNamespace
from uuid import uuid4

from apps.core.models import User
from apps.identity.models import (
    Company,
    InstitutionMembership,
    PersonProfile,
    ServiceArea,
    StaffAssignment,
)
from apps.identity.provisioning import assign_initial_roles, seed_policy
from apps.tickets.services import create_ticket
from django.utils import timezone

from tests.identity_helpers import context_for
from tests.test_identity_foundation import institution


def ticket_world():
    owner = institution()
    seed_policy()
    company = Company.objects.create(
        institution=owner, code="SYNTHETIC", name="Servicios sintéticos"
    )
    area = ServiceArea.objects.create(institution=owner, code="MAINT", name="Mantenimiento")
    other_area = ServiceArea.objects.create(institution=owner, code="CLEAN", name="Limpieza")
    result = SimpleNamespace(institution=owner, area=area, other_area=other_area, company=company)
    for name, role, target in [
        ("owner", "OWNER", None),
        ("other", "OWNER", None),
        ("staff", "SERVICE_STAFF", area),
        ("manager", "AREA_MANAGER", area),
        ("receiver", "AREA_MANAGER", other_area),
        ("coordinator", "TICKET_COORDINATOR", None),
        ("supervisor", "TICKET_SUPERVISOR", None),
        ("publisher", "PUBLISHER", None),
        ("technical", "SYSTEM_ADMIN", None),
    ]:
        user = User.objects.create_user(
            f"{name}-{uuid4().hex}@example.test", email_verified_at=timezone.now()
        )
        PersonProfile.objects.create(
            user=user, first_name="Persona", last_name=name, primary_phone="+52 555 000 0000"
        )
        membership = InstitutionMembership.objects.create(institution=owner, user=user)
        assign_initial_roles(membership, [role])
        if target:
            StaffAssignment.objects.create(
                membership=membership,
                company=company,
                service_area=target,
                is_manager=role == "AREA_MANAGER",
            )
        setattr(result, name, context_for(user, membership))
        setattr(result, name + "_membership", membership)
    return result


def new_ticket(world, **values):
    return create_ticket(
        world.owner,
        request_key=values.pop("request_key", uuid4()),
        title="Luminaria sintética",
        description="Descripción original sintética",
        area_id=world.area.id,
        location_description="Vestíbulo general",
        **values,
    )
