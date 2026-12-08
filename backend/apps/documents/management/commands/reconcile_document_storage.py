import json
from typing import Any

from django.core.management.base import BaseCommand

from apps.documents.files import reconcile
from scripts.evidence import evidence_path


class Command(BaseCommand):
    help = "Inventario de archivos documentales; solo lectura, nunca elimina ni repara."

    def handle(self, *args: Any, **options: Any) -> None:
        result = reconcile()
        path = evidence_path("document-storage-reconciliation.json")
        with path.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, indent=2)
        self.stdout.write(json.dumps({"mode": "DRY_RUN", "deleted": 0, "report": str(path)}))
