"""Project-local Compose provider and redacted output (no global configuration)."""

import os
import subprocess
import sys
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]


def run(arguments: list[str]) -> int:
    environment = os.environ.copy()
    executable = "Scripts/podman-compose.exe" if os.name == "nt" else "bin/podman-compose"
    environment["PODMAN_COMPOSE_PROVIDER"] = str(ROOT / ".venv" / executable)
    # podman-compose 1.6 treats absolute Windows drive paths as Git URLs and omits -f.
    # Build with explicit relative paths through Podman; do not patch third-party code.
    if arguments == ["build"] or "--build" in arguments:
        for service in ("backend", "public"):
            build_result = subprocess.run(
                [
                    "podman",
                    "build",
                    "-t",
                    f"localhost/astronexus-cmc_{service}:0.1",
                    "-f",
                    f"infrastructure/containers/{service}.Containerfile",
                    ".",
                ],
                cwd=ROOT,
                env=environment,
                check=False,
            )
            if build_result.returncode:
                return build_result.returncode
        if arguments == ["build"]:
            return 0
        arguments = [value for value in arguments if value != "--build"] + ["--no-build"]
    result = subprocess.run(
        ["podman", "compose", *arguments],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    output = result.stdout + result.stderr
    for key, value in dotenv_values(ROOT / ".env").items():
        if value and ("PASSWORD" in key or "SECRET" in key):
            output = output.replace(value, "[REDACTED]")
    print(output)
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(run(sys.argv[1:]))
