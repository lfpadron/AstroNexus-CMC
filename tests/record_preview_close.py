"""Record observed project closure; never stop the shared Podman machine."""

import hashlib
import json
import socket
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import preview_runtime as runtime
from scripts import preview_storage
from scripts.evidence import evidence_path
from scripts.preview_state import ACTIVE, ROOT, reference, resources, write_json


def main():
    value = reference()
    names = [
        "astronexus-preview_proxy_1",
        "astronexus-preview_backend_1",
        "astronexus-cmc_public_1",
        "astronexus-cmc_backend_1",
        "astronexus-cmc_db_1",
    ]
    services = {name: runtime.container_state(name) for name in names}
    ports = {}
    for port in (8080, 55432, 8000, 8001, 4321):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1):
                ports[str(port)] = "LISTENING"
        except OSError:
            ports[str(port)] = "CLOSED"
    machine = (
        runtime.run(
            [
                "podman",
                "machine",
                "inspect",
                "astrogatolabs",
                "--format",
                "{{.State}}",
            ]
        )
        .decode()
        .strip()
    )
    build = json.loads((ROOT / ".cache/preview/build.json").read_text(encoding="utf-8"))
    source_matches = build["source_sha256"] == runtime.source_digest()
    preview_storage.verify(value)
    no_baseline = not runtime.run(["git", "tag", "--list", "baseline-f3.1"]).strip()
    passed = (
        all(state in {"exited", "stopped"} for state in services.values())
        and all(state == "CLOSED" for state in ports.values())
        and machine == "running"
        and source_matches
        and no_baseline
    )
    report = {
        "status": "PASS" if passed else "FAIL",
        "recorded_at_utc": datetime.now(UTC).isoformat(),
        "command": "uv run python tests/record_preview_close.py",
        "services": services,
        "loopback_ports": ports,
        "shared_machine": machine,
        "active_instance": value["instance_id"],
        "active_database": value["database"],
        "active_reference_sha256": hashlib.sha256(ACTIVE.read_bytes()).hexdigest(),
        "private_key_verified_by_reference": True,
        "private_storage_retained": True,
        "build": build,
        "source_matches_image_build": source_matches,
        "resources": resources(enforce=False),
        "git_head_before_documentary_close": runtime.run(["git", "rev-parse", "HEAD"])
        .decode()
        .strip(),
        "git_pending_before_documentary_close": runtime.run(["git", "status", "--short"])
        .decode()
        .splitlines(),
        "no_push": True,
        "no_baseline_f31": no_baseline,
        "production_ready": False,
    }
    target = evidence_path("operations-close.json")
    write_json(target, report)
    (ROOT / "reports/F3.1/operations-close.json").write_text(
        json.dumps(
            {"evidence": str(target.relative_to(ROOT)), **report}, ensure_ascii=False, indent=2
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(
        json.dumps(
            {
                "status": report["status"],
                "services": services,
                "ports": ports,
                "machine": machine,
                "active_instance": value["instance_id"],
            }
        )
    )
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
