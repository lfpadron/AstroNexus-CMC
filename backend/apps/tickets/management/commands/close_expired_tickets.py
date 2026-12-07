import json
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.tickets.services import automatic_close


class Command(BaseCommand):
    help = "Cierre acotado de tickets vencidos; no instala tareas programadas."

    def add_arguments(self, parser: CommandParser) -> None:
        modes = parser.add_mutually_exclusive_group(required=True)
        modes.add_argument("--dry-run", action="store_true")
        modes.add_argument("--apply", action="store_true")
        parser.add_argument("--confirm", action="store_true")
        parser.add_argument("--limit", type=int, default=100)
        parser.add_argument("--institution", type=UUID)

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            result = automatic_close(
                apply=options["apply"],
                confirmed=options["confirm"],
                limit=options["limit"],
                institution_id=options["institution"],
            )
        except ValidationError as exc:
            raise CommandError(" ".join(exc.messages)) from exc
        self.stdout.write(json.dumps(result))
