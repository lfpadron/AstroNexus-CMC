"""Content validation using the shared local antimalware boundary for new files."""

import hashlib
import io
import struct
import warnings
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from pathlib import PurePath
from typing import Any, Protocol

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import connection
from PIL import Image, UnidentifiedImageError
from pypdf import PdfReader, PdfWriter
from pypdf.errors import PyPdfError
from pypdf.generic import ArrayObject, DictionaryObject, IndirectObject

from apps.file_security.scanner import ScanObservation, Verdict, scan_bytes

MAX_FILE = 10 * 1024 * 1024
MAX_FILES = 5
MAX_PIXELS = 20_000_000
FORMATS = {
    "JPEG": ("image/jpeg", {".jpg", ".jpeg"}),
    "PNG": ("image/png", {".png"}),
    "WEBP": ("image/webp", {".webp"}),
}
UNSAFE_PDF = {
    "/JavaScript",
    "/JS",
    "/OpenAction",
    "/AA",
    "/Launch",
    "/EmbeddedFiles",
    "/EF",
    "/RichMedia",
    "/XFA",
    "/AcroForm",
    "/SubmitForm",
    "/ImportData",
    "/URI",
    "/GoToR",
    "/GoToE",
    "/Sound",
    "/Movie",
    "/3D",
    "/Filespec",
    "/Collection",
    "/ObjStm",
    "/F",
}


class ScanVerdict(Enum):
    CLEAN = "CLEAN"
    INFECTED = "INFECTED"
    UNAVAILABLE = "UNAVAILABLE"


class MalwareScanner(Protocol):
    def scan(self, content: bytes, media_type: str) -> ScanVerdict: ...


class LocalScanner:
    def __init__(self) -> None:
        self.observations: list[ScanObservation] = []
        self.observer: Callable[[ScanObservation], None] | None = None

    def scan(self, content: bytes, media_type: str) -> ScanVerdict:
        result = scan_bytes(content)
        self.observations.append(result)
        if self.observer:
            self.observer(result)
        if result.result == Verdict.CLEAN:
            return ScanVerdict.CLEAN
        if result.result == Verdict.INFECTED:
            return ScanVerdict.INFECTED
        return ScanVerdict.UNAVAILABLE


def scanner() -> MalwareScanner | None:
    return LocalScanner() if settings.FILE_SCAN_TRANSPORT in {"tcp", "exec"} else None


@dataclass(frozen=True)
class ValidatedFile:
    name: str
    media_type: str
    original: bytes
    sanitized: bytes
    original_hash: str
    sanitized_hash: str
    validation_state: str
    scans: tuple[ScanObservation, ...] = ()


def image_bytes(content: bytes) -> tuple[str, bytes]:
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        with Image.open(io.BytesIO(content)) as original:
            kind = original.format or ""
            if (
                kind not in FORMATS
                or original.width * original.height > MAX_PIXELS
                or getattr(original, "n_frames", 1) != 1
            ):
                raise ValidationError("La imagen excede los límites o contiene animación.")
            original.verify()
        if kind == "JPEG" and (
            not content.startswith(b"\xff\xd8") or not content.endswith(b"\xff\xd9")
        ):
            raise ValidationError("La imagen contiene datos adicionales o está incompleta.")
        if kind == "PNG":
            cursor = 8
            while cursor + 12 <= len(content):
                size = struct.unpack(">I", content[cursor : cursor + 4])[0]
                chunk = content[cursor + 4 : cursor + 8]
                cursor += 12 + size
                if chunk == b"IEND":
                    break
            if cursor != len(content) or chunk != b"IEND":
                raise ValidationError("La imagen contiene datos adicionales o está incompleta.")
        if kind == "WEBP" and (
            content[:4] != b"RIFF" or struct.unpack("<I", content[4:8])[0] + 8 != len(content)
        ):
            raise ValidationError("La imagen contiene datos adicionales o está incompleta.")
        with Image.open(io.BytesIO(content)) as original:
            original.load()
            # New image copies only pixels: EXIF, location, comments and profiles are excluded.
            converted = original.convert("RGB")
            clean = Image.new("RGB", converted.size)
            clean.paste(converted)
            output = io.BytesIO()
            clean.save(output, format=kind)
        return FORMATS[kind][0], output.getvalue()


