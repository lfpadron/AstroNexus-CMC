"""Local CLI adapter; services and API permissions remain independent."""

import json
import os
from pathlib import Path
from typing import Any
from uuid import UUID

from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import DatabaseError

from .bootstrap import bootstrap
from .excel import apply_import, dry_run, export_offices, save_report, write_template
from .models import MODEL_TYPES, Building, Entity, Floor, Institution, Office
from .queries import catalog_summary, hierarchy
from .services import (
    LocalContext,
    create_entity,
    move_office,
    rename_office,
    set_status,
    update_entity,
)


class CatalogCommand(BaseCommand):
    operation = ""
    help = "Administración inmobiliaria local F1.1; requiere revisión y confirmación explícitas."

    def add_arguments(self, parser: CommandParser) -> None:
        operation = self.operation
        parser.add_argument("--confirm", action="store_true")
        if operation == "bootstrap_cmc_catalog":
            parser.add_argument("--dry-run", action="store_true")
        if operation in {"import_offices", "export_offices", "office_template", "list_real_estate"}:
            parser.add_argument(
                "--building", type=UUID, required=operation in {"import_offices", "office_template"}
            )
        if operation in {"export_offices", "list_real_estate"}:
            for name in ["institution", "campus", "floor"]:
                parser.add_argument(f"--{name}", type=UUID)
            parser.add_argument("--is-active", choices=["true", "false"])
            parser.add_argument("--is-effectively-active", choices=["true", "false"])
        if operation == "import_offices":
            parser.add_argument("--file", type=Path, required=True)
            modes = parser.add_mutually_exclusive_group(required=True)
            modes.add_argument("--dry-run", action="store_true")
            modes.add_argument("--apply", action="store_true")
            parser.add_argument("--plan", type=Path)
            parser.add_argument("--report", type=Path, required=True)
            parser.add_argument("--clear-blank-description", action="store_true")
        if operation in {"export_offices", "office_template"}:
            parser.add_argument("--output", type=Path, required=True)
            if operation == "export_offices":
                parser.add_argument("--compatible", action="store_true")
        if operation in {
            "rename_office",
            "move_office",
            "set_real_estate_status",
            "update_real_estate",
        }:
            parser.add_argument("--id", type=UUID, required=True)
        if operation in {"set_real_estate_status", "create_real_estate", "update_real_estate"}:
            parser.add_argument("--kind", choices=sorted(MODEL_TYPES), required=True)
        if operation == "rename_office":
            parser.add_argument("--identifier", required=True)
        if operation == "move_office":
            parser.add_argument("--floor", type=UUID, required=True)
        if operation == "set_real_estate_status":
            parser.add_argument("--active", choices=["true", "false"], required=True)
        if operation in {"create_real_estate", "update_real_estate"}:
            for name in ["code", "name", "description", "address"]:
                parser.add_argument(f"--{name}")
            parser.add_argument("--sort-order", type=int)
            if operation == "create_real_estate":
                parser.add_argument("--parent", type=UUID)
                parser.add_argument("--identifier")

    def handle(self, *args: Any, **options: Any) -> None:
        if os.environ.get("DJANGO_SETTINGS_MODULE") not in {
            "config.settings.development",
            "config.settings.test",
        }:
            raise CommandError(
                "Este comando requiere contexto local de desarrollo/pruebas y rol operativo."
            )
        try:
            result = self.execute_operation(options)
        except (
            ValidationError,
            DatabaseError,
            ValueError,
            OSError,
            KeyError,
            TypeError,
            ObjectDoesNotExist,
        ) as exc:
            # Never serialize driver errors, document contents or supplied credentials.
            message = (
                "; ".join(exc.messages)
                if isinstance(exc, ValidationError)
                else "Operación incompleta; revise contexto, permisos y parámetros."
            )
            raise CommandError(message) from None
        self.stdout.write(json.dumps(result, ensure_ascii=False, default=str))

    def execute_operation(self, options: dict[str, Any]) -> dict[str, Any]:
        operation = self.operation
        mutates = (
            operation
            in {
                "rename_office",
                "move_office",
                "set_real_estate_status",
                "create_real_estate",
                "update_real_estate",
            }
            or operation == "import_offices"
            and options["apply"]
            or operation == "bootstrap_cmc_catalog"
            and not options["dry_run"]
        )
        if mutates and not options["confirm"]:
            raise CommandError("Falta --confirm; revise primero el contexto y los UUID.")
        context = LocalContext()
        entity: Entity
        filters = {
            key: str(options[key])
            for key in [
                "institution",
                "campus",
                "building",
                "floor",
                "is_active",
                "is_effectively_active",
            ]
            if options.get(key) is not None
        }
        if operation == "bootstrap_cmc_catalog":
            return bootstrap(apply=not options["dry_run"])
        if operation == "list_real_estate":
            if options["institution"]:
                return {"hierarchy": hierarchy(options["institution"])}
            if options["building"]:
                return catalog_summary(options["building"])
            return {
                "institutions": list(Institution.objects.values("id", "code", "name", "is_active"))
            }
        if operation == "import_offices":
            building = Building.objects.get(id=options["building"])
            if options["apply"]:
                if not options["plan"]:
                    raise CommandError("--apply requiere --plan revisado.")
                if options["plan"].stat().st_size > 10 * 1024 * 1024:
                    raise CommandError("El plan excede el límite.")
                reviewed = json.loads(options["plan"].read_text(encoding="utf-8"))
                result = apply_import(
                    building,
                    options["file"],
                    reviewed,
                    clear_blank=options["clear_blank_description"],
                )
            else:
                result = dry_run(
                    building, options["file"], clear_blank=options["clear_blank_description"]
                )
            save_report(result, options["report"])
            return {key: result[key] for key in ["applicable", "counts", "plan_hash"]}
        if operation == "export_offices":
            return {
                "exported": export_offices(
                    options["output"], filters=filters, compatible=options["compatible"]
                )
            }
        if operation == "office_template":
            building = Building.objects.get(id=options["building"])
            write_template(options["output"], list(building.floors.values_list("code", "name")))
            return {"format": "astronexus-offices/1", "empty": True}
        if operation == "rename_office":
            entity = rename_office(
                Office.objects.get(id=options["id"]), options["identifier"], context=context
            )
        elif operation == "move_office":
            entity = move_office(
                Office.objects.get(id=options["id"]),
                Floor.objects.get(id=options["floor"]),
                context=context,
            )
        elif operation == "set_real_estate_status":
            entity = set_status(
                MODEL_TYPES[options["kind"]].objects.get(id=options["id"]),
                options["active"] == "true",
                context=context,
            )
        else:
            values = {
                key: options[key]
                for key in ["code", "name", "description", "address", "sort_order", "identifier"]
                if options.get(key) is not None
            }
            if operation == "update_real_estate":
                entity = update_entity(
                    MODEL_TYPES[options["kind"]].objects.get(id=options["id"]),
                    context=context,
                    **values,
                )
            else:
                parent_type = {
                    "campus": "institution",
                    "building": "campus",
                    "floor": "building",
                    "office": "floor",
                }.get(options["kind"])
                parent = (
                    MODEL_TYPES[parent_type].objects.get(id=options["parent"])
                    if parent_type
                    else None
                )
                entity = create_entity(options["kind"], context=context, parent=parent, **values)
        return {
            "id": str(entity.id),
            "kind": entity._meta.model_name,
            "correlation_id": str(context.correlation_id),
        }
