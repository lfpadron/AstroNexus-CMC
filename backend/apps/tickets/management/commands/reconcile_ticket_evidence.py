import json
from typing import Any

from django.core.management.base import BaseCommand, CommandParser

from apps.tickets.attachments import reconcile


class Command(BaseCommand):
    help = "Inventario de evidencias privadas y huérfanos; conserva todos los archivos."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--dry-run", action="store_true", required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        self.stdout.write(json.dumps(reconcile(), ensure_ascii=False))
