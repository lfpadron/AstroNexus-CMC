"""Actual operation-role SQL permissions, separate from owner-trigger tests."""

import json
import os
from pathlib import Path
from unittest.mock import patch

import psycopg
import pytest
from django.db import connection
from dotenv import dotenv_values

from scripts.evidence import evidence_path
from scripts.grant_runtime import grant

pytestmark = pytest.mark.django_db


def test_F3_DB_RUNTIME_001_documentary_facts_are_append_only():
    with patch.dict(os.environ, {"DATABASE_NAME": connection.settings_dict["NAME"]}):
        grant()
    local = dotenv_values(Path(__file__).resolve().parents[1] / ".env")
    checks = []
    with psycopg.connect(
        dbname=connection.settings_dict["NAME"],
        user=os.environ["DATABASE_USER"],
        password=local["DATABASE_PASSWORD"],
        host=os.environ["DATABASE_HOST"],
        port=os.environ["DATABASE_PORT"],
        autocommit=True,
    ) as runtime:
        assert not runtime.execute(
            "SELECT rolsuper OR rolbypassrls FROM pg_roles WHERE rolname=current_user"
        ).fetchone()[0]
        tables = runtime.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname='public' AND "
            "(tablename LIKE 'documents_%' OR tablename LIKE 'file_security_%') ORDER BY tablename"
        ).fetchall()
        assert len(tables) >= 19
        mutable = {
            "documents_documentcategory",
            "documents_documentdraft",
            "documents_documentfile",
            "documents_documentsearchprojection",
        }
        for (table,) in tables:
            for operation in (
                ("DELETE", "TRUNCATE") if table in mutable else ("UPDATE", "DELETE", "TRUNCATE")
            ):
                assert not runtime.execute(
                    "SELECT has_table_privilege(current_user,%s,%s)", [table, operation]
                ).fetchone()[0]
                template = {
                    "UPDATE": "UPDATE {} SET id=id WHERE false",
                    "DELETE": "DELETE FROM {} WHERE false",
                    "TRUNCATE": "TRUNCATE {}",
                }[operation]
                with pytest.raises(psycopg.errors.InsufficientPrivilege):
                    runtime.execute(psycopg.sql.SQL(template).format(psycopg.sql.Identifier(table)))
                checks.append({"table": table, "operation": operation, "status": "PASS"})
    evidence_path("document-runtime-privileges.json").write_text(
        json.dumps({"status": "PASS", "superuser": False, "checks": checks}, indent=2),
        encoding="utf-8",
    )
