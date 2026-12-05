"""Post-commit encrypted local capture, never SMTP or console email."""

import json
import subprocess
from pathlib import Path
from uuid import UUID

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.utils import timezone

from .crypto import decrypt, encrypt, token_digest
from .local_files import private_directory, private_write
from .models import MailDelivery


def development_recipient(email: str) -> str:
    value = email.strip().lower()
    validate_email(value)
    domain = value.rpartition("@")[2]
    if not settings.IDENTITY_LOCAL_MAIL or not (
        domain.endswith((".test", ".invalid", ".example"))
        or domain in {"example.com", "example.org", "example.net"}
    ):
        raise ValidationError(
            "En esta fase solo se admiten correos sintéticos de prueba y captura local."
        )
    return value


def capture_after_commit(kind: str, recipient: str, *, link: str = "") -> MailDelivery:
    recipient = development_recipient(recipient)
    delivery = MailDelivery.objects.create(kind=kind, recipient_digest=token_digest(recipient))
    payload = json.dumps({"kind": kind, "recipient": recipient, "link": link}, ensure_ascii=False)

    def capture() -> None:
        try:
            directory = Path(settings.IDENTITY_PRIVATE_ROOT) / "mail"
            private_directory(directory)
            private_write(directory / f"{delivery.id}.enc", encrypt(payload).encode("ascii"))
        except OSError, ValueError, ImproperlyConfigured, subprocess.SubprocessError:
            MailDelivery.objects.filter(id=delivery.id).update(state="FAILED")
        else:
            MailDelivery.objects.filter(id=delivery.id).update(
                state="CAPTURED", delivered_at=timezone.now()
            )

    transaction.on_commit(capture)
    return delivery


def read_captured_mail(identifier: UUID) -> dict[str, str]:
    if not settings.IDENTITY_LOCAL_MAIL:
        raise ValidationError("El buzón local no está habilitado.")
    path = Path(settings.IDENTITY_PRIVATE_ROOT) / "mail" / f"{identifier}.enc"
    value: dict[str, str] = json.loads(decrypt(path.read_text(encoding="ascii")))
    return value
