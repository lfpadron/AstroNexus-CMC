"""Private, confined state and OS-owned operation locks for the local Preview."""

import hashlib
import json
import os
import shutil
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID, uuid4

import psutil

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / ".cache/preview"
ACTIVE = PRIVATE / "active.json"
VERSION = "Preview 0.1"
MIN_MEMORY = 1024**3
MIN_DISK = 3 * 1024**3


class PreviewError(RuntimeError):
    """An operator-safe message, never subprocess output or private values."""


def now() -> str:
    return datetime.now(UTC).isoformat()


def identifier() -> str:
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ-") + uuid4().hex[:8]


def private_directory(path: Path) -> None:
    sys.path.insert(0, str(ROOT / "backend"))
    from apps.identity.local_files import private_directory as secure

    secure(path)


def write_json(path: Path, value: Any, *, replace: bool = False) -> None:
    content = json.dumps(value, ensure_ascii=False, indent=2).encode("utf-8") + b"\n"
    destination = path.with_name(path.name + "." + uuid4().hex + ".tmp") if replace else path
    descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(content)
        stream.flush()
        os.fsync(stream.fileno())
    if replace:
        destination.replace(path)


def resources(*, enforce: bool = True) -> dict[str, int]:
    result = {
        "memory_available_bytes": psutil.virtual_memory().available,
        "disk_free_bytes": shutil.disk_usage(ROOT).free,
    }
    if enforce and result["memory_available_bytes"] < MIN_MEMORY:
        raise PreviewError("Memoria insuficiente: libere al menos 1 GiB antes de continuar.")
    if enforce and result["disk_free_bytes"] < MIN_DISK:
        raise PreviewError("Espacio insuficiente: se requieren al menos 3 GiB libres.")
    return result


def inventory(directory: Path) -> dict[str, str]:
    result = {}
    for path in sorted(directory.rglob("*")):
        if path.is_symlink() or not path.resolve().is_relative_to(directory.resolve()):
            raise PreviewError("El directorio privado contiene una ruta no permitida.")
        if path.is_file():
            with path.open("rb") as stream:
                result[path.relative_to(directory).as_posix()] = hashlib.file_digest(
                    stream, "sha256"
                ).hexdigest()
    return result


def validate_reference(value: dict[str, Any], *, check_files: bool = True) -> dict[str, Any]:
    try:
        instance = str(UUID(value["instance_id"]))
        directory = PRIVATE / "instances" / instance
        origin = urlsplit(value["origin"])
        if (
            value["schema_version"] != 1
            or value["instance_id"] != instance
            or not PRIVATE.resolve().is_relative_to(ROOT.resolve())
            or value["state"] != "PREPARED"
            or value["database"] != "f3_demo_preview_" + UUID(instance).hex
            or Path(value["directory"]).resolve() != directory.resolve()
            or not directory.resolve().is_relative_to((PRIVATE / "instances").resolve())
            or Path(value["key_file"]).resolve() != (directory / "key/primary.key").resolve()
            or not Path(value["key_file"]).resolve().is_relative_to(directory.resolve())
            or origin.scheme != "http"
            or origin.hostname != "127.0.0.1"
            or origin.port is None
            or not 1024 <= origin.port <= 65535
            or origin.username
            or origin.password
            or origin.query
            or origin.fragment
            or origin.path not in ("", "/")
            or value["mode"] != "loopback"
        ):
            raise ValueError("Invalid reference")
        UUID(value["institution_id"])
        if check_files:
            if not (directory / "private").is_dir() or not Path(value["key_file"]).is_file():
                raise PreviewError("Faltan archivos privados o la clave de esta instancia.")
            if (
                hashlib.sha256(Path(value["key_file"]).read_bytes()).hexdigest()
                != value["key_sha256"]
            ):
                raise PreviewError("La clave no coincide con la referencia de esta instancia.")
            if not (directory / "browser-document-fixture.json").is_file():
                raise PreviewError("Faltan los datos iniciales privados de esta instancia.")
    except (KeyError, TypeError, ValueError, OSError) as exc:
        raise PreviewError(
            "Referencia Preview inválida; conserve los archivos y revise la guía."
        ) from exc
    return value


def reference(path: Path | None = None) -> dict[str, Any]:
    path = path or ACTIVE
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise PreviewError(
            "No hay una instancia integral preparada. Ejecute prepare explícitamente."
        ) from exc
    if not isinstance(value, dict):
        raise PreviewError("La referencia integral no es válida.")
    return validate_reference(value)


def activate(value: dict[str, Any]) -> None:
    validate_reference(value)
    if ACTIVE.exists():
        write_json(PRIVATE / ("previous-" + identifier() + ".json"), reference())
    write_json(ACTIVE, value, replace=True)


@contextmanager
def operation_lock() -> Iterator[None]:
    private_directory(PRIVATE)
    with (PRIVATE / "operation.lock").open("a+b") as stream:
        if stream.seek(0, os.SEEK_END) == 0:
            stream.write(b"0")
            stream.flush()
        stream.seek(0)
        try:
            if sys.platform == "win32":
                import msvcrt

                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise PreviewError(
                "Hay otra operación Preview en curso; espere a que termine."
            ) from exc
        try:
            yield
        finally:
            stream.seek(0)
            if sys.platform == "win32":
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
