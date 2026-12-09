"""Serve only the isolated F3 fixture, with explicit exact synthetic-byte allowances."""


def main() -> None:
    import json
    import os
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    os.environ.setdefault("ASTRONEXUS_DEMO_REFERENCE", ".cache/f3-active-demo.json")
    reference = json.loads(
        (root / os.environ["ASTRONEXUS_DEMO_REFERENCE"]).read_text(encoding="utf-8")
    )
    if not reference["database"].startswith("f3_demo_"):
        raise ValueError("A synthetic F3 database is required")
    fixture = json.loads(
        (Path(reference["directory"]) / "browser-document-fixture.json").read_text(encoding="utf-8")
    )
    os.environ.update(
        DOCUMENTS_SYNTHETIC_FILES="1",
        DOCUMENTS_SYNTHETIC_HASHES=",".join(fixture["documents"]["synthetic_hashes"]),
        TICKETS_SYNTHETIC_UPLOADS="1",
        TICKETS_SYNTHETIC_HASHES=",".join(fixture["tickets"]["synthetic_hashes"]),
    )
    from tests.run_identity_demo import main as serve

    serve()


if __name__ == "__main__":
    main()
