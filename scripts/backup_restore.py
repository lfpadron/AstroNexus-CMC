"""Backup and restore to a NEW isolated database; never overwrite or drop a database."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]


def execute(engine: str, args: list[str], data: bytes | None = None) -> bytes:
    environment = os.environ.copy()
    if engine == "podman":
        executable = "Scripts/podman-compose.exe" if os.name == "nt" else "bin/podman-compose"
        environment["PODMAN_COMPOSE_PROVIDER"] = str(ROOT / ".venv" / executable)
    result = subprocess.run(
        [engine, "compose", "exec", "-T", "db", *args],
        cwd=ROOT,
        input=data if data is not None else b"",
        env=environment,
        capture_output=True,
        timeout=90,
        check=False,
    )
    if result.returncode:
        # Do not propagate connection strings, SQL values, or subprocess environment.
        raise RuntimeError(f"Database operation failed: {args[0]} (exit {result.returncode})")
    return result.stdout


def query(engine: str, database: str, statement: str) -> str:
    return (
        execute(
            engine,
            [
                "psql",
                "-X",
                "-A",
                "-t",
                "-v",
                "ON_ERROR_STOP=1",
                "-U",
                "postgres",
                "-d",
                database,
                "-c",
                statement,
            ],
        )
        .decode()
        .strip()
    )


def snapshot(engine: str, database: str) -> dict[str, dict[str, Any]]:
    tables = query(
        engine,
        database,
        "SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename",
    ).splitlines()
    statements = []
    for table in tables:
        identifier = '"' + table.replace('"', '""') + '"'
        literal = "'" + table.replace("'", "''") + "'"
        statements.append(
            "SELECT json_build_object('table', " + literal + ", 'rows', "
            "coalesce(json_agg(rowdata ORDER BY rowdata), '[]'::json))::text "
            f"FROM (SELECT row_to_json(t)::text AS rowdata FROM {identifier} t) rows"
        )
    if not statements:
        return {}
    result = {}
    for line in query(engine, database, " UNION ALL ".join(statements)).splitlines():
        value = json.loads(line)
        rows = "\n".join(value["rows"])
        result[value["table"]] = {
            "count": len(value["rows"]),
            "sha256": hashlib.sha256(rows.encode()).hexdigest(),
        }
    return result


def schema_snapshot(engine: str, database: str) -> dict[str, str]:
    statements = {
        "constraints": (
            "SELECT conrelid::regclass::text || ':' || conname || ':' || "
            "pg_get_constraintdef(oid) FROM pg_constraint "
            "WHERE connamespace='public'::regnamespace ORDER BY 1"
        ),
        "triggers": (
            "SELECT pg_get_triggerdef(oid) FROM pg_trigger WHERE NOT tgisinternal ORDER BY 1"
        ),
        "functions": (
            "SELECT pg_get_functiondef(p.oid) FROM pg_proc p JOIN pg_namespace n "
            "ON p.pronamespace=n.oid WHERE n.nspname='public' ORDER BY p.proname"
        ),
        "runtime_grants": (
            "SELECT tablename || ':' || "
            "has_table_privilege('astronexus_app', quote_ident(tablename), 'SELECT') || ':' || "
            "has_table_privilege('astronexus_app', quote_ident(tablename), 'INSERT') || ':' || "
            "has_table_privilege('astronexus_app', quote_ident(tablename), 'UPDATE') || ':' || "
            "has_table_privilege('astronexus_app', quote_ident(tablename), 'DELETE') || ':' || "
            "has_table_privilege('astronexus_app', quote_ident(tablename), 'TRUNCATE') "
            "FROM pg_tables WHERE schemaname='public' ORDER BY tablename"
        ),
    }
    result = {}
    for name, sql in statements.items():
        definition = query(engine, database, sql)
        if name == "constraints":
            # pg_dump/pg_restore redistributes varchar->text array casts. Normalize
            # only these redundant text casts and literal/ARRAY parentheses, never
            # boolean grouping, operators, constraint names or reference columns.
            definition = re.sub(r"::(?:character varying|text)(?:\[\])?", "", definition)
            definition = re.sub(r"\('((?:[^']|'')*)'\)", r"'\1'", definition)
            previous = ""
            while previous != definition:
                previous = definition
                definition = re.sub(r"\(ARRAY(\[[^\]]*\])\)", r"ARRAY\1", definition)
        result[name] = hashlib.sha256(definition.encode()).hexdigest()
    return result


def verify_backup(engine: str, output: Path, *, report_name: str = "backup.json") -> dict[str, Any]:
    load_dotenv(ROOT / ".env")
    source = os.environ["DATABASE_NAME"]
    target = "restore_check_" + uuid.uuid4().hex
    output.mkdir(parents=True, exist_ok=True)
    before = snapshot(engine, source)
    schema_before = schema_snapshot(engine, source)
    if not before or before.get("audit_auditevent", {}).get("count", 0) < 1:
        raise RuntimeError("Seed a synthetic audit event before backup verification")
    dump = execute(engine, ["pg_dump", "-U", "postgres", "-Fc", "--dbname", source])
    backup = output / (target + ".dump")
    backup.write_bytes(dump)
    execute(engine, ["createdb", "-U", "postgres", "--template=template0", target])
    execute(
        engine,
        [
            "pg_restore",
            "-U",
            "postgres",
            "--exit-on-error",
            "--no-owner",
            "--dbname",
            target,
        ],
        dump,
    )
    restored = snapshot(engine, target)
    schema_restored = schema_snapshot(engine, target)
    after = snapshot(engine, source)
    passed = before == restored == after and schema_before == schema_restored
    result = {
        "status": "PASS" if passed else "FAIL",
        "timestamp": datetime.now(UTC).isoformat(),
        "source": source,
        "isolated_target": target,
        "backup": backup.name,
        "dump_sha256": hashlib.sha256(dump).hexdigest(),
        "tables": restored,
        "source_unchanged": before == after,
        "restored_matches": before == restored,
        "schema_matches": schema_before == schema_restored,
        "schema_sha256": schema_restored,
        "retained": True,
    }
    # Earlier phase evidence is protected; new runs belong to the current phase.
    run_id = "backup-" + datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
    phase = os.environ.get("ASTRONEXUS_EVIDENCE_PHASE", "F3.1")
    if phase not in {"F3", "F3.1"}:
        raise ValueError("Invalid evidence phase")
    destination = ROOT / "reports" / phase / "runs" / run_id / Path(report_name).name
    destination.parent.mkdir(parents=True, exist_ok=True)
    result["report"] = str(destination.relative_to(ROOT)).replace("\\", "/")
    with destination.open("x", encoding="utf-8") as report_file:
        report_file.write(json.dumps(result, indent=2))
    if not passed:
        raise RuntimeError("Restoration integrity comparison failed")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=["podman", "docker"], default="podman")
    arguments = parser.parse_args()
    report = verify_backup(arguments.engine, ROOT / "backups")
    print(json.dumps({"status": report["status"], "isolated_target": report["isolated_target"]}))
