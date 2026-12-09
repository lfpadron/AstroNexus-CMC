"""New destinations only: prepare, back up and restore a synthetic Preview instance."""

import hashlib
import json
import shutil
import sys
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import psycopg
from psycopg import sql

from scripts import preview_runtime as runtime
from scripts.preview_state import (
    PRIVATE,
    ROOT,
    PreviewError,
    activate,
    identifier,
    inventory,
    now,
    private_directory,
    resources,
    validate_reference,
    write_json,
)


def connection(database: str) -> psycopg.Connection[Any]:
    env = runtime.environment()
    return psycopg.connect(
        dbname=database,
        user=env["DATABASE_MIGRATION_USER"],
        password=env["DATABASE_MIGRATION_PASSWORD"],
        host=env["DATABASE_HOST"],
        port=env["DATABASE_PORT"],
        connect_timeout=5,
        autocommit=True,
    )


def quiescent(database: str) -> None:
    with connection("postgres") as conn:
        row = conn.execute(
            "SELECT count(*) FROM pg_stat_activity WHERE datname=%s", [database]
        ).fetchone()
        if row and row[0]:
            raise PreviewError(
                "La instancia tiene conexiones activas. Deténgala antes de copiar o respaldar."
            )


def prepare(*, port: int = 8080, select: bool = True) -> dict[str, Any]:
    if not 1024 <= port <= 65535:
        raise PreviewError("El puerto debe estar entre 1024 y 65535.")
    resources()
    runtime.ensure_database()
    source = json.loads((ROOT / ".cache/f3-active-demo.json").read_text(encoding="utf-8"))
    origin = Path(source["directory"]).resolve()
    if (
        not source["database"].startswith("f3_demo_")
        or origin != (ROOT / ".cache/document-demo" / source["database"]).resolve()
    ):
        raise PreviewError("El origen debe ser una demostración F3 conservada y compatible.")
    quiescent(source["database"])
    from scripts.backup_restore import schema_snapshot, snapshot

    before = snapshot("podman", source["database"])
    source_files = {part: inventory(origin / part) for part in ("private", "key")}
    instance = uuid4()
    database = "f3_demo_preview_" + instance.hex
    directory = PRIVATE / "instances" / str(instance)
    private_directory(directory)
    with connection("postgres") as conn:
        env = runtime.environment()
        conn.execute(
            sql.SQL("CREATE DATABASE {} TEMPLATE {} OWNER {}").format(
                sql.Identifier(database),
                sql.Identifier(source["database"]),
                sql.Identifier(env["DATABASE_MIGRATION_USER"]),
            )
        )
    for part in ("private", "key"):
        shutil.copytree(origin / part, directory / part)
    shutil.copy2(
        origin / "browser-document-fixture.json", directory / "browser-document-fixture.json"
    )
    if snapshot("podman", database) != before or snapshot("podman", source["database"]) != before:
        raise PreviewError(
            "La copia inicial no coincide; se conservan ambos destinos para revisión."
        )
    if any(
        inventory(directory / part) != source_files[part]
        or inventory(origin / part) != source_files[part]
        for part in source_files
    ):
        raise PreviewError("La copia de archivos privados no coincide; no se cambió la referencia.")
    fixture = json.loads((directory / "browser-document-fixture.json").read_text(encoding="utf-8"))
    value = {
        "schema_version": 1,
        "instance_id": str(instance),
        "database": database,
        "directory": str(directory),
        "key_file": str(directory / "key/primary.key"),
        "key_sha256": hashlib.sha256((directory / "key/primary.key").read_bytes()).hexdigest(),
        "origin": f"http://127.0.0.1:{port}",
        "mode": "loopback",
        "state": "PREPARING",
        "created_at_utc": now(),
        "preparation_commit": runtime.run(["git", "rev-parse", "HEAD"]).decode().strip(),
        "institution_id": fixture["institution_id"],
        "source_database": source["database"],
        "synthetic_files": {
            "documents": fixture["documents"]["synthetic_hashes"],
            "tickets": fixture["tickets"]["synthetic_hashes"],
        },
        "schema_hashes": schema_snapshot("podman", database),
    }
    write_json(directory / "reference.json", value)
    env = runtime.environment()
    env.update(
        DATABASE_NAME=database,
        IDENTITY_PRIVATE_ROOT=str(directory / "private"),
        IDENTITY_KEY_FILE=str(directory / "key/primary.key"),
        PORTAL_ORIGIN=value["origin"],
        DJANGO_SETTINGS_MODULE="config.settings.preview",
    )
    # Preparation only; start never invokes this script or reloads fixtures.
    runtime.run(
        [sys.executable, "tests/prepare_preview_scenarios.py", str(directory / "reference.json")],
        environment=env,
        timeout=120,
    )
    value["state"] = "PREPARED"
    write_json(directory / "reference.json", value, replace=True)
    validate_reference(value)
    if select:
        activate(value)
    return value


