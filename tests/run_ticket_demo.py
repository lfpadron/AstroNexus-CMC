"""Run only the isolated synthetic F2 fixture with its explicit file allowlist."""


def main() -> None:
    import json
    import os
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    reference_path = os.environ.setdefault(
        "ASTRONEXUS_DEMO_REFERENCE", ".cache/f2-active-demo.json"
    )
    reference = json.loads((root / reference_path).read_text(encoding="utf-8"))
    if not reference["database"].startswith("f2_demo_"):
        raise ValueError("Synthetic F2 database required")
    fixture = json.loads(
        (Path(reference["directory"]) / "browser-ticket-fixture.json").read_text(encoding="utf-8")
    )
    os.environ["TICKETS_SYNTHETIC_UPLOADS"] = "1"
    os.environ["TICKETS_SYNTHETIC_HASHES"] = ",".join(fixture["tickets"]["synthetic_hashes"])
    from tests.run_identity_demo import main as serve

    serve()


if __name__ == "__main__":
    main()
