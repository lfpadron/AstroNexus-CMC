"""Real isolated Preview preservation, recovery and reset; retains every destination."""

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import preview_data as data
from scripts import preview_runtime as runtime
from scripts.backup_restore import schema_snapshot, snapshot
from scripts.evidence import evidence_path
from scripts.preview_state import (
    ACTIVE,
    PRIVATE,
    PreviewError,
    inventory,
    operation_lock,
    reference,
    resources,
    write_json,
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["persistence", "backup", "restore", "reset", "degraded"])
    stage = parser.parse_args().stage
    state_file = PRIVATE / "lifecycle.json"
    state = json.loads(state_file.read_text(encoding="utf-8")) if state_file.exists() else {}
    started = time.monotonic()
    with operation_lock():
        value = reference()
        result: dict[str, object] = {
            "stage": stage,
            "instance_id": value["instance_id"],
            "resources_before": resources(enforce=False),
        }
        if stage == "persistence":
            runtime.stop(value)
            before = snapshot("podman", value["database"])
            files = inventory(Path(value["directory"]) / "private")
            active = ACTIVE.read_bytes()
            launch = time.monotonic()
            assert runtime.start(value, open_browser=False)["state"] == "READY"
            result["start_seconds"] = round(time.monotonic() - launch, 3)
            # A second start must preserve the same instance without provisioning.
            assert runtime.start(value, open_browser=False)["state"] == "READY"
            runtime.stop(value)
            assert ACTIVE.read_bytes() == active
            assert snapshot("podman", value["database"]) == before
            assert inventory(Path(value["directory"]) / "private") == files
            state["original"] = value["instance_id"]
            result.update(
                tables=before,
                files=files,
                active_reference_sha256=hashlib.sha256(active).hexdigest(),
                preserved=True,
            )
        elif stage == "backup":
            runtime.stop(value)
            bundle = data.backup(value)
            state["backup"] = bundle.name
            result.update(backup=bundle.name, restore_functional="NOT RUN")
        elif stage == "restore":
            runtime.stop(value)
            original = ACTIVE.read_bytes()
            restored = data.restore(state["backup"])
            assert ACTIVE.read_bytes() == original
            state["restored"] = restored["instance_id"]
            data.select_instance(restored["instance_id"])
            assert runtime.start(restored, open_browser=False)["state"] == "READY"
            result.update(
                restored_instance=restored["instance_id"],
                schema=schema_snapshot("podman", restored["database"]),
                authentication="NOT RUN; separate real browser check",
            )
        elif stage == "reset":
            runtime.stop(value)
            original = data.select_instance(state["original"])
            before = snapshot("podman", original["database"])
            files = inventory(Path(original["directory"]) / "private")
            active = ACTIVE.read_bytes()
            try:
                data.prepare(port=80)
            except PreviewError:
                pass
            else:
                raise AssertionError("Invalid preparation should be rejected")
            assert ACTIVE.read_bytes() == active
            fresh = data.prepare()
            assert fresh["instance_id"] != original["instance_id"]
            assert snapshot("podman", original["database"]) == before
            assert inventory(Path(original["directory"]) / "private") == files
            state["reset"] = fresh["instance_id"]
            assert runtime.start(fresh, open_browser=False)["state"] == "READY"
            runtime.stop(fresh)
            data.select_instance(original["instance_id"])
            assert runtime.start(original, open_browser=False)["state"] == "READY"
            result.update(
                original_preserved=True,
                failed_preparation_kept_reference=True,
                new_instance=fresh["instance_id"],
                historical_selection="PASS",
                final_instance=original["instance_id"],
            )
        elif stage == "degraded":
            assert runtime.status(value)["state"] == "READY"
            runtime.compose(["stop", "backend"])
            try:
                assert runtime.http_status(value["origin"] + "/") == 200
                assert runtime.http_status(value["origin"] + "/portal/login/") == 503
                assert runtime.status(value)["state"] == "DEGRADED"
            finally:
                runtime.compose(["start", "backend"])
            deadline = time.monotonic() + 45
            while (
                runtime.http_status(value["origin"] + "/api/v1/health/ready/") != 200
                and time.monotonic() < deadline
            ):
                time.sleep(0.5)
            assert runtime.status(value)["state"] == "READY"
            result.update(
                public_with_backend_off=200, private_with_backend_off=503, recovered="READY"
            )
        write_json(state_file, state, replace=True)
        result.update(
            status="PASS",
            elapsed_seconds=round(time.monotonic() - started, 3),
            resources_after=resources(enforce=False),
            command="uv run python tests/validate_preview_lifecycle.py " + stage,
        )
        target = evidence_path("lifecycle-" + stage + ".json")
        write_json(target, result)
        print(json.dumps({"status": "PASS", "stage": stage, "report": str(target)}))


if __name__ == "__main__":
    main()
