"""Local synthetic validation harness; no production account provisioning."""


def main() -> None:
    import json
    import os
    import sys
    from pathlib import Path
    from uuid import uuid4

    ROOT = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
    import psycopg
    from cryptography.fernet import Fernet
    from psycopg import sql

    name = "f13_demo_" + uuid4().hex
    runtime_user = os.environ["DATABASE_USER"]
    runtime_password = os.environ["DATABASE_PASSWORD"]
    with psycopg.connect(
        dbname=os.environ["DATABASE_NAME"],
        user=os.environ["DATABASE_MIGRATION_USER"],
        password=os.environ["DATABASE_MIGRATION_PASSWORD"],
        host=os.environ["DATABASE_HOST"],
        port=os.environ["DATABASE_PORT"],
        autocommit=True,
    ) as conn:
        conn.execute(
            sql.SQL("CREATE DATABASE {} OWNER {}").format(
                sql.Identifier(name), sql.Identifier(os.environ["DATABASE_MIGRATION_USER"])
            )
        )
    os.environ["DATABASE_NAME"] = name
    os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.development"
    os.environ["DATABASE_USER"] = os.environ["DATABASE_MIGRATION_USER"]
    os.environ["DATABASE_PASSWORD"] = os.environ["DATABASE_MIGRATION_PASSWORD"]
    directory = ROOT / ".cache" / "registry-demo" / name
    os.environ["IDENTITY_PRIVATE_ROOT"] = str(directory / "private")
    os.environ["IDENTITY_KEY_FILE"] = str(directory / "key" / "primary.key")
    import django

    django.setup()
    from apps.identity.local_files import private_directory, private_write

    private_directory(directory)
    private_directory(directory / "key")
    private_write(directory / "key" / "primary.key", Fernet.generate_key())
    from django.core.management import call_command

    call_command("migrate", interactive=False, verbosity=0)
    from tests.identity_demo import seed_demo

    result = seed_demo(directory)
    from tests.registry_demo import seed_registry

    result["registry"] = seed_registry(directory)
    from tests.registry_demonstration import finish_registry

    result["demonstration"] = finish_registry(directory)
    os.environ["DATABASE_USER"] = runtime_user
    os.environ["DATABASE_PASSWORD"] = runtime_password
    from scripts.grant_runtime import grant

    grant()
    from scripts.evidence import evidence_path

    report = evidence_path("synthetic-demo.json")
    report.write_text(json.dumps(result, indent=2), encoding="utf-8")
    reference = {"database": name, "directory": str(directory), "report": str(report)}
    reference_path = ROOT / os.environ.get(
        "ASTRONEXUS_DEMO_REFERENCE", ".cache/f13-active-demo.json"
    )
    if not reference_path.resolve().is_relative_to((ROOT / ".cache").resolve()):
        raise ValueError("The synthetic reference must remain in the project cache")
    reference_path.write_text(json.dumps(reference), encoding="utf-8")
    print(
        json.dumps(
            {
                "status": "PASS",
                "database": name,
                "users": result["users"],
                "report": str(report.relative_to(ROOT)),
            }
        )
    )


if __name__ == "__main__":
    main()
