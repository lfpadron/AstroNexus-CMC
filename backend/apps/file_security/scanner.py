"""Bounded local ClamAV transports; raw output, filenames and payloads are never logged."""

import hashlib
import re
import socket
import struct
import subprocess
import time
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import connection
from django.utils import timezone

if TYPE_CHECKING:
    from .models import FileScanResult

MAX_BYTES = 25 * 1024 * 1024


class Verdict(StrEnum):
    CLEAN = "CLEAN"
    INFECTED = "INFECTED"
    ERROR = "ERROR"
    TIMEOUT = "TIMEOUT"
    UNAVAILABLE = "UNAVAILABLE"
    SIGNATURES_STALE = "SIGNATURES_STALE"
    UNSUPPORTED = "UNSUPPORTED"


@dataclass(frozen=True)
class EngineStatus:
    available: bool
    ready: bool
    engine_version: str = ""
    signature_version: str = ""
    signatures_at: datetime | None = None
    diagnostic: str = "ENGINE_UNAVAILABLE"


@dataclass(frozen=True)
class ScanObservation:
    operation_id: UUID
    content_hash: str
    byte_count: int
    scanned_at: datetime
    result: Verdict
    status: EngineStatus
    duration_ms: int
    diagnostic: str
    synthetic_only: bool = False


def max_signature_age() -> timedelta:
    return timedelta(hours=max(1, min(72, settings.FILE_SCAN_MAX_SIGNATURE_HOURS)))


def parse_version(value: bytes, *, at: datetime | None = None) -> EngineStatus:
    match = re.fullmatch(
        rb"ClamAV ([0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}(?:[-.a-zA-Z0-9]{1,20})?)"
        rb"/([0-9]{1,20})/([^\x00\r\n]{20,40})",
        value.strip(b"\x00\r\n "),
    )
    if not match:
        return EngineStatus(True, False, diagnostic="SIGNATURES_MISSING_OR_INVALID")
    try:
        date = datetime.strptime(match[3].decode("ascii"), "%a %b %d %H:%M:%S %Y").replace(
            tzinfo=UTC
        )
    except UnicodeError, ValueError:
        return EngineStatus(True, False, diagnostic="INVALID_SIGNATURE_DATE")
    now = at or timezone.now()
    ready = now - max_signature_age() <= date <= now + timedelta(minutes=5)
    return EngineStatus(
        True,
        ready,
        match[1].decode(),
        match[2].decode(),
        date,
        "READY" if ready else "SIGNATURES_STALE",
    )


def socket_command(command: bytes, content: bytes | None = None) -> bytes:
    timeout = max(1, min(30 if content is not None else 2, settings.FILE_SCAN_TIMEOUT_SECONDS))
    deadline = time.monotonic() + timeout
    with socket.create_connection(
        (settings.FILE_SCAN_HOST, settings.FILE_SCAN_PORT), timeout=timeout
    ) as client:
        client.sendall(b"z" + command + b"\0")
        if content is not None:
            for offset in range(0, len(content), 65536):
                client.settimeout(max(0.01, deadline - time.monotonic()))
                chunk = content[offset : offset + 65536]
                client.sendall(struct.pack(">I", len(chunk)) + chunk)
            client.sendall(b"\0\0\0\0")
        response = bytearray()
        while len(response) <= 4096:
            client.settimeout(max(0.01, deadline - time.monotonic()))
            chunk = client.recv(1024)
            if not chunk:
                break
            response.extend(chunk)
            if b"\0" in chunk:
                break
        if len(response) > 4096 or not response.endswith(b"\0"):
            raise ValueError("Invalid bounded scan response")
        return bytes(response).rstrip(b"\0")


def exec_command(
    arguments: list[str], content: bytes | None = None
) -> subprocess.CompletedProcess[bytes]:
    engine = settings.FILE_SCAN_ENGINE
    name = settings.FILE_SCAN_CONTAINER
    if engine not in {"podman", "docker"} or not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", name):
        raise ValueError("Invalid local scan transport")
    return subprocess.run(
        [
            engine,
            "exec",
            "-i",
            name,
            "clamdscan",
            "--config-file=/etc/clamav/clamd.conf",
            *arguments,
        ],
        input=content or b"",
        capture_output=True,
        check=False,
        timeout=max(
            1, min(30 if "--stream" in arguments else 2, settings.FILE_SCAN_TIMEOUT_SECONDS)
        ),
    )


def engine_status() -> EngineStatus:
    try:
        if settings.FILE_SCAN_TRANSPORT == "tcp":
            if socket_command(b"PING") != b"PONG":
                return EngineStatus(True, False, diagnostic="ENGINE_STARTING")
            return parse_version(socket_command(b"VERSION"))
        if settings.FILE_SCAN_TRANSPORT == "exec":
            ping = exec_command(["--ping=1:1", "--quiet"])
            if ping.returncode:
                return EngineStatus(False, False, diagnostic="ENGINE_UNAVAILABLE_OR_STARTING")
            version = exec_command(["--version"])
            return (
                parse_version(version.stdout)
                if version.returncode == 0
                else EngineStatus(True, False, diagnostic="VERSION_UNAVAILABLE")
            )
        return EngineStatus(False, False)
    except TimeoutError, subprocess.TimeoutExpired:
        return EngineStatus(False, False, diagnostic="ENGINE_TIMEOUT")
    except OSError, ValueError:
        return EngineStatus(False, False, diagnostic="ENGINE_UNAVAILABLE")


def synthetic_allowed(content_hash: str) -> bool:
    return (
        settings.DOCUMENTS_SYNTHETIC_FILES
        and str(connection.settings_dict["NAME"]).startswith(("f3_demo_", "test_f3_"))
        and content_hash in settings.DOCUMENTS_SYNTHETIC_HASHES
    )


