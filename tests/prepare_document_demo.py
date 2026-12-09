"""Clone accepted F2 into a new private F3 database; never migrate the source."""


def main() -> None:
    import json
    import os
    import shutil
    import sys
    from pathlib import Path
    from uuid import uuid4

    import psycopg
    from dotenv import load_dotenv
    from psycopg import sql

    root = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(root), str(root / "backend")]
    load_dotenv(root / ".env")
    source = json.loads((root / ".cache/f2-active-demo.json").read_text(encoding="utf-8"))
    if not source["database"].startswith("f2_demo_"):
        raise ValueError("Only the accepted isolated F2 demonstration may be cloned")
    name = "f3_demo_" + uuid4().hex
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
            raise RuntimeError("Source has active connections; nothing was terminated")
        conn.execute(
            sql.SQL("CREATE DATABASE {} TEMPLATE {} OWNER {}").format(
                sql.Identifier(name),
                sql.Identifier(source["database"]),
                sql.Identifier(os.environ["DATABASE_MIGRATION_USER"]),
            )
        )
    directory = root / ".cache/document-demo" / name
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
    from apps.identity.local_files import private_directory, private_write
    from django.core.management import call_command

    from scripts.evidence import evidence_path

    private_directory(directory)
    for item in ("private", "key"):
        shutil.copytree(Path(source["directory"]) / item, directory / item)
    for item in (
        "browser-fixture.json",
        "browser-registry-fixture.json",
        "browser-ticket-fixture.json",
    ):
        shutil.copy2(Path(source["directory"]) / item, directory / item)
    reference = {
        "database": name,
        "directory": str(directory),
        "source_database": source["database"],
    }
    private_write(directory / "reference.json", json.dumps(reference).encode())
    call_command("migrate", interactive=False, verbosity=0)
    from tests.document_demo import seed_documents

    result = seed_documents(directory)
    os.environ["DATABASE_USER"], os.environ["DATABASE_PASSWORD"] = runtime_user, runtime_password
    from scripts.grant_runtime import grant

    grant()
    report = evidence_path("document-synthetic-demo.json")
    with report.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    reference["report"] = str(report)
    pointer = root / os.environ.get("ASTRONEXUS_DEMO_REFERENCE", ".cache/f3-active-demo.json")
    if pointer.exists():
        private_write(directory / "previous-reference.json", pointer.read_bytes())
    temporary = root / ".cache" / ("f3-reference-" + uuid4().hex + ".tmp")
    assert temporary.resolve().parent == pointer.resolve().parent == (root / ".cache").resolve()
    private_write(temporary, json.dumps(reference).encode())
    temporary.replace(pointer)
    print(
        json.dumps(
            {
                "status": result["status"],
                "database": name,
                "counts": result["counts"],
                "report": str(report.relative_to(root)),
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