def pdf_bytes(content: bytes) -> bytes:
    if (
        not content.startswith(b"%PDF-")
        or not content.rstrip().endswith(b"%%EOF")
        or content.count(b"%%EOF") != 1
    ):
        raise ValidationError(
            "El PDF está incompleto, tiene revisiones o contiene datos adicionales."
        )
    reader = PdfReader(io.BytesIO(content), strict=True)
    if reader.is_encrypted:
        raise ValidationError("No se admiten PDF cifrados.")
    if not 1 <= len(reader.pages) <= 50:
        raise ValidationError("El PDF debe tener entre 1 y 50 páginas.")
    visited: set[tuple[int, int]] = set()
    nodes = 0

    def inspect(value: Any, depth: int = 0) -> None:
        nonlocal nodes
        nodes += 1
        if nodes > 50000 or depth > 50:
            raise ValidationError("La estructura del PDF excede el límite seguro.")
        if isinstance(value, IndirectObject):
            key = (value.idnum, value.generation)
            if key in visited:
                return
            visited.add(key)
            inspect(value.get_object(), depth + 1)
        elif isinstance(value, DictionaryObject):
            if UNSAFE_PDF.intersection(value.keys()):
                raise ValidationError(
                    "El PDF contiene acciones, formularios o archivos incrustados."
                )
            for child in value.values():
                inspect(child, depth + 1)
        elif isinstance(value, ArrayObject):
            for child in value:
                inspect(child, depth + 1)
        elif isinstance(value, str) and value in UNSAFE_PDF:
            raise ValidationError("El PDF contiene funciones activas no permitidas.")

    inspect(reader.trailer)
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page, excluded_keys=("/Annots", "/Metadata", "/PieceInfo", "/Thumb", "/B"))
    writer.add_metadata({})
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def validate_file(
    name: str,
    content: bytes,
    claimed_type: str = "",
    *,
    observer: Callable[[ScanObservation], None] | None = None,
) -> ValidatedFile:
    if not content or len(content) > MAX_FILE:
        raise ValidationError("Cada archivo debe pesar como máximo 10 MiB y contener datos.")
    if (
        not name
        or len(name) > 150
        or any(c in name for c in "/\\\x00\r\n")
        or any(ord(c) < 32 for c in name)
    ):
        raise ValidationError(
            "Use un nombre de archivo sencillo, sin rutas ni caracteres de control."
        )
    suffix = PurePath(name).suffix.lower()
    digest = hashlib.sha256(content).hexdigest()
    configured = scanner()
    if observer and configured is None:
        configured = LocalScanner()
    if isinstance(configured, LocalScanner):
        configured.observer = observer
    verdict = configured.scan(content, claimed_type) if configured else ScanVerdict.UNAVAILABLE
    state = "SCANNED"
    if verdict is not ScanVerdict.CLEAN:
        synthetic = (
            verdict is ScanVerdict.UNAVAILABLE
            and settings.TICKETS_SYNTHETIC_UPLOADS
            and str(connection.settings_dict["NAME"]).startswith(
                ("f2_demo_", "test_f2_", "f3_demo_", "test_f3_")
            )
            and digest in settings.TICKETS_SYNTHETIC_HASHES
        )
        if not synthetic:
            raise ValidationError(
                "Carga bloqueada: no hay verificación antimalware efectiva. "
                "La demostración solo admite archivos sintéticos controlados."
            )
        state = "SYNTHETIC_ONLY"
    try:
        if content.startswith(b"%PDF-"):
            media_type, sanitized = "application/pdf", pdf_bytes(content)
            extensions = {".pdf"}
        else:
            media_type, sanitized = image_bytes(content)
            extensions = next(v[1] for v in FORMATS.values() if v[0] == media_type)
    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        struct.error,
        PyPdfError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ) as exc:
        raise ValidationError("El archivo no tiene una estructura válida de imagen o PDF.") from exc
    if (
        suffix not in extensions
        or claimed_type
        and claimed_type.lower() not in {media_type, "application/octet-stream"}
    ):
        raise ValidationError("La extensión, el tipo declarado y el contenido no coinciden.")
    if len(sanitized) > MAX_FILE:
        raise ValidationError("La versión saneada supera 10 MiB.")
    if (
        state == "SCANNED"
        and configured
        and configured.scan(sanitized, media_type) is not ScanVerdict.CLEAN
    ):
        raise ValidationError("La versión derivada no tiene verificación antimalware efectiva.")
    return ValidatedFile(
        name,
        media_type,
        content,
        sanitized,
        digest,
        hashlib.sha256(sanitized).hexdigest(),
        state,
        tuple(configured.observations) if isinstance(configured, LocalScanner) else (),
    )
