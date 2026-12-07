"""Independent retained clones for historical browser regression and bounded F2 load."""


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

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["registry", "load"])
    mode = parser.parse_args().mode
    root = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(root), str(root / "backend")]
    load_dotenv(root / ".env")
    source = json.loads(
        (
            root
            / (
                ".cache/f13-active-demo.json"
                if mode == "registry"
                else ".cache/f2-active-demo.json"
            )
        ).read_text(encoding="utf-8")
    )
    assert source["database"].startswith(("f13_demo_", "f2_demo_"))
    name = "f2_demo_" + mode + "_" + uuid4().hex
    runtime_user, runtime_password = os.environ["DATABASE_USER"], os.environ["DATABASE_PASSWORD"]
    with psycopg.connect(
        dbname=os.environ["DATABASE_NAME"],
        user=os.environ["DATABASE_MIGRATION_USER"],
        password=os.environ["DATABASE_MIGRATION_PASSWORD"],
        host=os.environ["DATABASE_HOST"],
        port=os.environ["DATABASE_PORT"],
        autocommit=True,
    ) as conn:
        assert (
            conn.execute(
                "SELECT count(*) FROM pg_stat_activity WHERE datname=%s", [source["database"]]
            ).fetchone()[0]
            == 0
        )
        conn.execute(
            sql.SQL("CREATE DATABASE {} TEMPLATE {} OWNER {}").format(
                sql.Identifier(name),
                sql.Identifier(source["database"]),
                sql.Identifier(os.environ["DATABASE_MIGRATION_USER"]),
            )
        )
    directory = root / ".cache/ticket-validation" / name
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
    for part in ["private", "key"]:
        shutil.copytree(Path(source["directory"]) / part, directory / part)
    for item in Path(source["directory"]).iterdir():
        if item.is_file() and item.suffix in {".json", ".xlsx"}:
            shutil.copy2(item, directory / item.name)
    call_command("migrate", interactive=False, verbosity=0)
    os.environ["DATABASE_USER"], os.environ["DATABASE_PASSWORD"] = runtime_user, runtime_password
    from scripts.grant_runtime import grant

    grant()
    reference = {
        "database": name,
        "directory": str(directory),
        "source_database": source["database"],
    }
    (root / f".cache/f2-{mode}-regression.json").write_text(json.dumps(reference), encoding="utf-8")
    print(json.dumps({"stage": "clone", "mode": mode, "database": name}), flush=True)
    if mode == "load":
        from tests.ticket_capacity import measure_capacity

        measure_capacity(directory)


if __name__ == "__main__":
    main()
