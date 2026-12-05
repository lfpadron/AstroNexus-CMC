from typing import Any
from uuid import UUID

from django.core.management.base import BaseCommand, CommandParser

from apps.identity.emergency import recover_administrator


class Command(BaseCommand):
    help = "Recuperación técnica explícita, solo sintética; exige rol de migración y MFA nuevo."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--institution", type=UUID, required=True)
        parser.add_argument("--user", type=UUID, required=True)
        parser.add_argument("--reason", required=True)
        parser.add_argument("--confirm", action="store_true")

    def handle(self, *args: Any, **options: Any) -> None:
        record = recover_administrator(
            options["institution"],
            options["user"],
            reason=options["reason"],
            confirmed=options["confirm"],
        )
        self.stdout.write(
            f"Recuperación sintética registrada. Correlación: {record.correlation_id}. "
            "Consulte el buzón local; restablezca contraseña y MFA."
        )
