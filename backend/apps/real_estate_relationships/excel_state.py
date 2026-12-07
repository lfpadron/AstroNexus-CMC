"""Canonical private snapshots for plan comparison and compatible exports."""

from datetime import UTC, datetime
from typing import Any, cast
from uuid import UUID

from apps.identity.models import (
    PersonProfile,
    ProfessionalProfile,
    ProfessionalSpecialty,
    Specialty,
)
from apps.real_estate.models import Building, Campus, Floor, Institution, Office
from apps.real_estate.queries import office_query
from apps.real_estate.services import digest

from .models import (
    LegalEntity,
    LegalRepresentation,
    OfficeAssignment,
    OfficeOwnership,
    PersonRecord,
    RepresentationOffice,
    RepresentationPower,
)


def date_text(value: datetime | None) -> str:
    return value.astimezone(UTC).isoformat() if value else ""


def registry_state(institution_id: UUID) -> dict[str, Any]:
    state: dict[str, Any] = {
        key: {}
        for key in (
            "persons",
            "legal_entities",
            "ownership",
            "representatives",
            "occupants",
            "offices",
            "specialties",
            "buildings",
        )
    }
    state["additional"] = {}
    for addition in ProfessionalSpecialty.objects.filter(
        is_active=True, profile__person_record__institution_id=institution_id
    ).values_list("profile__person_record__reference", "specialty__code"):
        state["additional"].setdefault(addition[0], set()).add(addition[1])
    for specialty in Specialty.objects.filter(institution_id=institution_id):
        state["specialties"][specialty.code] = {
            "id": str(specialty.id),
            "name": specialty.name,
            "active": specialty.is_active,
        }
    for person in PersonRecord.objects.filter(institution_id=institution_id).select_related(
        "profile", "professional_profile__primary_specialty"
    ):
        profile = person.professional_profile
        state["persons"][person.reference] = {
            "id": str(person.id),
            "reference": person.reference,
            "first_name": person.profile.first_name,
            "last_name": person.profile.last_name,
            "email": person.email,
            "primary_phone": person.profile.primary_phone,
            "is_doctor": "Sí" if profile.is_doctor else "No",
            "is_owner": "Sí" if profile.is_owner else "No",
            "primary_specialty": profile.primary_specialty.code
            if profile.primary_specialty
            else "",
            "is_active": "Sí" if person.is_active else "No",
            "account_id": str(person.profile.user_id) if person.profile.user_id else "",
        }
    for entity in LegalEntity.objects.filter(institution_id=institution_id):
        state["legal_entities"][entity.reference] = {
            "id": str(entity.id),
            "reference": entity.reference,
            "legal_name": entity.legal_name,
            "trade_name": entity.trade_name,
            "tax_identifier": entity.tax_identifier,
            "email": entity.email,
            "primary_phone": entity.phone,
            "is_active": "Sí" if entity.is_active else "No",
        }
    for building in (
        Building.objects.filter(campus__institution_id=institution_id)
        .select_related("campus__institution")
        .prefetch_related("floors")
    ):
        state["buildings"][str(building.id)] = {
            "id": str(building.id),
            "code": building.code,
            "name": building.name,
            "active": building.is_active
            and building.campus.is_active
            and building.campus.institution.is_active,
            "floors": {
                floor.code: {"id": str(floor.id), "name": floor.name, "active": floor.is_active}
                for floor in building.floors.all()
            },
        }
    for office in office_query().filter(building__campus__institution_id=institution_id):
        state["offices"][(str(office.building_id), office.identifier)] = {
            "id": str(office.id),
            "building": str(office.building_id),
            "identifier": office.identifier,
            "floor": office.floor.code,
            "description": office.description,
            "active": "Sí" if office.is_active else "No",
            "available": bool(cast(Any, office).is_effectively_active),
        }
    for mode, model in (
        ("ownership", OfficeOwnership),
        ("representatives", LegalRepresentation),
        ("occupants", OfficeAssignment),
    ):
        related = (
            ("office", "person", "legal_entity")
            if mode == "ownership"
            else ("person", "legal_entity")
            if mode == "representatives"
            else ("office", "person")
        )
        for item in model.objects.filter(institution_id=institution_id).select_related(*related):
            row = {
                "id": str(item.id),
                "reference": item.reference,
                "starts_at": date_text(item.starts_at),
                "ends_at": date_text(item.ends_at),
                "administrative_reference": item.administrative_reference,
                "is_active": item.is_active,
            }
            if isinstance(item, OfficeOwnership):
                assert item.person is not None or item.legal_entity is not None
                row.update(
                    building=str(item.office.building_id),
                    office=item.office.identifier,
                    owner_type="PERSON" if item.person_id else "LEGAL_ENTITY",
                    owner=item.person.reference
                    if item.person
                    else item.legal_entity.reference
                    if item.legal_entity
                    else "",
                    percentage=format(item.percentage.normalize(), "f")
                    if item.percentage is not None
                    else "",
                )
            elif isinstance(item, LegalRepresentation):
                row.update(
                    legal_entity=item.legal_entity.reference,
                    person=item.person.reference,
                    scope_kind=item.scope_kind,
                )
            else:
                row.update(
                    person=item.person.reference,
                    building=str(item.office.building_id),
                    office=item.office.identifier,
                    occupancy_type=item.occupancy_type,
                )
            state[mode][item.reference] = row
    state["powers"], state["scope"] = {}, {}
    for power in RepresentationPower.objects.filter(
        representation__institution_id=institution_id, is_active=True
    ).values_list("representation__reference", "code"):
        state["powers"].setdefault(power[0], set()).add(power[1])
    for scope in RepresentationOffice.objects.filter(
        representation__institution_id=institution_id, is_active=True
    ).values_list("representation__reference", "office__building_id", "office__identifier"):
        state["scope"].setdefault(scope[0], set()).add((str(scope[1]), scope[2]))
    return state


def context_hash(institution_id: UUID) -> str:
    """Only the digest leaves the private service; values are never written to evidence."""
    queries = [
        Institution.objects.filter(id=institution_id),
        Campus.objects.filter(institution_id=institution_id),
        Building.objects.filter(campus__institution_id=institution_id),
        Floor.objects.filter(building__campus__institution_id=institution_id),
        Office.objects.filter(building__campus__institution_id=institution_id),
        PersonRecord.objects.filter(institution_id=institution_id),
        PersonProfile.objects.filter(personrecord__institution_id=institution_id),
        ProfessionalProfile.objects.filter(person_record__institution_id=institution_id),
        ProfessionalSpecialty.objects.filter(profile__person_record__institution_id=institution_id),
        Specialty.objects.filter(institution_id=institution_id),
        LegalEntity.objects.filter(institution_id=institution_id),
        OfficeOwnership.objects.filter(institution_id=institution_id),
        OfficeAssignment.objects.filter(institution_id=institution_id),
        LegalRepresentation.objects.filter(institution_id=institution_id),
        RepresentationPower.objects.filter(representation__institution_id=institution_id),
        RepresentationOffice.objects.filter(representation__institution_id=institution_id),
    ]
    return digest([list(query.order_by("id").values()) for query in queries])
