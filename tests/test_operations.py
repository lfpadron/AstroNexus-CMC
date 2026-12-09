"""Exercise runtime permissions and a real isolated PostgreSQL restore."""

import subprocess
import uuid
from pathlib import Path
from typing import Any

import psycopg
import pytest
from dotenv import dotenv_values
from psycopg import sql

from scripts import backup_restore, compose
from scripts.grant_runtime import grant

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.integration
def test_SEC_008_runtime_privileges_and_BAK_001_004_restore(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Retain a new clone for this historical test; never insert audit into the original.
    values = dotenv_values(ROOT / ".env")
    original = str(values["DATABASE_NAME"])
    before = backup_restore.snapshot("podman", original)
    isolated = "test_f3_operations_" + uuid.uuid4().hex
    with psycopg.connect(
        dbname="postgres",
        user=values["DATABASE_MIGRATION_USER"],
        password=values["DATABASE_MIGRATION_PASSWORD"],
        host=values["DATABASE_HOST"],
        port=values["DATABASE_PORT"],
        autocommit=True,
    ) as setup:
        setup.execute(
            sql.SQL("CREATE DATABASE {} TEMPLATE {} OWNER {}").format(
                sql.Identifier(isolated),
                sql.Identifier(original),
                sql.Identifier(str(values["DATABASE_MIGRATION_USER"])),
            )
        )
    values["DATABASE_NAME"] = isolated
    monkeypatch.setenv("DATABASE_NAME", isolated)
    grant()
    with psycopg.connect(
        dbname=values["DATABASE_NAME"],
        user=values["DATABASE_USER"],
        password=values["DATABASE_PASSWORD"],
        host=values["DATABASE_HOST"],
        port=values["DATABASE_PORT"],
    ) as connection:
        row = connection.execute(
            "SELECT rolsuper, rolcreatedb, rolcreaterole FROM pg_roles WHERE rolname=current_user"
        ).fetchone()
        assert row == (False, False, False)
        permissions = connection.execute(
            "SELECT has_table_privilege(current_user, 'audit_auditevent', 'INSERT'), "
            "has_table_privilege(current_user, 'audit_auditevent', 'UPDATE'), "
            "has_table_privilege(current_user, 'audit_auditevent', 'DELETE')"
        ).fetchone()
        assert permissions == (True, False, False)
        connection.execute(
            "INSERT INTO audit_auditevent "
            "(id,timestamp,event_type,entity_type,correlation_id,channel,metadata) "
            "VALUES (%s, now(), 'foundation.checked','system',%s,'system',%s)",
            (uuid.uuid4(), uuid.uuid4(), '{"outcome":"success","reason_code":"baseline"}'),
        )
    result = backup_restore.verify_backup(
        "podman", ROOT / ".cache/preview/operation-backups" / isolated
    )
    assert result["status"] == "PASS"
    assert result["source_unchanged"] and result["restored_matches"]
    assert result["isolated_target"] != result["source"]
    assert backup_restore.snapshot("podman", original) == before


def test_BAK_failed_command_does_not_leak_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    def failed(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess([], 1, b"", b"password=secret")

    monkeypatch.setattr(subprocess, "run", failed)
    with pytest.raises(RuntimeError, match="Database operation failed") as error:
        backup_restore.execute("docker", ["pg_dump"])
    assert "secret" not in str(error.value)


def test_CTR_compose_redacts_output(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def output(*args: Any, **kwargs: Any) -> subprocess.CompletedProcess[str]:
        assert "PODMAN_COMPOSE_PROVIDER" in kwargs["env"]
        return subprocess.CompletedProcess([], 0, "password=synthetic-secret", "")

    monkeypatch.setattr(subprocess, "run", output)
    monkeypatch.setattr(
        compose, "dotenv_values", lambda _: {"DATABASE_PASSWORD": "synthetic-secret"}
    )
    assert compose.run(["ps"]) == 0
    assert "synthetic-secret" not in capsys.readouterr().out


def test_CTR_failed_build_stops_launch(monkeypatch: pytest.MonkeyPatch) -> None:
    commands: list[list[str]] = []

    def failure(command: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        commands.append(command)
        return subprocess.CompletedProcess(command, 125, "", "")

    monkeypatch.setattr(subprocess, "run", failure)
    assert compose.run(["up", "-d", "--build"]) == 125
    assert len(commands) == 1
    assert commands[0][1] == "build"
