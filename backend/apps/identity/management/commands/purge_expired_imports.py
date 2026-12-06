"""Confined cleanup of expired upload payloads; receipts and reports are retained."""

from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import transaction
from django.utils import timezone

from apps.identity.models import ImportReview


class Command(BaseCommand):
    help = "Enumera cargas Excel vencidas; --apply --confirm elimina solo su archivo privado UUID."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--apply", action="store_true")
        parser.add_argument("--confirm", action="store_true")

    def handle(self, *args: Any, **options: Any) -> None:
        if options["apply"] and not options["confirm"]:
            raise CommandError("La eliminación de cargas vencidas requiere --apply --confirm.")
        directory = Path(settings.IDENTITY_PRIVATE_ROOT) / "imports"
        if directory.is_symlink():
            raise CommandError("El directorio de cargas no puede ser un enlace simbólico.")
        root = directory.resolve()
        identifiers = list(
            ImportReview.objects.filter(
                expires_at__lte=timezone.now(), purged_at__isnull=True
            ).values_list("id", flat=True)
        )
        count = 0
        for identifier in identifiers:
            with transaction.atomic():
                review = ImportReview.objects.select_for_update().get(id=identifier)
                if review.purged_at or review.expires_at > timezone.now():
                    continue
                path = directory / f"{review.id}.enc"
                if path.is_symlink() or path.resolve().parent != root:
                    raise CommandError("La carga no está confinada a su directorio privado.")
                if options["apply"]:
                    path.unlink(missing_ok=True)
                    review.purged_at = timezone.now()
                    review.save(update_fields=["purged_at", "updated_at"])
                count += 1
        mode = "Eliminadas" if options["apply"] else "Elegibles (dry-run; sin cambios)"
        self.stdout.write(f"{mode}: {count}. Se conservan recibos, auditoría y evidencias.")
