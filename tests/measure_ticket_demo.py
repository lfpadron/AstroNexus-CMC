"""Resume the retained optional load clone, subject to the same resource guard."""


def main() -> None:
    import json
    import os
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(root), str(root / "backend")]
    reference = json.loads((root / ".cache/f2-load-regression.json").read_text(encoding="utf-8"))
    assert reference["database"].startswith("f2_demo_load_")
    directory = Path(reference["directory"])
    os.environ.update(
        DATABASE_NAME=reference["database"],
        DJANGO_SETTINGS_MODULE="config.settings.development",
        IDENTITY_PRIVATE_ROOT=str(directory / "private"),
        IDENTITY_KEY_FILE=str(directory / "key/primary.key"),
    )
    import django

    django.setup()
    from tests.ticket_capacity import measure_capacity

    measure_capacity(directory)


if __name__ == "__main__":
    main()
