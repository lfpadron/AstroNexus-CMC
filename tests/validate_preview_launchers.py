"""Exercise the real BAT launchers from an unrelated directory and a spaced junction."""

import json
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import preview_runtime as runtime
from scripts.evidence import evidence_path
from scripts.preview_state import ROOT, operation_lock, reference, write_json


def main() -> None:
    work = Path(tempfile.mkdtemp(prefix="astronexus-launcher-"))
    junction = work / "project with spaces"
    powershell = shutil.which("pwsh") or "powershell"
    environment = runtime.environment()
    environment.update(
        ASTRONEXUS_NO_PAUSE="1",
        PREVIEW_TEST_JUNCTION=str(junction),
        PREVIEW_TEST_ROOT=str(ROOT),
    )
    subprocess.run(
        [
            powershell,
            "-NoProfile",
            "-Command",
            "New-Item -ItemType Junction -Path $env:PREVIEW_TEST_JUNCTION "
            "-Target $env:PREVIEW_TEST_ROOT | Out-Null",
        ],
        env=environment,
        check=True,
        capture_output=True,
        timeout=20,
    )
    rows = []

    def invoke(name: str, *arguments: str, expected: int = 0, input_text: str = "") -> None:
        environment.update(
            PREVIEW_TEST_LAUNCHER=str(junction / name), PREVIEW_TEST_ARGUMENTS=json.dumps(arguments)
        )
        began = time.monotonic()
        process = subprocess.run(
            [
                powershell,
                "-NoProfile",
                "-Command",
                "$previewArguments = @($env:PREVIEW_TEST_ARGUMENTS | ConvertFrom-Json); "
                "& $env:PREVIEW_TEST_LAUNCHER @previewArguments; exit $LASTEXITCODE",
            ],
            cwd=work,
            env=environment,
            input=input_text,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=600,
        )
        # Only operator status and fixed errors are written by these commands.
        log = evidence_path(f"launchers/{len(rows) + 1:02d}-{name}.txt")
        log.write_text(process.stdout + process.stderr, encoding="utf-8", newline="\n")
        row = {
            "command": name + " " + " ".join(arguments),
            "exit_code": process.returncode,
            "expected_exit": expected,
            "status": "PASS" if process.returncode == expected else "FAIL",
            "seconds": round(time.monotonic() - began, 3),
            "evidence": str(log.relative_to(ROOT)),
            "cwd": "unrelated temporary directory",
            "path": "junction containing spaces",
        }
        rows.append(row)
        if process.returncode != expected:
            write_json(evidence_path("launcher-validation.json"), {"status": "FAIL", "cases": rows})
            raise AssertionError("Launcher failed; inspect its bounded operator log")

    active = reference()
    invoke("status-astronexus.bat")
    invoke("start-astronexus.bat", "--no-open")
    invoke("start-astronexus.bat", "--no-open")
    with operation_lock():
        invoke("start-astronexus.bat", "--no-open", expected=3)
        invoke("backup-astronexus.bat", expected=3)
        invoke("reset-demo.bat", "--confirm", expected=3)
    invoke("stop-astronexus.bat")
    invoke("stop-astronexus.bat")
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 8080))
        listener.listen()
        invoke("start-astronexus.bat", "--no-open", expected=3)
    invoke("reset-demo.bat", expected=2, input_text="CANCELAR\n")
    assert reference()["instance_id"] == active["instance_id"]
    invoke("backup-astronexus.bat")
    invoke("start-astronexus.bat", "--no-open")
    invoke("status-astronexus.bat")
    assert reference()["instance_id"] == active["instance_id"]
    write_json(
        evidence_path("launcher-validation.json"),
        {
            "status": "PASS",
            "cases": rows,
            "active_instance_preserved": True,
            "retained_test_directory": str(work),
            "junction_target": str(ROOT),
            "shared_machine_stopped": False,
            "destructive_operations": False,
        },
    )
    print(
        "PASS: real BAT launchers, spaced path, unrelated cwd, locking, "
        "occupied port and cancelled reset"
    )


if __name__ == "__main__":
    main()
