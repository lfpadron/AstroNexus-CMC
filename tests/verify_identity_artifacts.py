"""Read-only evidence, retention and known-secret inspection for the local F1.2 delivery."""


def main() -> None:
    import hashlib
    import json
    import os
    import shutil
    import subprocess
    import sys
    from datetime import UTC, datetime
    from pathlib import Path

    import psycopg
    from dotenv import dotenv_values, load_dotenv

    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    load_dotenv(root / ".env")
    from scripts.backup_restore import snapshot
    from scripts.evidence import evidence_path

    initial = json.loads(
        (root / "reports/F1.2/initial-inspection.json").read_text(encoding="utf-8")
    )
    before_db = json.loads(
        (root / "reports/F1.2/database-initial-inspection.json").read_text(encoding="utf-8")
    )
    failures = []
    for entry in initial["protected_files"] + initial["historical_migrations"]:
        path = root / entry["path"]
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
            failures.append(entry["path"])
    for entry in before_db["dump_inventory"]:
        path = root / entry["file"]
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
            failures.append(entry["file"])
    current = snapshot("podman", before_db["database"])
    catalog_unchanged = all(
        current[name] == value
        for name, value in before_db["tables"].items()
        if name.startswith("real_estate_")
    )
    with psycopg.connect(
        dbname=os.environ["DATABASE_NAME"],
        user=os.environ["DATABASE_MIGRATION_USER"],
        password=os.environ["DATABASE_MIGRATION_PASSWORD"],
        host=os.environ["DATABASE_HOST"],
        port=os.environ["DATABASE_PORT"],
    ) as connection:
        databases = connection.execute(
            "SELECT datname, pg_database_size(oid) FROM pg_database "
            "WHERE datname=%s OR datname LIKE 'restore_check_%%' "
            "OR datname LIKE 'f11_synthetic_%%' OR datname LIKE 'f12_demo_%%' ORDER BY datname",
            [before_db["database"]],
        ).fetchall()
    retained = set(before_db["initial_databases"]) <= {row[0] for row in databases}
    integrity = {
        "status": "PASS" if not failures and catalog_unchanged and retained else "FAIL",
        "timestamp": datetime.now(UTC).isoformat(),
        "protected_files": len(initial["protected_files"]),
        "historical_migrations": len(initial["historical_migrations"]),
        "mismatches": failures,
        "initial_dumps_verified": len(before_db["dump_inventory"]),
        "initial_databases_retained": retained,
        "source_catalog_unchanged": catalog_unchanged,
        "source_users": current["core_user"]["count"],
        "source_offices": current["real_estate_office"]["count"],
    }
    dumps = []
    originals = {Path(row["file"]).name for row in before_db["dump_inventory"]}
    for path in sorted((root / "backups").glob("*.dump")):
        dumps.append(
            {
                "path": str(path.relative_to(root)),
                "bytes": path.stat().st_size,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "classification": "historical_protected"
                if path.name in originals
                else "retained_validation_or_pre_migration",
                "proposed_action": "CONSERVAR; cualquier retiro requiere autorización",
            }
        )
    inventory = {
        "status": "PASS" if retained else "FAIL",
        "timestamp": datetime.now(UTC).isoformat(),
        "dumps": dumps,
        "databases": [
            {
                "name": name,
                "bytes": size,
                "classification": "operational_source"
                if name == before_db["database"]
                else "validation_restore"
                if name.startswith("restore_check_")
                else "synthetic_source",
                "proposed_action": "CONSERVAR hasta aceptación y autorización de retención",
            }
            for name, size in databases
        ],
        "cleanup_executed": False,
        "policy_approved": False,
        "dependencies": [
            "Cada restauración depende de su dump y esquema/ACL.",
            "Los secretos MFA requieren una clave separada; "
            "no retirar claves mientras existan datos dependientes.",
        ],
        "policy": "docs/38-retention-and-independent-custody.md",
    }
    files = (
        subprocess.run(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
            cwd=root,
            capture_output=True,
            check=True,
        )
        .stdout.decode()
        .split("\0")
    )
    needles = []
    for key, value in dotenv_values(root / ".env").items():
        if value and ("PASSWORD" in key or "SECRET" in key):
            needles.append(value.encode())
    for path in (root / ".cache/identity-keys").glob("*.key"):
        needles.append(path.read_bytes().strip())
    for path in (root / ".cache/identity-demo").glob("*/key/*.key"):
        needles.append(path.read_bytes().strip())
    for path in (root / ".cache/identity-demo").glob("*/browser-fixture.json"):
        for account in json.loads(path.read_text()).get("users", {}).values():
            for key in ["password", "secret", "token"]:
                if account.get(key):
                    needles.append(account[key].encode())
    leaks = []
    forbidden = []
    for name in files:
        if not name:
            continue
        path = root / name
        if (
            any(
                part in {".cache", ".venv", "node_modules", "backups"}
                for part in path.relative_to(root).parts
            )
            or path.name == ".env"
        ):
            forbidden.append(name)
            continue
        if path.is_file() and any(needle and needle in path.read_bytes() for needle in needles):
            leaks.append(name)
    secrets = {
        "status": "PASS" if not leaks and not forbidden else "FAIL",
        "matched_files": leaks,
        "forbidden_distribution_paths": forbidden,
        "files_checked": len([name for name in files if name]),
        "scope": (
            "Valores locales conocidos de entorno, claves y fixtures; "
            "no certifica ausencia universal de secretos."
        ),
    }
    scanners = {name: bool(shutil.which(name)) for name in ["trivy", "grype"]}
    security = {
        "known_secrets": secrets,
        "oci_scanner": {
            "status": "BLOCKED" if not any(scanners.values()) else "NOT RUN",
            "available": scanners,
        },
        "effective_docker_ubuntu": "NOT RUN",
        "public_deployment": "NOT APPLICABLE",
        "independent_custody": "NOT RUN",
        "human_accessibility": "NOT RUN",
    }
    for filename, value in [
        ("integrity-check.json", integrity),
        ("retention-inventory.json", inventory),
        ("security-inventory.json", security),
    ]:
        destination = evidence_path(filename)
        destination.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "integrity": integrity["status"],
                "known_secrets": secrets["status"],
                "dumps": len(dumps),
                "databases": len(databases),
                "report_directory": str(
                    evidence_path("integrity-check.json").parent.relative_to(root)
                ),
            }
        )
    )
    if integrity["status"] != "PASS" or secrets["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
