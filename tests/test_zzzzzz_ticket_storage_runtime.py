"""Committed storage recovery and actual PostgreSQL runtime privileges."""

import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from unittest.mock import patch

import psycopg
import pytest
from apps.tickets import attachments
from apps.tickets.models import TicketAttachment
from cryptography.fernet import Fernet
from django.core.exceptions import ValidationError
from django.db import connection
from dotenv import dotenv_values

from scripts.evidence import evidence_path
from scripts.grant_runtime import grant
from tests.test_ticket_attachments import synthetic_image
from tests.test_zz_identity_concurrency import isolated
from tests.ticket_helpers import new_ticket, ticket_world

pytestmark = pytest.mark.django_db


def test_FILE_COMMIT_001_response_failure_after_real_commit(settings: Any, tmp_path: Path) -> None:
    settings.IDENTITY_ENCRYPTION_KEYS = Fernet.generate_key().decode("ascii")
    settings.IDENTITY_PRIVATE_ROOT = tmp_path / "private"
    payload = synthetic_image()
    settings.TICKETS_SYNTHETIC_UPLOADS = True
    settings.TICKETS_SYNTHETIC_HASHES = (hashlib.sha256(payload).hexdigest(),)
    with ThreadPoolExecutor(max_workers=1) as pool:

        def run(action: Any) -> Any:
            return pool.submit(isolated, action).result(timeout=45)

        world = run(ticket_world)
        ticket = run(lambda: new_ticket(world))
        staged = run(
            lambda: attachments.stage_files(
                world.owner,
                ticket.id,
                [("foto.png", payload, "image/png")],
                visibility="REQUESTER_VISIBLE",
            )
        )[0]

        def publish_then_response_failure() -> None:
            attachments.publish_files(
                world.owner, ticket.id, [staged.id], caption="Publicación sintética"
            )
            assert connection.get_autocommit()
            raise OSError("synthetic response failure after commit")

        with pytest.raises(OSError):
            run(publish_then_response_failure)
        item = run(lambda: TicketAttachment.objects.get(ticket=ticket))
        assert run(lambda: attachments.download(world.owner, ticket.id, item.id))[0]
        with pytest.raises(ValidationError):
            run(
                lambda: attachments.publish_files(
                    world.owner, ticket.id, [staged.id], caption="Reenvío"
                )
            )
        assert run(lambda: TicketAttachment.objects.filter(ticket=ticket).count()) == 1
        evidence_path("storage-real-commit.json").write_text(
            json.dumps(
                {
                    "status": "PASS",
                    "independent_connections": True,
                    "committed_publications": 1,
                    "retry_rejected": True,
                    "download_valid": True,
                }
            ),
            encoding="utf-8",
        )


def test_DB_TKT_001_runtime_rejects_history_update_delete_and_truncate() -> None:
    with patch.dict(os.environ, {"DATABASE_NAME": connection.settings_dict["NAME"]}):
        grant()
    checks = []
    # Test settings deliberately use a synthetic fallback; use the local runtime credential.
    local = dotenv_values(Path(__file__).resolve().parents[1] / ".env")
    with psycopg.connect(
        dbname=connection.settings_dict["NAME"],
        user=os.environ["DATABASE_USER"],
        password=local["DATABASE_PASSWORD"],
        host=os.environ["DATABASE_HOST"],
        port=os.environ["DATABASE_PORT"],
        autocommit=True,
    ) as runtime:
        assert runtime.execute(
            "SELECT current_user <> session_user OR current_user = %s",
            [os.environ["DATABASE_USER"]],
        ).fetchone()[0]
        for table in [
            "tickets_ticketentry",
            "tickets_tickettransition",
            "tickets_ticketrelation",
            "tickets_ticketnotification",
            "audit_auditevent",
        ]:
            for operation in ["UPDATE", "DELETE", "TRUNCATE"]:
                assert not runtime.execute(
                    "SELECT has_table_privilege(current_user,%s,%s)", [table, operation]
                ).fetchone()[0]
                with pytest.raises(psycopg.errors.InsufficientPrivilege):
                    statement = {
                        "UPDATE": "UPDATE {} SET id=id WHERE false",
                        "DELETE": "DELETE FROM {} WHERE false",
                        "TRUNCATE": "TRUNCATE {}",
                    }[operation]
                    runtime.execute(
                        psycopg.sql.SQL(statement).format(psycopg.sql.Identifier(table))
                    )
                checks.append({"table": table, "operation": operation, "status": "PASS"})
        for table in ["tickets_serviceticket", "tickets_ticketcycle", "tickets_ticketattachment"]:
            assert not runtime.execute(
                "SELECT has_table_privilege(current_user,%s,'DELETE,TRUNCATE')", [table]
            ).fetchone()[0]
        assert not runtime.execute(
            "SELECT rolbypassrls OR rolsuper FROM pg_roles WHERE rolname=current_user"
        ).fetchone()[0]
    evidence_path("runtime-ticket-privileges.json").write_text(
        json.dumps({"status": "PASS", "checks": checks, "superuser": False}), encoding="utf-8"
    )
