"""Adapter unit tests only. These do not claim real ClamAV detection."""

import hashlib
import socket
import subprocess
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from apps.file_security import scanner
from django.core.exceptions import ValidationError
from django.utils import timezone


def observation(content=b"synthetic bounded bytes"):
    now = timezone.now()
    status = scanner.EngineStatus(True, True, "1.5.5", "100", now, "READY")
    return scanner.ScanObservation(
        uuid4(),
        hashlib.sha256(content).hexdigest(),
        len(content),
        now,
        scanner.Verdict.CLEAN,
        status,
        1,
        "NO_THREAT_DETECTED",
    )


@pytest.mark.parametrize("case", ["ready", "stale", "future", "missing", "malformed", "bad_date"])
def test_F3_AV_UNIT_001_signature_readiness(case):
    now = datetime(2026, 12, 7, 12, tzinfo=UTC)
    values = {
        "ready": b"ClamAV 1.5.5/100/Mon Dec  7 11:00:00 2026",
        "stale": b"ClamAV 1.5.5/100/Fri Dec  4 11:00:00 2026",
        "future": b"ClamAV 1.5.5/100/Tue Dec  8 11:00:00 2026",
        "missing": b"ClamAV 1.5.5",
        "malformed": b"not a valid bounded version",
        "bad_date": b"ClamAV 1.5.5/100/Mon Dec 99 99:99:99 2026",
    }
    result = scanner.parse_version(values[case], at=now)
    assert result.available
    assert result.ready is (case == "ready")


@pytest.mark.parametrize(
    "case",
    [
        "clean",
        "infected",
        "unexpected",
        "timeout",
        "transport",
        "changed",
        "stale",
        "unavailable",
        "starting",
        "status_timeout",
        "empty",
        "oversized",
    ],
)
def test_F3_AV_UNIT_002_verdicts_are_fail_closed(case, monkeypatch, settings):
    settings.FILE_SCAN_TRANSPORT = "tcp"
    clean = observation()
    status = clean.status
    if case in {"stale", "unavailable", "starting", "status_timeout"}:
        status = scanner.EngineStatus(
            case in {"stale", "starting"},
            False,
            diagnostic={
                "stale": "SIGNATURES_STALE",
                "unavailable": "ENGINE_UNAVAILABLE",
                "starting": "ENGINE_STARTING",
                "status_timeout": "ENGINE_TIMEOUT",
            }[case],
        )
    calls = 0

    def engine():
        nonlocal calls
        calls += 1
        return (
            replace(status, signature_version="101") if case == "changed" and calls > 1 else status
        )

    monkeypatch.setattr(scanner, "engine_status", engine)

    def transport(*args):
        if case == "timeout":
            raise TimeoutError
        if case == "transport":
            raise OSError
        return {
            "infected": b"stream: Synthetic.Test FOUND",
            "unexpected": b"untrusted unexpected output",
        }.get(case, b"stream: OK")

    monkeypatch.setattr(scanner, "socket_command", transport)
    content = (
        b""
        if case == "empty"
        else b"x" * (scanner.MAX_BYTES + 1)
        if case == "oversized"
        else b"synthetic bounded bytes"
    )
    result = scanner.scan_bytes(content)
    expected = {
        "clean": "CLEAN",
        "infected": "INFECTED",
        "unexpected": "ERROR",
        "timeout": "TIMEOUT",
        "transport": "ERROR",
        "changed": "ERROR",
        "stale": "SIGNATURES_STALE",
        "unavailable": "UNAVAILABLE",
        "starting": "UNAVAILABLE",
        "status_timeout": "TIMEOUT",
        "empty": "UNSUPPORTED",
        "oversized": "UNSUPPORTED",
    }
    assert result.result.value == expected[case]
    assert result.content_hash == hashlib.sha256(content).hexdigest()
    assert result.byte_count == len(content)


