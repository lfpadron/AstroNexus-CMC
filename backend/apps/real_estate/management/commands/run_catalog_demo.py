from typing import Any

from django.conf import settings
from django.contrib.staticfiles.handlers import StaticFilesHandler
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.core.servers.basehttp import run
from django.core.wsgi import get_wsgi_application


class Command(BaseCommand):
    help = "Demostración sintética local; no requiere conexión a PostgreSQL."
    requires_system_checks: list[str] = []

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--port", type=int, default=8000)

    def handle(self, *args: Any, **options: Any) -> None:
        if not getattr(settings, "CATALOG_DEMO_ENABLED", False):
            raise CommandError("La demostración no está habilitada en este contexto.")
        if not 1024 <= options["port"] <= 65535:
            raise CommandError("El puerto local debe estar entre 1024 y 65535.")
        self.stdout.write(
            f"Demostración sintética: http://127.0.0.1:{options['port']}/demo/real-estate/"
        )
        # The regular Django runserver always checks the migration database first.
        # This local WSGI adapter has no migration preflight; it does not alter URLs,
        # authentication, permissions, database settings or operational services.
        run(
            "127.0.0.1", options["port"], StaticFilesHandler(get_wsgi_application()), threading=True
        )