def backup(value: dict[str, Any]) -> Path:
    validate_reference(value)
    resources()
    runtime.ensure_database()
    quiescent(value["database"])
    from scripts.preview_storage import snapshot as storage_snapshot

    storage_snapshot(value)
    from scripts.backup_restore import execute, schema_snapshot, snapshot

    target = PRIVATE / "backups" / identifier()
    private_directory(target)
    directory = Path(value["directory"])
    before = snapshot("podman", value["database"])
    files = inventory(directory / "private")
    dump = execute("podman", ["pg_dump", "-U", "postgres", "-Fc", "--dbname", value["database"]])
    with (target / "database.dump").open("xb") as stream:
        stream.write(dump)
    shutil.copytree(directory / "private", target / "private")
    # Keep the key out of the bundle; a separate retained local custody directory is referenced.
    custody = PRIVATE / "key-custody" / target.name
    private_directory(custody)
    shutil.copy2(value["key_file"], custody / "primary.key")
    metadata = target / "metadata"
    private_directory(metadata)
    names = ["browser-document-fixture.json", "scenario-manifest.json"]
    names.extend(path.name for path in directory.glob("journey-*.json"))
    for name in names:
        if (directory / name).is_file():
            shutil.copy2(directory / name, metadata / name)
    if (
        files != inventory(target / "private")
        or files != inventory(directory / "private")
        or before != snapshot("podman", value["database"])
    ):
        raise PreviewError("El respaldo no coincide con el origen; se conserva para revisión.")
    manifest = {
        "created_at_utc": now(),
        "reference": value,
        "tables": before,
        "schema": schema_snapshot("podman", value["database"]),
        "files": files,
        "metadata": inventory(metadata),
        "dump_sha256": hashlib.sha256(dump).hexdigest(),
        "key_file": str(custody / "primary.key"),
        "key_sha256": value["key_sha256"],
        "restore_status": "NOT RUN",
        "independent_custody": "NOT RUN",
    }
    write_json(target / "manifest.json", manifest)
    return target


def restore(bundle_id: str) -> dict[str, Any]:
    if Path(bundle_id).name != bundle_id or not bundle_id or bundle_id in (".", ".."):
        raise PreviewError("Identificador de respaldo inválido.")
    bundle = (PRIVATE / "backups" / bundle_id).resolve()
    if not bundle.is_relative_to((PRIVATE / "backups").resolve()):
        raise PreviewError("El respaldo está fuera del directorio privado.")
    manifest = json.loads((bundle / "manifest.json").read_text(encoding="utf-8"))
    # Recovery must not depend on the original directory still being available.
    original = validate_reference(manifest["reference"], check_files=False)
    key = (PRIVATE / "key-custody" / bundle_id / "primary.key").resolve()
    if not key.is_relative_to((PRIVATE / "key-custody").resolve()):
        raise PreviewError("La custodia de clave está fuera del directorio privado.")
    dump = (bundle / "database.dump").read_bytes()
    if (
        hashlib.sha256(dump).hexdigest() != manifest["dump_sha256"]
        or hashlib.sha256(key.read_bytes()).hexdigest() != manifest["key_sha256"]
        or inventory(bundle / "private") != manifest["files"]
        or inventory(bundle / "metadata") != manifest["metadata"]
    ):
        raise PreviewError("La integridad del respaldo o su clave no coincide.")
    resources()
    runtime.ensure_database()
    from scripts.backup_restore import execute, schema_snapshot, snapshot

    instance = uuid4()
    database = "f3_demo_preview_" + instance.hex
    directory = PRIVATE / "instances" / str(instance)
    private_directory(directory)
    env = runtime.environment()
    execute(
        "podman",
        [
            "createdb",
            "-U",
            "postgres",
            "--template=template0",
            "--owner=" + env["DATABASE_MIGRATION_USER"],
            database,
        ],
    )
    execute(
        "podman",
        [
            "pg_restore",
            "-U",
            "postgres",
            "--exit-on-error",
            "--no-owner",
            "--role=" + env["DATABASE_MIGRATION_USER"],
            "--dbname",
            database,
        ],
        dump,
    )
    shutil.copytree(bundle / "private", directory / "private")
    private_directory(directory / "key")
    shutil.copy2(key, directory / "key/primary.key")
    for name in manifest["metadata"]:
        if Path(name).name != name:
            raise PreviewError("Ruta de metadatos inválida en el respaldo.")
        shutil.copy2(bundle / "metadata" / name, directory / name)
    if (
        snapshot("podman", database) != manifest["tables"]
        or schema_snapshot("podman", database) != manifest["schema"]
        or inventory(directory / "private") != manifest["files"]
    ):
        raise PreviewError(
            "La restauración no coincide; destino conservado, referencia activa intacta."
        )
    value = {
        **original,
        "instance_id": str(instance),
        "database": database,
        "directory": str(directory),
        "key_file": str(directory / "key/primary.key"),
        "created_at_utc": now(),
        "restored_from": bundle_id,
    }
    write_json(directory / "reference.json", value)
    validate_reference(value)
    write_json(
        bundle / ("restore-" + identifier() + ".json"),
        {
            "status": "PASS",
            "instance_id": str(instance),
            "database": database,
            "active_reference_unchanged": True,
            "scope": "Data, schema, files and key hashes; authentication checked separately.",
        },
    )
    return value


def select_instance(instance: str) -> dict[str, Any]:
    key = str(UUID(instance))
    from scripts.preview_state import reference

    value = reference(PRIVATE / "instances" / key / "reference.json")
    activate(value)
    return value
