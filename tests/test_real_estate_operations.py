import json
from pathlib import Path

import psycopg
import pytest
from dotenv import dotenv_values

from scripts.evidence import evidence_path

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.integration
def test_OP_RE_010_runtime_catalog_privileges() -> None:
    values = dotenv_values(ROOT / ".env")
    result: dict[str, object] = {}
    with psycopg.connect(
        dbname=values["DATABASE_NAME"],
        user=values["DATABASE_USER"],
        password=values["DATABASE_PASSWORD"],
        host=values["DATABASE_HOST"],
        port=values["DATABASE_PORT"],
    ) as database:
        for kind in ["institution", "campus", "building", "floor", "office"]:
            table = f"real_estate_{kind}"
            privileges = database.execute(
                "SELECT has_table_privilege(current_user, %s, 'SELECT'), "
                "has_table_privilege(current_user, %s, 'INSERT'), "
                "has_table_privilege(current_user, %s, 'UPDATE'), "
                "has_table_privilege(current_user, %s, 'DELETE'), "
                "has_table_privilege(current_user, %s, 'TRUNCATE')",
                [table] * 5,
            ).fetchone()
            assert privileges == (True, True, True, False, False)
            result[table] = privileges
            for statement in [
                f"DELETE FROM {table} WHERE false",
                f"TRUNCATE {table}",
                f"ALTER TABLE {table} ADD COLUMN unauthorized text",
            ]:
                with pytest.raises(psycopg.Error), database.transaction():
                    database.execute(statement)
        with pytest.raises(psycopg.Error), database.transaction():
            database.execute("CREATE TABLE unauthorized_catalog_test (id integer)")
        assert database.execute(
            "SELECT has_schema_privilege(current_user, 'public', 'CREATE')"
        ).fetchone() == (False,)
    evidence_path("regression/runtime-privileges.json").write_text(
        json.dumps(
            {
                "status": "PASS",
                "role": "runtime",
                "order": ["select", "insert", "update", "delete", "truncate"],
                "tables": result,
                "ddl_rejected": True,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
