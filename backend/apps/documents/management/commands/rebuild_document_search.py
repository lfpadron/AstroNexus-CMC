"""Explicit bounded rebuild from immutable, validated sources. No persistent job."""

import json
from typing import Any
from uuid import UUID, uuid4

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.documents import audiences, files, search
from apps.documents.audit import event
from apps.documents.models import DocumentVersion
from apps.file_security.scanner import observation_from_record, require_clean
from apps.identity.authorization import AccessContext, identity_transaction
from scripts.evidence import evidence_path


class Command(BaseCommand):
    help = "Reconstruye el índice con facultad vigente; escribe únicamente con --apply --confirm."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--institution", type=UUID, required=True)
        parser.add_argument("--actor", type=UUID, required=True)
        parser.add_argument("--document-version", type=UUID)
        parser.add_argument("--limit", type=int, default=100)
        parser.add_argument("--apply", action="store_true")
        parser.add_argument("--confirm", action="store_true")

    def handle(self, *args: Any, **options: Any) -> None:
        if not 1 <= options["limit"] <= 500 or options["apply"] and not options["confirm"]:
            raise CommandError("Indique límite de 1 a 500; la aplicación requiere --confirm.")
        context = AccessContext(
            options["actor"], options["institution"], UUID(int=0), channel="system"
        )
        rows = []
        try:
            scope = audiences.live_scope(
                context.actor_id, context.institution_id, "document.manage_categories"
            )
            if not scope.unrestricted:
                raise PermissionDenied
            versions = DocumentVersion.objects.filter(
                institution_id=context.institution_id
            ).order_by("id")
            if options["document_version"]:
                versions = versions.filter(id=options["document_version"])
            for version in versions[: options["limit"]]:
                for link in version.files.select_related("file__scan"):
                    require_clean(
                        observation_from_record(files.latest_scan(link.file)),
                        files.read_payload(link.file),
                    )
                with identity_transaction(
                    user_ids=[context.actor_id], institution_ids=[context.institution_id]
                ):
                    current = audiences.live_scope(
                        context.actor_id, context.institution_id, "document.manage_categories"
                    )
                    if not current.unrestricted:
                        raise PermissionDenied
                    for link in version.files.select_related("file__scan"):
                        require_clean(
                            observation_from_record(files.latest_scan(link.file)),
                            files.read_payload(link.file),
                        )
                    if options["apply"]:
                        projection = search.rebuild_version(version)
                        event(
                            context,
                            "search_rebuilt",
                            version,
                            metadata={"file_hash": projection.source_hash},
                        )
                    rows.append(
                        {
                            "version_id": str(version.id),
                            "status": "PASS",
                            "applied": options["apply"],
                        }
                    )
        except (PermissionDenied, ValidationError) as exc:
            raise CommandError(
                "Reconstrucción bloqueada por facultades, integridad o escaneo."
            ) from exc
        report = evidence_path(f"commands/{uuid4().hex}/document-search-rebuild.json")
        with report.open("x", encoding="utf-8") as stream:
            stream.write(
                json.dumps(
                    {"mode": "APPLY" if options["apply"] else "DRY_RUN", "results": rows}, indent=2
                ),
            )
        self.stdout.write(json.dumps({"checked": len(rows), "report": str(report)}))
