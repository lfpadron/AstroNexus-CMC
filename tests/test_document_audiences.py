from types import SimpleNamespace

import pytest
from apps.documents import audiences, queries, reading
from apps.identity.models import PersonProfile
from apps.real_estate.models import Office
from apps.real_estate.services import LocalContext, create_entity
from apps.real_estate_relationships.models import (
    LegalEntity,
    LegalRepresentation,
    OfficeAssignment,
    OfficeOwnership,
    PersonRecord,
    RepresentationPower,
)
from django.core.exceptions import PermissionDenied
from django.utils import timezone

from tests.document_helpers import document_world, published_version
from tests.test_identity_real_estate import building_for

pytestmark = pytest.mark.django_db


def relationships(world):
    building = building_for(world.owner)
    floors = [
        create_entity(
            "floor",
            parent=building,
            context=LocalContext(),
            code=f"P{number}",
            name=f"Piso {number}",
            sort_order=number,
        )
        for number in (8, 9)
    ]
    offices = [
        Office.objects.get(
            id=create_entity(
                "office", parent=floor, context=LocalContext(), identifier=f"SYN-{index}"
            ).id
        )
        for index, floor in enumerate([floors[0], floors[1], floors[1]], 1)
    ]
    people = {}
    for name in ("owner", "other", "staff"):
        context = getattr(world, name)
        people[name] = PersonRecord.objects.create(
            institution=world.institution,
            reference="P-" + name.upper(),
            profile=PersonProfile.objects.get(user_id=context.actor_id),
        )
    common = {
        "institution": world.institution,
        "recorded_by_id": world.custodian.actor_id,
        "reason": "Relación sintética",
    }
    owner = OfficeOwnership.objects.create(
        **common, reference="OWN-1", office=offices[0], person=people["owner"]
    )
    second = OfficeOwnership.objects.create(
        **common, reference="OWN-2", office=offices[1], person=people["owner"]
    )
    occupancy = OfficeAssignment.objects.create(
        **common,
        reference="OCC-1",
        office=offices[0],
        person=people["other"],
        occupancy_type="TENANT",
    )
    entity = LegalEntity.objects.create(
        institution=world.institution, reference="ENT-1", legal_name="Entidad sintética"
    )
    OfficeOwnership.objects.create(
        **common, reference="OWN-3", office=offices[2], legal_entity=entity
    )
    representation = LegalRepresentation.objects.create(
        **common, reference="REP-1", legal_entity=entity, person=people["staff"], scope_kind="ALL"
    )
    power = RepresentationPower.objects.create(representation=representation, code="DOCUMENT_VIEW")
    return SimpleNamespace(
        building=building,
        floors=floors,
        offices=offices,
        people=people,
        owner=owner,
        second=second,
        occupancy=occupancy,
        entity=entity,
        representation=representation,
        power=power,
    )


@pytest.mark.parametrize(
    "kind,expected",
    [
        ("owners", {"owner"}),
        ("occupants", {"other"}),
        ("representatives", {"staff"}),
        ("owner_floor8", {"owner"}),
        ("owner_floor9", {"owner"}),
        ("union", {"owner", "other"}),
        ("role_and_relation", set()),
    ],
)
def test_F3_AUD_001_dimension_intersection_group_union(kind, expected, settings, tmp_path):
    world = document_world(settings, tmp_path)
    data = relationships(world)
    groups = {
        "owners": [{"relationships": ["OWNER"]}],
        "occupants": [{"relationships": ["OCCUPANT"]}],
        "representatives": [{"relationships": ["REPRESENTATIVE"]}],
        "owner_floor8": [{"relationships": ["OWNER"], "floors": [str(data.floors[0].id)]}],
        "owner_floor9": [{"relationships": ["OWNER"], "floors": [str(data.floors[1].id)]}],
        "union": [{"relationships": ["OWNER"]}, {"relationships": ["OCCUPANT"]}],
        "role_and_relation": [{"roles": ["SERVICE_STAFF"], "relationships": ["OWNER"]}],
    }[kind]
    actual = {
        name
        for name in ("owner", "other", "staff")
        if audiences.match_user(getattr(world, name).actor_id, world.institution.id, groups).allowed
    }
    assert actual == expected


