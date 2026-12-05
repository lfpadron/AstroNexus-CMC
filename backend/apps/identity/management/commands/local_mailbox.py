import html
import webbrowser
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.identity.local_files import private_directory, private_write
from apps.identity.mail import read_captured_mail
from apps.identity.models import MailDelivery


class Command(BaseCommand):
    help = "Lista capturas sin contenido; --open abre un mensaje local sin imprimir tokens."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--open", type=UUID, dest="open_id")

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.IDENTITY_LOCAL_MAIL:
            raise CommandError("Disponible únicamente para correo local de desarrollo.")
        if identifier := options["open_id"]:
            value = read_captured_mail(identifier)
            link = html.escape(value["link"], quote=True)
            document = (
                '<!doctype html><html lang="es-MX"><meta charset="utf-8">'
                '<meta name="referrer" content="no-referrer"><title>Correo local de prueba</title>'
                "<h1>Captura local de correo sintético</h1><p>No se envió correo real.</p>"
                f"<p>{html.escape(value['kind'])}</p><p>{html.escape(value['recipient'])}</p>"
                + (
                    f'<p><a href="{link}" rel="noreferrer">Continuar en AstroNexus</a></p>'
                    if link
                    else ""
                )
                + "</html>"
            )
            directory = Path(settings.IDENTITY_PRIVATE_ROOT) / "views"
            private_directory(directory)
            target = directory / f"{uuid4()}.html"
            private_write(target, document.encode("utf-8"))
            webbrowser.open(target.resolve().as_uri())
            self.stdout.write("Mensaje abierto localmente. El enlace no se imprime en consola.")
            return
        for row in MailDelivery.objects.order_by("-created_at")[:30]:
            self.stdout.write(f"{row.id} | {row.created_at.isoformat()} | {row.kind} | {row.state}")
