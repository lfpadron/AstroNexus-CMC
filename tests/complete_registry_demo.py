"""Resume a synthetic demo without replacing its protected identity fixture."""


def main() -> None:
    import json
    import os
    import re
    import sys
    from pathlib import Path

    from dotenv import load_dotenv

    root = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(root), str(root / "backend")]
    name = sys.argv[1]
    if not re.fullmatch(r"f13_demo_[a-f0-9]{32}", name):
        raise ValueError("Invalid synthetic database name")
    load_dotenv(root / ".env")
    runtime = os.environ["DATABASE_USER"], os.environ["DATABASE_PASSWORD"]
    directory = root / ".cache/registry-demo" / name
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
    from tests.registry_demonstration import finish_registry

    result = finish_registry(directory)
    os.environ["DATABASE_USER"], os.environ["DATABASE_PASSWORD"] = runtime
    from scripts.evidence import evidence_path
    from scripts.grant_runtime import grant

    grant()
    report = evidence_path("synthetic-demo.json")
    report.write_text(json.dumps(result, indent=2), encoding="utf-8")
    (root / ".cache/f13-active-demo.json").write_text(
        json.dumps({"database": name, "directory": str(directory), "report": str(report)}),
        encoding="utf-8",
    )
    print(json.dumps({"status": "PASS", "database": name, "report": str(report.relative_to(root))}))


if __name__ == "__main__":
    main()
