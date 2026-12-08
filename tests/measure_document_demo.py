"""Measure an isolated, retained F3 load clone; never write to the accepted demo."""


def main() -> None:
    import argparse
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, help="Resume a retained load clone")
    arguments = parser.parse_args()
    if arguments.reference:
        path = arguments.reference.resolve()
        if not path.is_relative_to((root / ".cache/document-load").resolve()):
            raise ValueError("A retained load reference inside this project is required")
        reference = json.loads(path.read_text(encoding="utf-8"))
        name, directory = reference["database"], Path(reference["directory"]).resolve()
        if not name.startswith("f3_demo_load_") or directory != path.parent:
            raise ValueError("Invalid load reference")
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
        from django.core.management import call_command

        call_command("migrate", interactive=False, verbosity=0)
        from tests.document_capacity import measure_capacity

        measure_capacity(directory)
        return
    source = json.loads((root / ".cache/f3-active-demo.json").read_text(encoding="utf-8"))
    if not source["database"].startswith("f3_demo_"):
        raise ValueError("An isolated F3 source is required")
    name = "f3_demo_load_" + uuid4().hex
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
            raise RuntimeError("Stop the F3 demo server before cloning; no session was terminated")
        conn.execute(
            sql.SQL("CREATE DATABASE {} TEMPLATE {} OWNER {}").format(
                sql.Identifier(name),
                sql.Identifier(source["database"]),
                sql.Identifier(os.environ["DATABASE_MIGRATION_USER"]),
            )
        )
    directory = root / ".cache/document-load" / name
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

    private_directory(directory)
    for part in ("private", "key"):
        shutil.copytree(Path(source["directory"]) / part, directory / part)
    shutil.copy2(Path(source["directory"]) / "browser-document-fixture.json", directory)
    reference = {"database": name, "directory": str(directory), "source": source["database"]}
    private_write(directory / "reference.json", json.dumps(reference).encode())
    from tests.document_capacity import measure_capacity

    measure_capacity(directory)


if __name__ == "__main__":
    main()
