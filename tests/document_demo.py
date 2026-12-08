"""Synthetic documentary walkthroughs built through the real domain services."""

import hashlib
import json
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import patch

from apps.core.models import User
from apps.documents import audiences, files, reading, services, workbooks
from apps.documents.models import (
    Document,
    DocumentAccessEvent,
    DocumentDraft,
    DocumentVersion,
)
from apps.documents.validation import DEFAULT_POLICY
from apps.identity.local_files import private_write
from apps.identity.models import InstitutionMembership
from apps.identity.provisioning import assign_initial_roles, seed_policy
from apps.real_estate.models import Office
from apps.real_estate_relationships import services as registry
from apps.real_estate_relationships.models import (
    LegalRepresentation,
    OfficeOwnership,
    PersonRecord,
    RepresentationPower,
)
from django.conf import settings
from django.db import connection
from django.utils import timezone

from scripts.evidence import ROOT, evidence_path
from tests.document_helpers import payload
from tests.identity_helpers import context_for
from tests.test_document_validation import xlsx_bytes


def seed_documents(directory: Path) -> dict[str, Any]:
    if (
        not str(connection.settings_dict["NAME"]).startswith("f3_demo_")
        or Document.objects.exists()
    ):
        raise ValueError("A fresh isolated F3 clone is required")
    fixture = json.loads((directory / "browser-ticket-fixture.json").read_text(encoding="utf-8"))
    users = fixture["users"]
    seed_policy()
    anchor = timezone.now() - timedelta(hours=1)
    for label, roles in (
        ("manager", ["DOCUMENT_EDITOR"]),
        ("supervisor", ["DOCUMENT_APPROVER", "DOCUMENT_SUPERVISOR"]),
        ("coordinator", ["DOCUMENT_CUSTODIAN"]),
    ):
        member = InstitutionMembership.objects.get(user_id=users[label]["id"])
        assign_initial_roles(member, roles, starts_at=anchor)

    def context(label: str) -> Any:
        user = User.objects.get(id=users[label]["id"])
        return context_for(
            user, InstitutionMembership.objects.get(user=user), mfa="secret" in users[label]
        )

    actors = {
        label: context(label)
        for label in (
            "manager",
            "supervisor",
            "coordinator",
            "publisher",
            "owner",
            "committee",
            "multiple",
            "admin2",
        )
    }
    institution = actors["owner"].institution_id
    assets = json.loads((ROOT / "outputs/F3/assets/manifest.json").read_text(encoding="utf-8"))
    contents = {name: (ROOT / value["path"]).read_bytes() for name, value in assets.items()}
    if any(
        hashlib.sha256(contents[name]).hexdigest() != value["sha256"]
        for name, value in assets.items()
    ):
        raise ValueError("Synthetic asset integrity check failed")
    contents["annex"] = xlsx_bytes()
    contents["rejected"] = b"%PDF-1.7\nsynthetic invalid structure\n%%EOF\n"
    settings.DOCUMENTS_SYNTHETIC_FILES = True
    settings.DOCUMENTS_SYNTHETIC_HASHES = tuple(
        hashlib.sha256(value).hexdigest() for value in contents.values()
    )
    settings.FILE_SCAN_TRANSPORT = "disabled"
    settings.TICKETS_SYNTHETIC_UPLOADS = True
    settings.TICKETS_SYNTHETIC_HASHES = fixture["tickets"]["synthetic_hashes"]
    categories = {}
    for code, name, changes in (
        ("RULES", "Reglamentos institucionales", {}),
        ("FINANCE", "Estados financieros", {"formats": ["PDF", "XLSX"], "modality": "PERIODIC"}),
        ("MINUTES", "Actas del comité", {}),
        (
            "CIRCULAR",
            "Circulares institucionales",
            {"approval_required": False, "separation_required": False},
        ),
        ("CONTRACT", "Documentos individuales", {"modality": "INDIVIDUAL"}),
    ):
        policy = deepcopy(DEFAULT_POLICY)
        policy.update(changes)
        categories[code] = services.configure_category(
            actors["coordinator"], code=code, name=name, configuration=policy
        )
    examples = {}

    def make(
        title: str,
        *,
        code: str = "RULES",
        asset: str = "general",
        document_id: Any = None,
        period: tuple[date, date] | None = None,
        audience: list[dict[str, Any]] | None = None,
        annex: bool = False,
        schedule: bool = False,
        review_only: bool = False,
        **changes: Any,
    ) -> Any:
        values = payload(title=title, audience=audience or [{"institution": True}], **changes)
        arguments = (
            {"period_kind": "MONTH", "period_start": period[0], "period_end": period[1]}
            if period
            else {}
        )
        draft = services.create_draft(
            actors["manager"],
            category_id=categories[code].id,
            document_id=document_id,
            payload=values,
            **arguments,
        )
        selected = []
        for key in [asset, "annex"] if annex else [asset]:
            item = files.stage_file(
                actors["manager"],
                draft.id,
                expected_revision=1,
                name=key + (".xlsx" if key == "annex" else ".pdf"),
                content=contents[key],
            )
            if item.validation_state != "ACCEPTED":
                raise RuntimeError(
                    "Synthetic fixture failed structural validation: " + item.diagnostic
                )
            selected.append(str(item.id))
        values["file_ids"] = selected
        services.edit_draft(actors["manager"], draft.id, expected_revision=1, payload=values)
        if categories[code].current_policy.configuration["approval_required"]:
            services.review_action(actors["manager"], draft.id, "submit", expected_revision=2)
            if review_only:
                return draft
            services.review_action(actors["supervisor"], draft.id, "approve", expected_revision=2)
        if schedule:
            return services.schedule(
                actors["publisher"],
                draft.id,
                expected_revision=2,
                at=timezone.now() + timedelta(days=1),
            )
        return services.publish(actors["publisher"], draft.id, expected_revision=2)

    prior = None
    for number in range(1, 4):
        version = make(
            f"Reglamento institucional sintético, versión {number}",
            asset=f"rules-v{number}",
            document_id=prior.document_id if prior else None,
        )
        examples[f"rules_v{number}"] = str(version.id)
        if number == 1:
            reading.deliver(
                actors["owner"], version.id, version.files.get().file_id, download=False
            )
            reading.acknowledge(actors["owner"], version.id, confirmed=True)
        prior = version
    for month in (10, 11, 12):
        end = (
            date(2027, 1, 1) - timedelta(days=1)
            if month == 12
            else date(2026, month + 1, 1) - timedelta(days=1)
        )
        version = make(
            f"Estado financiero sintético, {month:02d}/2026",
            code="FINANCE",
            asset="finance",
            period=(date(2026, month, 1), end),
            annex=month == 12,
        )
        examples[f"finance_{month}"] = str(version.id)
        if month == 11:
            correction = make(
                "Estado financiero corregido, 11/2026",
                code="FINANCE",
                asset="finance",
                document_id=version.document_id,
            )
            examples["finance_correction"] = str(correction.id)
    examples["committee"] = str(
        make(
            "Acta privada del comité sintético",
            code="MINUTES",
            asset="committee",
            audience=[{"committee": True}],
        ).id
    )
    examples["assembly"] = str(
        make("Acta de asamblea sintética", code="MINUTES", asset="committee").id
    )
    examples["untracked"] = str(
        make(
            "Circular sin seguimiento individual", code="CIRCULAR", track=False, acknowledge=False
        ).id
    )
    examples["optional_reading"] = str(
        make(
            "Circular con consultas sin confirmación",
            code="CIRCULAR",
            track=True,
            acknowledge=False,
        ).id
    )
    examples["no_text"] = str(
        make("Aviso con imagen sin texto extraíble", code="CIRCULAR", asset="no-text").id
    )
    examples["future"] = str(
        make(
            "Circular de vigencia futura",
            code="CIRCULAR",
            valid_from=(timezone.now() + timedelta(days=2)).isoformat(),
        ).id
    )
    examples["scheduled"] = str(
        make("Publicación programada sin ejecutor permanente", schedule=True).id
    )
    for label, restricted in (("revoked", False), ("restricted", True)):
        version = make("Documento sintético " + label)
        services.revoke_or_restrict(
            actors["coordinator"],
            version.id,
            restriction=restricted,
            reason="Medida de demostración sintética",
        )
        examples[label] = str(version.id)
    past = timezone.now() - timedelta(minutes=30)
    with patch.object(timezone, "now", lambda: past):
        examples["expired"] = str(
            make(
                "Documento vencido de demostración",
                valid_until=(past + timedelta(minutes=5)).isoformat(),
            ).id
        )
    office = audiences.associations(actors["owner"].actor_id, institution)[0].office
    for label, title, group in (
        ("owners", "propietarios", {"relationships": ["OWNER"]}),
        ("occupants", "ocupantes", {"relationships": ["OCCUPANT"]}),
        ("office", "un consultorio", {"offices": [str(office.id)]}),
        ("floor", "un piso", {"floors": [str(office.floor_id)]}),
    ):
        examples[label] = str(
            make("Aviso sintético para " + title, code="CIRCULAR", audience=[group]).id
        )
    examples["owners_floor"] = str(
        make(
            "Aviso para propietarios del piso sintético",
            code="CIRCULAR",
            audience=[{"relationships": ["OWNER"], "floors": [str(office.floor_id)]}],
        ).id
    )
    person = PersonRecord.objects.filter(
        institution_id=institution, profile__user_id=actors["multiple"].actor_id
    ).first()
    representation = LegalRepresentation.objects.filter(
        institution_id=institution, person=person, is_active=True
    ).first()
    if representation:
        RepresentationPower.objects.get_or_create(
            representation=representation, code="DOCUMENT_VIEW"
        )
    examples["representatives"] = str(
        make(
            "Aviso para representantes con facultad documental",
            code="CIRCULAR",
            audience=[{"relationships": ["REPRESENTATIVE"]}],
        ).id
    )
    for example in ("rules_v3", "representatives"):
        version = DocumentVersion.objects.get(id=examples[example])
        reading.deliver(actors["multiple"], version.id, version.files.get().file_id, download=True)
        reading.acknowledge(actors["multiple"], version.id, confirmed=True)
    owner_person = PersonRecord.objects.get(
        institution_id=institution, profile__user_id=actors["owner"].actor_id
    )
    assert person is not None
    # Add and end only relationships created by this fresh F3 demonstration.
    occupied = OfficeOwnership.objects.filter(person__in=[owner_person, person]).values("office_id")
    handover_office = (
        Office.objects.filter(building__campus__institution_id=institution, is_active=True)
        .exclude(id__in=occupied)
        .order_by("identifier")
        .first()
    )
    assert handover_office is not None
    temporary_owner = registry.create_ownership(
        actors["admin2"],
        reference="F3-HANDOVER-OLD",
        office_id=handover_office.id,
        person_id=owner_person.id,
        starts_at=anchor,
        reason="Titularidad sintética temporal F3",
    )
    handover = make(
        "Lectura con cambio de titularidad sintético",
        code="CIRCULAR",
        audience=[{"offices": [str(handover_office.id)], "relationships": ["OWNER"]}],
    )
    reading.deliver(actors["owner"], handover.id, handover.files.get().file_id, download=True)
    reading.acknowledge(actors["owner"], handover.id, confirmed=True)
    registry.revise_relationship(
        actors["admin2"],
        "ownership",
        temporary_owner.id,
        reason="Fin de titularidad sintética para demostrar historia documental",
    )
    registry.create_ownership(
        actors["admin2"],
        reference="F3-HANDOVER-NEW",
        office_id=handover_office.id,
        person_id=person.id,
        starts_at=timezone.now(),
        reason="Nuevo destinatario sintético F3",
    )
    assert not audiences.match_user(
        actors["owner"].actor_id, institution, handover.audience.groups
    ).allowed
    assert audiences.match_user(
        actors["multiple"].actor_id, institution, handover.audience.groups
    ).allowed
    assert not handover.acknowledgements.filter(actor_id=actors["multiple"].actor_id).exists()
    examples["handover"] = str(handover.id)
    examples["review_draft"] = str(
        make("Revisión pendiente para recorrido de aprobación", review_only=True).id
    )
    rejected = services.create_draft(
        actors["manager"],
        category_id=categories["CIRCULAR"].id,
        payload=payload(title="Archivo estructuralmente rechazado"),
    )
    item = files.stage_file(
        actors["manager"],
        rejected.id,
        expected_revision=1,
        name="rejected.pdf",
        content=contents["rejected"],
    )
    assert item.validation_state == "REJECTED"
    examples["rejected_draft"] = str(rejected.id)
    review = services.create_draft(
        actors["manager"],
        category_id=categories["RULES"].id,
        payload=payload(title="Borrador para recorrido manual"),
    )
    examples["manual_draft"] = str(review.id)
    fixture["documents"] = {
        "examples": examples,
        "synthetic_hashes": list(settings.DOCUMENTS_SYNTHETIC_HASHES),
        "categories": {key: str(value.id) for key, value in categories.items()},
        "asset_files": {key: str(ROOT / value["path"]) for key, value in assets.items()},
    }
    private_write(directory / "browser-document-fixture.json", json.dumps(fixture).encode())
    for nominal in (False, True):
        content = workbooks.export(
            actors["supervisor"], {"version": examples["rules_v3"]}, nominal=nominal
        )
        path = evidence_path(
            "demo/lectura-" + ("nominal" if nominal else "agregada") + ".xlsx", output=True
        )
        with path.open("xb") as stream:
            stream.write(content)
    return {
        "status": "PASS",
        "synthetic_only": True,
        "real_scanner": "BLOCKED",
        "persistent_schedule": False,
        "source_f2_unchanged": True,
        "examples": examples,
        "counts": {
            "documents": Document.objects.count(),
            "versions": DocumentVersion.objects.count(),
            "drafts": DocumentDraft.objects.count(),
            "events": DocumentAccessEvent.objects.count(),
            "offices": Office.objects.count(),
            "persons": PersonRecord.objects.count(),
            "users": User.objects.count(),
        },
    }