def scan_bytes(content: bytes, *, allow_synthetic: bool = False) -> ScanObservation:
    start = time.monotonic()
    digest = hashlib.sha256(content).hexdigest()
    base = ScanObservation(
        uuid4(),
        digest,
        len(content),
        timezone.now(),
        Verdict.UNAVAILABLE,
        EngineStatus(False, False),
        0,
        "ENGINE_UNAVAILABLE",
    )
    if not content or len(content) > MAX_BYTES:
        return replace(base, result=Verdict.UNSUPPORTED, diagnostic="SIZE_NOT_SUPPORTED")
    status = engine_status()
    if not status.ready:
        if allow_synthetic and not status.available and synthetic_allowed(digest):
            return replace(
                base,
                result=Verdict.CLEAN,
                status=EngineStatus(
                    False, False, "synthetic", "controlled", None, "SYNTHETIC_ONLY"
                ),
                diagnostic="SYNTHETIC_ONLY",
                synthetic_only=True,
            )
        verdict = (
            Verdict.SIGNATURES_STALE
            if status.diagnostic == "SIGNATURES_STALE"
            else Verdict.TIMEOUT
            if status.diagnostic == "ENGINE_TIMEOUT"
            else Verdict.UNAVAILABLE
        )
        return replace(
            base,
            result=verdict,
            status=status,
            diagnostic=status.diagnostic,
            duration_ms=int((time.monotonic() - start) * 1000),
        )
    try:
        return_code = None
        if settings.FILE_SCAN_TRANSPORT == "tcp":
            response = socket_command(b"INSTREAM", content)
        else:
            process = exec_command(["--stream", "--no-summary", "-"], content)
            response = process.stdout.strip()
            return_code = process.returncode
        # Only expected stream result lines are accepted; diagnostics are never copied.
        if re.fullmatch(rb"(?:stream|stdin): OK", response):
            verdict, diagnostic = Verdict.CLEAN, "NO_THREAT_DETECTED"
        elif re.fullmatch(rb"(?:stream|stdin): [A-Za-z0-9_.:-]{1,150} FOUND", response):
            verdict, diagnostic = Verdict.INFECTED, "THREAT_DETECTED"
        else:
            verdict, diagnostic = Verdict.ERROR, "UNEXPECTED_SCAN_RESPONSE"
        if return_code is not None and return_code != (1 if verdict == Verdict.INFECTED else 0):
            verdict, diagnostic = Verdict.ERROR, "SCAN_PROCESS_FAILED"
        after = engine_status()
        if not after.ready or (after.engine_version, after.signature_version) != (
            status.engine_version,
            status.signature_version,
        ):
            verdict, diagnostic = Verdict.ERROR, "ENGINE_CHANGED_DURING_SCAN"
    except TimeoutError, subprocess.TimeoutExpired:
        verdict, diagnostic = Verdict.TIMEOUT, "SCAN_TIMEOUT"
    except OSError, ValueError:
        verdict, diagnostic = Verdict.ERROR, "SCAN_TRANSPORT_ERROR"
    return replace(
        base,
        result=verdict,
        status=status,
        diagnostic=diagnostic,
        duration_ms=int((time.monotonic() - start) * 1000),
    )


def require_clean(
    observation: ScanObservation, content: bytes, *, same_generation: bool = False
) -> None:
    if (
        observation.result != Verdict.CLEAN
        or observation.content_hash != hashlib.sha256(content).hexdigest()
        or observation.byte_count != len(content)
    ):
        raise ValidationError(
            "El archivo no tiene un resultado de escaneo válido para estos bytes."
        )
    if observation.synthetic_only:
        if not synthetic_allowed(observation.content_hash):
            raise ValidationError("El archivo sintético no está habilitado en esta demostración.")
        return
    now = timezone.now() if same_generation else observation.scanned_at
    status = engine_status()
    if (
        not status.ready
        or not observation.status.signatures_at
        or not now - max_signature_age()
        <= observation.status.signatures_at
        <= now + timedelta(minutes=5)
    ):
        raise ValidationError(
            "El motor o sus firmas no están listos; la entrega permanece bloqueada."
        )
    if same_generation and (status.engine_version, status.signature_version) != (
        observation.status.engine_version,
        observation.status.signature_version,
    ):
        raise ValidationError("El motor o sus firmas cambiaron; vuelva a verificar el archivo.")


def persist(
    observation: ScanObservation, *, institution_id: UUID, actor_id: UUID
) -> FileScanResult:
    from .models import FileScanResult

    return FileScanResult.objects.create(
        institution_id=institution_id,
        actor_id=actor_id,
        operation_id=observation.operation_id,
        content_hash=observation.content_hash,
        byte_count=observation.byte_count,
        engine="SYNTHETIC" if observation.synthetic_only else "ClamAV",
        engine_version=observation.status.engine_version,
        signature_version=observation.status.signature_version,
        signatures_at=observation.status.signatures_at,
        scanned_at=observation.scanned_at,
        result=observation.result,
        duration_ms=observation.duration_ms,
        diagnostic=observation.diagnostic,
        synthetic_only=observation.synthetic_only,
    )


def observation_from_record(record: FileScanResult) -> ScanObservation:
    return ScanObservation(
        record.operation_id,
        record.content_hash,
        record.byte_count,
        record.scanned_at,
        Verdict(record.result),
        EngineStatus(
            True,
            True,
            record.engine_version,
            record.signature_version,
            record.signatures_at,
            record.diagnostic,
        ),
        record.duration_ms,
        record.diagnostic,
        record.synthetic_only,
    )
