"""Read-only hashes of historical evidence, private custody and PostgreSQL origins."""

import hashlib
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import preview_runtime as runtime
from scripts.backup_restore import query, schema_snapshot, snapshot
from scripts.evidence import evidence_path
from scripts.preview_state import ROOT, reference, resources, write_json


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    base = ROOT / "reports/F3.1"
    start = read(base / "initial-inspection.json")
    private = read(base / "historical-private-inventory.json")
    database = read(base / "database-initial-inspection.json")
    private_entries = list(
        {row["path"]: row for row in start["private_files"] + private["entries"]}.values()
    )
    mismatches = []
    for row in start["protected_files"] + private_entries:
        path = ROOT / row["path"]
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]:
            mismatches.append(row["path"])
    sources = {}
    for name, before in database["sources"].items():
        tables = snapshot("podman", before["database"])
        schema = schema_snapshot("podman", before["database"])
        sources[name] = {
            "database": before["database"],
            "tables": tables,
            "schema": schema,
            "status": "PASS"
            if tables == before["tables"] and schema == before["schema"]
            else "FAIL",
        }
    databases = query(
        "podman",
        "postgres",
        "SELECT datname FROM pg_database WHERE NOT datistemplate ORDER BY datname",
    ).splitlines()
    missing_databases = sorted({item["name"] for item in database["databases"]} - set(databases))
    needles = set()
    from dotenv import dotenv_values

    for name, value in dotenv_values(ROOT / ".env").items():
        if (
            value
            and len(value) >= 12
            and any(word in name for word in ("PASSWORD", "SECRET", "TOKEN", "KEY"))
        ):
            needles.add(value.encode())
    for entry in private["entries"]:
        if entry.get("kind") == "keys":
            needles.add((ROOT / entry["path"]).read_bytes().strip())
    for path in (ROOT / ".cache/preview/instances").glob("*/*.json"):
        value = read(path)
        for account in value.get("users", {}).values():
            for field in ("password", "secret"):
                if account.get(field):
                    needles.add(account[field].encode())
        if value.get("password"):
            needles.add(value["password"].encode())
    files = (
        subprocess.run(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
            cwd=ROOT,
            check=True,
            capture_output=True,
        )
        .stdout.decode()
        .split("\0")
    )
    secret_hits = []
    for name in files:
        if name and (ROOT / name).is_file():
            content = (ROOT / name).read_bytes()
            if any(needle and needle in content for needle in needles):
                secret_hits.append(name)
    tags = (
        runtime.run(
            [
                "git",
                "for-each-ref",
                "--format=%(refname:short) %(objecttype) %(objectname) %(*objectname)",
                "refs/tags",
            ]
        )
        .decode()
        .splitlines()
    )
    changed_tags = sorted(set(start["historical_tags"]) - set(tags))
    result = {
        "status": "PASS"
        if not mismatches
        and not missing_databases
        and not secret_hits
        and not changed_tags
        and all(v["status"] == "PASS" for v in sources.values())
        else "FAIL",
        "recorded_at_utc": datetime.now(UTC).isoformat(),
        "command": "uv run python tests/validate_preview_preservation.py",
        "protected_files_checked": len(start["protected_files"]),
        "private_files_checked": len(private_entries),
        "file_mismatches": mismatches,
        "missing_databases": missing_databases,
        "sources": sources,
        "known_secret_scan": {
            "status": "PASS" if not secret_hits else "FAIL",
            "files_checked": len(files) - 1,
            "paths": secret_hits,
            "secrets_printed": False,
        },
        "tags": tags,
        "historical_tags_missing_or_changed": changed_tags,
        "migrations_changed": any("/migrations/" in path for path in mismatches),
    }
    target = evidence_path("integrity-check.json")
    write_json(target, result)
    (base / "integrity-check.json").write_text(
        json.dumps(
            {"evidence": str(target.relative_to(ROOT)), **result}, ensure_ascii=False, indent=2
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    retained = []
    for path in (ROOT / ".cache/preview").rglob("*"):
        if path.is_file() and not path.is_symlink():
            retained.append(
                {
                    "path": str(path.relative_to(ROOT)),
                    "bytes": path.stat().st_size,
                    "modified_at_utc": datetime.fromtimestamp(
                        path.stat().st_mtime, UTC
                    ).isoformat(),
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                }
            )
    inventory = {
        "recorded_at_utc": datetime.now(UTC).isoformat(),
        "active_instance": reference()["instance_id"],
        "historical_private_inventory": "reports/F3.1/historical-private-inventory.json",
        "initial_inventory": "reports/F3.1/initial-inspection.json",
        "databases": databases,
        "database_sizes": json.loads(
            query(
                "podman",
                "postgres",
                "SELECT json_agg(t ORDER BY name)::text FROM "
                "(SELECT datname AS name, pg_database_size(datname) AS bytes "
                "FROM pg_database WHERE NOT datistemplate) t",
            )
        ),
        "preview_files": retained,
        "preview_bytes": sum(r["bytes"] for r in retained),
        "resources": resources(enforce=False),
        "deletion_authorized": False,
        "volumes": runtime.run(
            ["podman", "volume", "ls", "--filter", "name=astronexus", "--format", "{{.Name}}"]
        )
        .decode()
        .splitlines(),
    }
    related = []
    folders = {
        "/".join(Path(item["path"]).parts[:2])
        for item in private["entries"]
        if item["path"].startswith(".cache/")
    } - {".cache/repro-venv"}
    folders.update({"backups", ".cache/demo-credentials"})
    for folder in sorted(folders):
        for path in (ROOT / folder).rglob("*"):
            if path.is_file() and not path.is_symlink():
                related.append(
                    {
                        "path": str(path.relative_to(ROOT)),
                        "bytes": path.stat().st_size,
                        "modified_at_utc": datetime.fromtimestamp(
                            path.stat().st_mtime, UTC
                        ).isoformat(),
                        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                    }
                )
    inventory["related_private_files"] = related
    inventory["related_private_bytes"] = sum(row["bytes"] for row in related)
    inventory["dependency_cache_scope"] = (
        "Installed dependencies are not source analysis targets. Previously inventoried "
        "repro-venv files remain checked by exact hash, without rescanning installed code."
    )
    (base / "retention-inventory.json").write_text(
        json.dumps(inventory, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(
        json.dumps(
            {
                "status": result["status"],
                "files": len(start["protected_files"]) + len(private_entries),
                "mismatches": len(mismatches),
                "secret_hit_paths": secret_hits,
                "databases": len(databases),
            }
        )
    )


if __name__ == "__main__":
    main()
