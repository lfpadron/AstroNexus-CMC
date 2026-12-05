"""Maintained authenticated encryption; keys are never stored in the database."""

import hashlib
from pathlib import Path

from cryptography.fernet import Fernet, MultiFernet
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


def cipher() -> MultiFernet:
    material = settings.IDENTITY_ENCRYPTION_KEYS
    if not material and settings.IDENTITY_LOCAL_MAIL:
        path = Path(settings.IDENTITY_KEY_FILE)
        if path.is_file():
            material = path.read_text(encoding="ascii").strip()
    if not material:
        raise ImproperlyConfigured(
            "Falta la clave independiente de identidad; ejecute init_identity_key."
        )
    try:
        return MultiFernet([Fernet(key.strip().encode("ascii")) for key in material.split(",")])
    except (ValueError, UnicodeError) as exc:
        raise ImproperlyConfigured(
            "La configuración de cifrado de identidad no es válida."
        ) from exc


def encrypt(value: str) -> str:
    return cipher().encrypt(value.encode("utf-8")).decode("ascii")


def decrypt(value: str) -> str:
    return cipher().decrypt(value.encode("ascii")).decode("utf-8")


def token_digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
