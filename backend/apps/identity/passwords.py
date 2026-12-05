"""DEC-017 policy; credential strings are never normalized or included in errors."""

import re
import string
import unicodedata
from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError


def identity_parts(user: Any) -> set[str]:
    if user is None:
        return set()
    profile = getattr(user, "profile", None)
    names = " ".join(
        str(getattr(source, field, ""))
        for source in [user, profile]
        for field in ["first_name", "last_name"]
    )
    email = str(getattr(user, "email", "")).lower()
    text = unicodedata.normalize("NFKD", names + " " + email.split("@")[0])
    normalized = "".join(char for char in text if not unicodedata.combining(char)).lower()
    pieces = set(re.findall(r"[a-z0-9]+", normalized)) - {"de", "del", "la", "las", "los", "y"}
    if len(email) >= 3:
        pieces.add(email)
    return {part for part in pieces if len(part) >= 3}


class InstitutionPasswordValidator:
    def validate(self, password: str, user: Any = None) -> None:
        errors = []
        if not settings.IDENTITY_PASSWORD_MIN <= len(password) <= settings.IDENTITY_PASSWORD_MAX:
            errors.append("La contraseña debe tener entre 12 y 20 caracteres.")
        allowed = string.ascii_letters + string.digits + string.punctuation
        if any(char not in allowed for char in password):
            errors.append("Use letras inglesas, dígitos y signos ASCII; sin espacios ni controles.")
        if not all(re.search(pattern, password) for pattern in [r"[A-Z]", r"[a-z]", r"[0-9]"]):
            errors.append("Incluya al menos una mayúscula, una minúscula y un dígito.")
        if sum(char in string.punctuation for char in password) > 2:
            errors.append("Se permiten como máximo dos signos especiales; también puede usar cero.")
        lowered = password.lower()
        tracks = [string.ascii_lowercase, string.digits, "qwertyuiop", "asdfghjkl", "zxcvbnm"]
        if any(
            track[index : index + 4] in lowered
            for original in tracks
            for track in [original, original[::-1]]
            for index in range(len(track) - 3)
        ):
            errors.append("No use secuencias de cuatro letras, dígitos o teclas consecutivas.")
        if any(part in lowered for part in identity_parts(user)):
            errors.append(
                "La contraseña no debe contener componentes significativos de su identidad."
            )
        if errors:
            raise ValidationError(errors, code="password_policy")

    def get_help_text(self) -> str:
        return (
            "12 a 20 caracteres; mayúscula A–Z, minúscula a–z y dígito 0–9. "
            "De cero a dos signos ASCII. Sin espacios, secuencias de cuatro caracteres "
            "ni componentes de nombre, apellidos o correo. Evite contraseñas comunes."
        )
