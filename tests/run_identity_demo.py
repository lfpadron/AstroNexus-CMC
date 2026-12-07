"""Local synthetic validation harness; no production account provisioning."""


def main() -> None:
    import json
    import os
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    reference_path = root / os.environ.get(
        "ASTRONEXUS_DEMO_REFERENCE", ".cache/f12-active-demo.json"
    )
    reference = json.loads(reference_path.read_text(encoding="utf-8"))
    directory = Path(reference["directory"])
    os.environ["DATABASE_NAME"] = reference["database"]
    os.environ["IDENTITY_PRIVATE_ROOT"] = str(directory / "private")
    os.environ["IDENTITY_KEY_FILE"] = str(directory / "key/primary.key")
    os.environ["PORTAL_ORIGIN"] = "http://127.0.0.1:8001"
    os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.development"
    sys.path.insert(0, str(root / "backend"))
    from django.core.management import execute_from_command_line

    execute_from_command_line(["manage.py", "runserver", "127.0.0.1:8001", "--noreload"])


if __name__ == "__main__":
    main()