def test_F3_AUD_002_snapshot_all_offices_and_actual_actor(settings, tmp_path):
    world = document_world(settings, tmp_path)
    data = relationships(world)
    version = published_version(
        world, audience=[{"offices": [str(data.offices[0].id)], "relationships": ["OWNER"]}]
    )
    reading.deliver(world.owner, version.id, version.files.get().file_id, download=False)
    ack = reading.acknowledge(world.owner, version.id, confirmed=True)
    assert set(ack.offices.values_list("office_id", flat=True)) == {
        data.offices[0].id,
        data.offices[1].id,
    }
    assert ack.offices.filter(provided_access=True).get().office_id == data.offices[0].id
    old_codes = list(ack.offices.values_list("office_code", flat=True))
    Office.objects.filter(id=data.offices[0].id).update(identifier="RENAMED-SYN")
    OfficeOwnership.objects.filter(id=data.owner.id).update(ends_at=timezone.now())
    assert list(ack.offices.values_list("office_code", flat=True)) == old_codes
    assert not queries.visible_versions(world.owner).exists()
    assert version.acknowledgements.count() == 1


def test_F3_AUD_003_new_owner_gets_pending_without_inheriting_ack(settings, tmp_path):
    world = document_world(settings, tmp_path)
    data = relationships(world)
    version = published_version(
        world, audience=[{"offices": [str(data.offices[0].id)], "relationships": ["OWNER"]}]
    )
    reading.deliver(world.owner, version.id, version.files.get().file_id, download=True)
    reading.acknowledge(world.owner, version.id, confirmed=True)
    OfficeOwnership.objects.filter(id=data.owner.id).update(ends_at=timezone.now())
    OfficeOwnership.objects.create(
        institution=world.institution,
        recorded_by_id=world.custodian.actor_id,
        reference="NEW-OWNER",
        reason="Cambio sintético",
        office=data.offices[0],
        person=data.people["other"],
    )
    assert reading.pending_versions(world.other) == [version]
    assert not version.acknowledgements.filter(actor_id=world.other.actor_id).exists()
    with pytest.raises(PermissionDenied):
        reading.deliver(world.owner, version.id, version.files.get().file_id, download=True)


def test_F3_AUD_004_representation_is_actual_person_and_live_power(settings, tmp_path):
    world = document_world(settings, tmp_path)
    data = relationships(world)
    version = published_version(world, audience=[{"relationships": ["REPRESENTATIVE"]}])
    reading.deliver(world.staff, version.id, version.files.get().file_id, download=False)
    ack = reading.acknowledge(world.staff, version.id, confirmed=True)
    assert ack.actor_id == world.staff.actor_id
    assert ack.offices.get().represented_entity_id == data.entity.id
    # Keep the representation valid with a different, non-documentary power.
    RepresentationPower.objects.create(representation=data.representation, code="TICKET_CREATE")
    data.power.is_active = False
    data.power.save(update_fields=["is_active", "updated_at"])
    assert not queries.visible_versions(world.staff).exists()
    assert version.acknowledgements.get().actor_id == world.staff.actor_id


def test_F3_AUD_005_people_without_account_not_in_denominator(settings, tmp_path):
    world = document_world(settings, tmp_path)
    data = relationships(world)
    profile = PersonProfile.objects.create(first_name="Sin", last_name="Cuenta sintética")
    person = PersonRecord.objects.create(
        institution=world.institution, reference="NO-ACCOUNT", profile=profile
    )
    OfficeAssignment.objects.create(
        institution=world.institution,
        recorded_by_id=world.custodian.actor_id,
        reference="OCC-NO-ACCOUNT",
        reason="Relación sintética",
        office=data.offices[0],
        person=person,
        occupancy_type="AUTHORIZED_OCCUPANT",
    )
    version = published_version(world, audience=[{"institution": True}])
    result = reading.metrics(world.approver, version.id)
    assert result["people_without_accounts"] == 1
    assert result["denominator"] == result["current_recipients"]
    assert version.recipients.filter(kind="NO_ACCOUNT", person=person, user__isnull=True).exists()
