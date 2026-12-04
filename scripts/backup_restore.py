"""Backup and restore to a NEW isolated database; never overwrite or drop a database."""

import argparse
import hashlib
import json
import os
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
    result = {}
    for table in tables:
        identifier = '"' + table.replace('"', '""') + '"'
        rows = query(
            engine,
            database,
            f"SELECT row_to_json(t)::text FROM {identifier} t ORDER BY row_to_json(t)::text",
        )
        count = int(query(engine, database, f"SELECT count(*) FROM {identifier}"))
        result[table] = {"count": count, "sha256": hashlib.sha256(rows.encode()).hexdigest()}
    return result


def verify_backup(engine: str, output: Path) -> dict[str, Any]:
    load_dotenv(ROOT / ".env")
    source = os.environ["DATABASE_NAME"]
    target = "restore_check_" + uuid.uuid4().hex
    output.mkdir(parents=True, exist_ok=True)
    before = snapshot(engine, source)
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
            "--no-privileges",
            "--dbname",
            target,
        ],
        dump,
    )
    restored = snapshot(engine, target)
    after = snapshot(engine, source)
    passed = before == restored == after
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
        "retained": True,
    }
    # F0.1 evidence is protected; only the report destination changes in F0.2.
    report_directory = ROOT / "reports" / "F0.2" / "regression"
    report_directory.mkdir(parents=True, exist_ok=True)
    (report_directory / "backup.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    if not passed:
        raise RuntimeError("Restoration integrity comparison failed")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=["podman", "docker"], default="podman")
    arguments = parser.parse_args()
    report = verify_backup(arguments.engine, ROOT / "backups")
    print(json.dumps({"status": report["status"], "isolated_target": report["isolated_target"]}))
