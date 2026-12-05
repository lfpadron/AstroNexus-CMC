from typing import Any
from uuid import UUID

from django.core.management.base import BaseCommand, CommandParser

from apps.identity.provisioning import bootstrap_administrator


class Command(BaseCommand):
    help = "Invita al primer administrador sintético; no establece credenciales ni omite MFA."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--institution", type=UUID, required=True)
        parser.add_argument("--email", required=True)
        parser.add_argument("--confirm", action="store_true")
        parser.add_argument("--resend", action="store_true")

    def handle(self, *args: Any, **options: Any) -> None:
        invitation = bootstrap_administrator(
            options["institution"],
            options["email"],
            confirmed=options["confirm"],
            resend=options["resend"],
        )
        self.stdout.write(
            f"Invitación {invitation.id}. Consulte el buzón local; complete activación y MFA."
        )
