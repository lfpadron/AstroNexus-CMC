import json
from typing import Any

from django.core.management.base import BaseCommand, CommandParser

from apps.documents.scheduled import publish_due
from scripts.evidence import evidence_path


class Command(BaseCommand):
    help = "Revisa publicaciones programadas; aplica únicamente con --apply --confirm."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--apply", action="store_true")
        parser.add_argument("--confirm", action="store_true")
        parser.add_argument("--limit", type=int, default=100)

    def handle(self, *args: Any, **options: Any) -> None:
        rows = publish_due(
            apply=options["apply"], confirmed=options["confirm"], limit=options["limit"]
        )
        path = evidence_path("scheduled-documents.json")
        with path.open("x", encoding="utf-8") as stream:
            json.dump(
                {
                    "mode": "APPLY" if options["apply"] else "DRY_RUN",
                    "results": rows,
                    "persistent_schedule": False,
                },
                stream,
                ensure_ascii=False,
                indent=2,
            )
        self.stdout.write(
            json.dumps(
                {
                    "checked": len(rows),
                    "published": sum(row["applied"] for row in rows),
                    "report": str(path),
                }
            )
        )