@pytest.mark.parametrize(
    "case",
    [
        "clean",
        "changed_bytes",
        "changed_size",
        "infected",
        "unavailable",
        "stale_scan",
        "engine_changed",
        "old_delivery",
    ],
)
def test_F3_AV_UNIT_003_exact_bytes_and_generation(case, monkeypatch):
    result = observation()
    status = result.status
    content = b"synthetic bounded bytes"
    if case == "changed_bytes":
        content = b"different bounded bytes"
    elif case == "changed_size":
        result = replace(result, byte_count=1)
    elif case == "infected":
        result = replace(result, result=scanner.Verdict.INFECTED)
    elif case == "unavailable":
        status = replace(status, ready=False)
    elif case == "stale_scan":
        result = replace(
            result, status=replace(status, signatures_at=timezone.now() - timedelta(days=4))
        )
    elif case == "engine_changed":
        status = replace(status, signature_version="101")
    elif case == "old_delivery":
        old = timezone.now() - timedelta(days=40)
        result = replace(result, scanned_at=old, status=replace(status, signatures_at=old))
    monkeypatch.setattr(scanner, "engine_status", lambda: status)
    if case in {"clean", "old_delivery"}:
        scanner.require_clean(result, content, same_generation=case != "old_delivery")
    else:
        with pytest.raises(ValidationError):
            scanner.require_clean(result, content, same_generation=True)


@pytest.mark.parametrize(
    "case",
    ["tcp", "starting", "exec", "exec_down", "exec_bad_version", "timeout", "oserror", "disabled"],
)
def test_F3_AV_UNIT_004_status_transports(case, monkeypatch, settings):
    settings.FILE_SCAN_TRANSPORT = (
        "exec" if case.startswith("exec") else "disabled" if case == "disabled" else "tcp"
    )
    version = b"ClamAV 1.5.5/100/Mon Dec  7 11:00:00 2026"

    def transport(command):
        if case == "timeout":
            raise TimeoutError
        if case == "oserror":
            raise OSError
        if command == b"PING":
            return b"STARTING" if case == "starting" else b"PONG"
        return version

    monkeypatch.setattr(scanner, "socket_command", transport)
    monkeypatch.setattr(
        scanner,
        "exec_command",
        lambda args: subprocess.CompletedProcess(
            args,
            1 if case == "exec_down" or case == "exec_bad_version" and "--version" in args else 0,
            stdout=version,
            stderr=b"",
        ),
    )
    result = scanner.engine_status()
    assert result.available is (case in {"tcp", "starting", "exec", "exec_bad_version"})


def test_F3_AV_UNIT_005_socket_framing_and_response_bounds(monkeypatch, settings):
    settings.FILE_SCAN_TIMEOUT_SECONDS = 1

    class FakeSocket:
        def __init__(self, response):
            self.response, self.sent = response, []

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def sendall(self, value):
            self.sent.append(value)

        def settimeout(self, value):
            assert 0 < value <= 1

        def recv(self, size):
            response, self.response = self.response, b""
            return response

    connection = FakeSocket(b"stream: OK\0")
    monkeypatch.setattr(socket, "create_connection", lambda *args, **kwargs: connection)
    assert scanner.socket_command(b"INSTREAM", b"abc") == b"stream: OK"
    assert connection.sent == [b"zINSTREAM\0", b"\0\0\0\x03abc", b"\0\0\0\0"]
    for invalid in (b"missing terminator", b"x" * 4097 + b"\0"):
        connection = FakeSocket(invalid)
        with pytest.raises(ValueError):
            scanner.socket_command(b"PING")


@pytest.mark.parametrize("case", ["valid", "engine", "container"])
def test_F3_AV_UNIT_006_exec_arguments_not_shell(case, monkeypatch, settings):
    settings.FILE_SCAN_ENGINE = "podman" if case != "engine" else "shell"
    settings.FILE_SCAN_CONTAINER = (
        "astronexus-cmc_antimalware_1" if case != "container" else "name;command"
    )
    observed = []
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda args, **kwargs: (
            observed.append((args, kwargs))
            or subprocess.CompletedProcess(args, 0, stdout=b"", stderr=b"")
        ),
    )
    if case == "valid":
        scanner.exec_command(["--ping=1:1"], b"synthetic")
        assert observed[0][1]["input"] == b"synthetic" and "shell" not in observed[0][1]
    else:
        with pytest.raises(ValueError):
            scanner.exec_command([])
