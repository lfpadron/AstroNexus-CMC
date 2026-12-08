"""Two PostgreSQL sessions with observed contention and controlled acquisition orders.

Scanner availability in the final case is controlled; it is not real ClamAV evidence.
"""

import json
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import timedelta
from functools import partial

import pytest
from apps.audit.models import AuditEvent
from apps.core.models import User
from apps.documents import files, reading, scheduled, search, services, workbooks
from apps.documents.models import (
    DocumentAcknowledgement,
    DocumentDraft,
    DocumentFile,
    DocumentVersion,
)
from apps.documents.validation import DEFAULT_POLICY
from apps.file_security import scanner
from apps.identity.authorization import identity_transaction
from apps.identity.models import RoleAssignment
from apps.real_estate.models import Office
from apps.real_estate_relationships.models import LegalRepresentation, OfficeAssignment
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from scripts.evidence import evidence_path
from tests.document_helpers import document_world, payload, prepared_draft, published_version
from tests.test_document_audiences import relationships
from tests.test_zz_identity_concurrency import isolated
from tests.test_zzzz_ticket_concurrency import ordered

pytestmark = pytest.mark.django_db

CASES = (
    "initial_publications",
    "new_versions",
    "edit_approval",
    "approve_role_revocation",
    "publish_role_revocation",
    "publish_audience_edit",
    "scheduled_cancel",
    "two_executors",
    "download_revoke",
    "download_restrict",
    "ack_supersede",
    "double_ack",
    "ack_occupancy_end",
    "ack_representation_end",
    "ack_suspend",
    "export_revocation",
    "category_inactive",
    "double_temporary_consumption",
    "modified_bytes",
    "audit_failure",
    "relationship_snapshot",
    "restriction_search",
    "policy_changed",
    "engine_changed",
)


