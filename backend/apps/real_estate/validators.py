import unicodedata

from django.core.exceptions import ValidationError
from django.db import connection

CODE_LENGTH = 32
NAME_LENGTH = 120
DESCRIPTION_LENGTH = 500


def validate_text(value: object, *, limit: int, required: bool = True) -> str:
    if not isinstance(value, str):
        raise ValidationError("Se requiere texto.", code="invalid_type")
    if any(unicodedata.category(char) in {"Cc", "Cf"} for char in value):
        raise ValidationError("No se admiten caracteres de control.", code="control_character")
    result = value.strip(" ")
    if (required and not result) or len(result) > limit:
        raise ValidationError("Texto vacío o longitud excedida.", code="invalid_length")
    return result


def normalize_code(value: object) -> str:
    text = validate_text(value, limit=CODE_LENGTH)
    # PostgreSQL owns case conversion; avoid Python/DB Unicode casing divergence.
    with connection.cursor() as cursor:
        cursor.execute("SELECT upper(%s)", [text])
        row = cursor.fetchone()
    assert row is not None
    return validate_text(str(row[0]), limit=CODE_LENGTH)
