from pathlib import Path
from typing import Any

from cryptography.fernet import Fernet
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.identity.local_files import private_directory, private_write


class Command(BaseCommand):
    help = "Inicializa una clave local separada, sin imprimirla ni reemplazarla."
    requires_system_checks: list[str] = []

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--confirm", action="store_true")

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.IDENTITY_LOCAL_MAIL or not options["confirm"]:
            raise CommandError("Requiere contexto local de desarrollo y --confirm.")
        path = Path(settings.IDENTITY_KEY_FILE)
        if path.exists():
            self.stdout.write("La clave existente se conserva.")
            return
        private_directory(path.parent)
        private_write(path, Fernet.generate_key())
        self.stdout.write("Clave local creada; mantenga su custodia separada de los respaldos.")
