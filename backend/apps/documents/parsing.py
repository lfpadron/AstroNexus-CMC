"""Parse isolated bytes with explicit wall-time/RSS limits outside database locks."""

import json
import os
import subprocess
import sys
import time
from contextlib import suppress
from pathlib import Path
from typing import Any

import psutil
from django.conf import settings

MAX_SECONDS = 10
MAX_RSS = 384 * 1024 * 1024


def parse_file(content: bytes, kind: str, *, extract: bool) -> dict[str, Any]:
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(Path(settings.BASE_DIR))
    try:
        process = subprocess.Popen(
            [sys.executable, "-m", "apps.documents.file_worker", kind, "1" if extract else "0"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env=environment,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
    except OSError:
        return {
            "valid": False,
            "diagnostic": "PARSER_UNAVAILABLE",
            "text": "",
            "extraction": "FAILED",
            "peak_rss": 0,
            "elapsed_ms": 0,
        }
    started, peak = time.monotonic(), 0
    first = True
    failure = "PARSER_ERROR"
    while True:
        with suppress(psutil.NoSuchProcess):
            peak = max(peak, psutil.Process(process.pid).memory_info().rss)
        if peak > MAX_RSS or time.monotonic() - started > MAX_SECONDS:
            failure = "PARSER_RESOURCE_LIMIT"
            process.kill()
            process.communicate()
            break
        try:
            output, _ = process.communicate(input=content if first else None, timeout=0.05)
            if process.returncode == 0 and len(output) <= 700_000:
                result = json.loads(output)
                if isinstance(result, dict) and type(result.get("valid")) is bool:
                    result.update(
                        peak_rss=peak, elapsed_ms=int((time.monotonic() - started) * 1000)
                    )
                    return result
            break
        except subprocess.TimeoutExpired:
            first = False
        except ValueError, UnicodeError:
            break
    return {
        "valid": False,
        "diagnostic": failure,
        "text": "",
        "extraction": "FAILED",
        "peak_rss": peak,
        "elapsed_ms": int((time.monotonic() - started) * 1000),
    }
