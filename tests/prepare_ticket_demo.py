"""Clone the accepted synthetic registry into an independent F2 demonstration."""


def main() -> None:
    import json
    import os
    import shutil
    import sys
    from pathlib import Path
    from uuid import uuid4

    root = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(root), str(root / "backend")]
    from dotenv import load_dotenv

    load_dotenv(root / ".env")
    import psycopg
    from psycopg import sql

    source_path = root / os.environ.get(
        "ASTRONEXUS_REGISTRY_REFERENCE", ".cache/f13-active-demo.json"
    )
    source = json.loads(source_path.read_text(encoding="utf-8"))
    if not source["database"].startswith("f13_demo_"):
        raise ValueError("Only the isolated synthetic F1.3 fixture may be cloned")
    name = "f2_demo_" + uuid4().hex
    runtime_user, runtime_password = os.environ["DATABASE_USER"], os.environ["DATABASE_PASSWORD"]
    with psycopg.connect(
        dbname=os.environ["DATABASE_NAME"],
        user=os.environ["DATABASE_MIGRATION_USER"],
        password=os.environ["DATABASE_MIGRATION_PASSWORD"],
        host=os.environ["DATABASE_HOST"],
        port=os.environ["DATABASE_PORT"],
        autocommit=True,
    ) as conn:
        if conn.execute(
            "SELECT count(*) FROM pg_stat_activity WHERE datname=%s", [source["database"]]
        ).fetchone()[0]:
            raise RuntimeError(
                "Source demonstration has active connections; nothing was terminated"
            )
        conn.execute(
            sql.SQL("CREATE DATABASE {} TEMPLATE {} OWNER {}").format(
                sql.Identifier(name),
                sql.Identifier(source["database"]),
                sql.Identifier(os.environ["DATABASE_MIGRATION_USER"]),
            )
        )
    directory = root / ".cache/ticket-demo" / name
    os.environ.update(
        DATABASE_NAME=name,
        DATABASE_USER=os.environ["DATABASE_MIGRATION_USER"],
        DATABASE_PASSWORD=os.environ["DATABASE_MIGRATION_PASSWORD"],
        DJANGO_SETTINGS_MODULE="config.settings.development",
        IDENTITY_PRIVATE_ROOT=str(directory / "private"),
        IDENTITY_KEY_FILE=str(directory / "key/primary.key"),
    )
    import django

    django.setup()
    from apps.identity.local_files import private_directory
    from django.core.management import call_command

    private_directory(directory)
    for item in ["private", "key"]:
        shutil.copytree(Path(source["directory"]) / item, directory / item)
    for item in ["browser-fixture.json", "browser-registry-fixture.json"]:
        shutil.copy2(Path(source["directory"]) / item, directory / item)
    reference = {
        "database": name,
        "directory": str(directory),
        "source_database": source["database"],
    }
    (directory / "reference.json").write_text(json.dumps(reference), encoding="utf-8")
    call_command("migrate", interactive=False, verbosity=0)
    from tests.ticket_demo import seed_tickets

    result = seed_tickets(directory)
    os.environ["DATABASE_USER"], os.environ["DATABASE_PASSWORD"] = runtime_user, runtime_password
    from scripts.evidence import evidence_path
    from scripts.grant_runtime import grant

    grant()
    report = evidence_path("synthetic-demo.json")
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    reference["report"] = str(report)
    reference_path = root / os.environ.get(
        "ASTRONEXUS_DEMO_REFERENCE", ".cache/f2-active-demo.json"
    )
    if not reference_path.resolve().is_relative_to((root / ".cache").resolve()):
        raise ValueError("The synthetic reference must remain in the project cache")
    reference_path.write_text(json.dumps(reference), encoding="utf-8")
    print(
        json.dumps(
            {
                "status": "PASS",
                "database": name,
                "counts": result["counts"],
                "report": str(report.relative_to(root)),
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