@pytest.mark.parametrize(
    "reverse", [False, True], ids=["first_before_second", "second_before_first"]
)
@pytest.mark.parametrize("case", CASES)
def test_F3_CONC_001_ordered_transactions(case, reverse, settings, tmp_path, monkeypatch):
    with ThreadPoolExecutor(max_workers=2) as pool:

        def run(action):
            return pool.submit(isolated, action).result(timeout=60)

        world = run(lambda: document_world(settings, tmp_path))
        inst = world.institution.id

        def locked(action):
            with identity_transaction(institution_ids=[inst]):
                return action()

        def relations():
            with transaction.atomic():
                return relationships(world)

        data = (
            run(relations)
            if case in {"ack_occupancy_end", "ack_representation_end", "relationship_snapshot"}
            else None
        )
        groups = [{"institution": True}]
        actor = world.owner
        if case == "ack_occupancy_end":
            groups, actor = [{"relationships": ["OCCUPANT"]}], world.other
        if case == "ack_representation_end":
            groups, actor = [{"relationships": ["REPRESENTATIVE"]}], world.staff
        version = None
        published_cases = {
            "new_versions",
            "download_revoke",
            "download_restrict",
            "ack_supersede",
            "double_ack",
            "ack_occupancy_end",
            "ack_representation_end",
            "ack_suspend",
            "export_revocation",
            "relationship_snapshot",
            "restriction_search",
        }
        if case in published_cases:
            version = run(lambda: published_version(world, audience=groups))
        if case.startswith("ack_") or case in {"double_ack", "relationship_snapshot"}:
            file_id = run(lambda: version.files.get().file_id)
            run(lambda: reading.deliver(actor, version.id, file_id, download=False))

        def prepare(*, document_id=None, approve=True):
            draft = prepared_draft(world, document_id=document_id)
            services.review_action(world.editor, draft.id, "submit", expected_revision=2)
            if approve:
                services.review_action(world.approver, draft.id, "approve", expected_revision=2)
            return draft

        draft = None
        if case not in published_cases or case in {"new_versions", "ack_supersede"}:
            if case == "engine_changed":
                moment = timezone.now()
                engine = [scanner.EngineStatus(True, True, "1.5.5", "100", moment, "READY")]
                monkeypatch.setattr(scanner, "engine_status", lambda: engine[0])
                settings.FILE_SCAN_TRANSPORT = "tcp"
                monkeypatch.setattr(
                    scanner, "socket_command", lambda command, content=None: b"stream: OK"
                )
            draft = run(
                lambda: prepare(
                    document_id=version.document_id if version else None,
                    approve=case not in {"edit_approval", "approve_role_revocation"},
                )
            )

        def publish():
            return services.publish(world.publisher, draft.id, expected_revision=2)

        def edit():
            selected = list(DocumentFile.objects.filter(draft=draft).values_list("id", flat=True))
            return services.edit_draft(
                world.editor,
                draft.id,
                expected_revision=2,
                payload=payload(
                    title="Revisión concurrente",
                    audience=[{"roles": ["OWNER"]}],
                    file_ids=[str(value) for value in selected],
                ),
            )

        def revoke_role(membership, code):
            return locked(
                lambda: RoleAssignment.objects.filter(
                    membership=membership, role__code=code
                ).update(is_active=False)
            )

        def ack():
            return reading.acknowledge(actor, version.id, confirmed=True)

        schedule_rows = []
        search_counts = []
        if case in {"initial_publications", "new_versions"}:
            competing = run(lambda: prepare(document_id=draft.document_id))
            first, second = (
                publish,
                partial(services.publish, world.publisher, competing.id, expected_revision=2),
            )
        elif case == "edit_approval":
            first, second = (
                edit,
                partial(
                    services.review_action, world.approver, draft.id, "approve", expected_revision=2
                ),
            )
        elif case == "approve_role_revocation":
            first = partial(
                services.review_action, world.approver, draft.id, "approve", expected_revision=2
            )
            second = partial(revoke_role, world.supervisor_membership, "DOCUMENT_APPROVER")
        elif case == "publish_role_revocation":
            first, second = publish, partial(revoke_role, world.publisher_membership, "PUBLISHER")
        elif case == "publish_audience_edit":
            first, second = publish, edit
        elif case in {"scheduled_cancel", "two_executors"}:
            at = timezone.now() + timedelta(seconds=30)
            run(lambda: services.schedule(world.publisher, draft.id, expected_revision=2, at=at))
            monkeypatch.setattr(timezone, "now", lambda: at)

            def execute():
                rows = scheduled.publish_due(apply=True, confirmed=True)
                schedule_rows.extend(row for row in rows if row["draft_id"] == str(draft.id))
                return rows

            first = execute
            second = (
                partial(
                    services.cancel_schedule,
                    world.publisher,
                    draft.id,
                    expected_revision=2,
                    reason="Cancelación concurrente",
                )
                if case == "scheduled_cancel"
                else execute
            )
        elif case in {"download_revoke", "download_restrict"}:
            file_id = run(lambda: version.files.get().file_id)
            first = partial(reading.deliver, world.owner, version.id, file_id, download=True)
            second = partial(
                services.revoke_or_restrict,
                world.custodian,
                version.id,
                restriction=case == "download_restrict",
                reason="Medida concurrente",
            )
        elif case == "ack_supersede":
            first, second = ack, publish
        elif case == "double_ack":
            first = second = ack
        elif case == "ack_occupancy_end":
            first, second = (
                ack,
                lambda: locked(
                    lambda: OfficeAssignment.objects.filter(id=data.occupancy.id).update(
                        ends_at=timezone.now()
                    )
                ),
            )
        elif case == "ack_representation_end":
            first, second = (
                ack,
                lambda: locked(
                    lambda: LegalRepresentation.objects.filter(id=data.representation.id).update(
                        ends_at=timezone.now()
                    )
                ),
            )
        elif case == "ack_suspend":
            first, second = (
                ack,
                lambda: locked(
                    lambda: User.objects.filter(id=actor.actor_id).update(
                        account_state="SUSPENDED", is_active=False
                    )
                ),
            )
        elif case == "export_revocation":
            first = partial(
                workbooks.export, world.approver, {"version": str(version.id)}, nominal=True
            )
            second = partial(revoke_role, world.supervisor_membership, "DOCUMENT_SUPERVISOR")
        elif case in {"category_inactive", "policy_changed"}:
            config = deepcopy(DEFAULT_POLICY)
            if case == "policy_changed":
                config["text_search"] = False
            first = publish
            second = partial(
                services.configure_category,
                world.custodian,
                identifier=world.category.id,
                code="RULES",
                name="Reglamento concurrente",
                configuration=config,
                active=case != "category_inactive",
            )
        elif case == "double_temporary_consumption":
            first = second = publish
        elif case == "modified_bytes":
            item = run(lambda: DocumentFile.objects.get(draft=draft))
            first, second = (
                publish,
                lambda: locked(
                    lambda: files.file_path(item.id).write_bytes(b"synthetic corrupted cipher")
                ),
            )
        elif case == "audit_failure":
            original = services.event

            def fail(context, kind, entity, **kwargs):
                if kind == "published":
                    raise ValidationError("Synthetic publication audit failure")
                return original(context, kind, entity, **kwargs)

            monkeypatch.setattr(services, "event", fail)
            first, second = publish, edit
        elif case == "relationship_snapshot":
            first, second = (
                ack,
                lambda: locked(
                    lambda: Office.objects.filter(id=data.offices[0].id).update(
                        identifier="CONCURRENT-CODE"
                    )
                ),
            )
        elif case == "restriction_search":

            def find():
                result = search.search(world.owner, "Reglamento")
                search_counts.append(result["count"])
                return result

            first, second = (
                find,
                partial(
                    services.revoke_or_restrict,
                    world.custodian,
                    version.id,
                    restriction=True,
                    reason="Restricción concurrente",
                ),
            )
        else:

            def change_engine():
                def change():
                    engine[0] = scanner.EngineStatus(True, True, "1.5.5", "101", moment, "READY")

                return locked(change)

            first, second = publish, change_engine

        actions = (second, first) if reverse else (first, second)
        outcomes, pids, blocked = ordered(pool, inst, *actions)
        semantic = list(reversed(outcomes)) if reverse else outcomes
        facts = run(
            lambda: {
                "versions": DocumentVersion.objects.filter(institution_id=inst).count(),
                "acknowledgements": DocumentAcknowledgement.objects.filter(
                    institution_id=inst
                ).count(),
                "consumed_files": DocumentFile.objects.filter(
                    institution_id=inst, consumed_at__isnull=False
                ).count(),
                "publication_audits": AuditEvent.objects.filter(
                    institution_id=inst, event_type="document.published"
                ).count(),
            }
        )
        assert facts["versions"] == facts["publication_audits"] == facts["consumed_files"]
        if case in {"initial_publications", "new_versions", "double_temporary_consumption"}:
            assert sorted(outcomes) == ["committed", "rejected"]
            assert facts["versions"] == (2 if case == "new_versions" else 1)
        elif case == "edit_approval":
            assert semantic == (
                ["committed", "committed"] if reverse else ["committed", "rejected"]
            )
            assert run(lambda: DocumentDraft.objects.get(id=draft.id).state) == "DRAFT"
        elif case == "publish_audience_edit":
            assert sorted(outcomes) == ["committed", "rejected"]
            assert facts["versions"] == int(not reverse)
        elif case == "double_ack":
            assert outcomes == ["committed", "committed"] and facts["acknowledgements"] == 1
        elif case == "scheduled_cancel":
            assert facts["versions"] == int(not reverse)
            assert sum(row["applied"] for row in schedule_rows) == int(not reverse)
        elif case == "two_executors":
            assert facts["versions"] == 1 and sum(row["applied"] for row in schedule_rows) == 1
        elif case == "audit_failure":
            assert semantic == ["rejected", "committed"] and facts["versions"] == 0
        elif case == "relationship_snapshot":
            codes = run(
                lambda: list(
                    DocumentAcknowledgement.objects.get(version=version).offices.values_list(
                        "office_code", flat=True
                    )
                )
            )
            assert ("CONCURRENT-CODE" in codes) == reverse and len(codes) == 2
        elif case == "restriction_search":
            assert search_counts == [0 if reverse else 1]
        else:
            assert semantic == (
                ["rejected", "committed"] if reverse else ["committed", "committed"]
            )
            if case.startswith("ack_"):
                assert facts["acknowledgements"] == int(not reverse)
            if case in {
                "publish_role_revocation",
                "category_inactive",
                "policy_changed",
                "modified_bytes",
                "engine_changed",
            }:
                assert facts["versions"] == int(not reverse)
        evidence_path(
            f"concurrency/document-{case}-{'reverse' if reverse else 'forward'}.json"
        ).write_text(
            json.dumps(
                {
                    "case": case,
                    "reverse": reverse,
                    "status": "PASS",
                    "sessions": pids,
                    "lock_observed": blocked,
                    "outcomes": outcomes,
                    "invariants": facts,
                    "scanner": "controlled transport"
                    if case == "engine_changed"
                    else "synthetic exact allowlist",
                    "coverage_limit": "Two controlled orders; not every possible interleaving.",
                },
                indent=2,
            ),
            encoding="utf-8",
        )
