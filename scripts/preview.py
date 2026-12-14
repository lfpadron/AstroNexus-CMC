"""Local operators' entry point for AstroNexus CMC — Preview 0.1."""

import argparse
import json
import sys
import time

import psycopg

from scripts import preview_data as data
from scripts import preview_lan
from scripts import preview_runtime as runtime
from scripts.preview_state import (
    ACTIVE,
    PRIVATE,
    PreviewError,
    operation_lock,
    reference,
    resources,
    write_json,
)


def stopped() -> None:
    if any(
        runtime.container_state(runtime.PROJECT + suffix) == "running"
        for suffix in ("_backend_1", "_proxy_1")
    ):
        raise PreviewError(
            "Detenga la demostración antes de preparar, restaurar o cambiar de instancia."
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="AstroNexus CMC — Preview 0.1 local y sintética.")
    parser.add_argument(
        "action",
        choices=[
            "start",
            "stop",
            "status",
            "prepare",
            "build",
            "backup",
            "restore",
            "reset",
            "select",
            "lan-enable",
            "lan-disable",
            "tasks",
        ],
    )
    parser.add_argument("--no-open", action="store_true")
    parser.add_argument("--http-test", action="store_true", help="HTTP LAN solo para pruebas.")
    parser.add_argument("--address", help="IPv4 privada local; por omisión usa la ruta principal.")
    parser.add_argument(
        "--confirm", action="store_true", help="Confirmación explícita para reset automatizado."
    )
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--instance")
    parser.add_argument("--backup")
    parser.add_argument("--task", choices=["close-tickets", "publish-documents"])
    parser.add_argument("--apply", action="store_true")
    arguments = parser.parse_args()
    try:
        if arguments.action == "status":
            print(json.dumps(runtime.status(reference()), ensure_ascii=False, indent=2))
            return 0
        with operation_lock():
            if arguments.action.startswith("lan-"):
                stopped()
                if arguments.action == "lan-enable":
                    if not arguments.http_test:
                        raise PreviewError("Para pruebas HTTP indique lan-enable --http-test.")
                    preview_lan.enable(PRIVATE, arguments.address)
                    print("Network: " + preview_lan.origin(PRIVATE, reference()["origin"]))
                    print("HTTP de prueba configurado; se habilitará al encender la demo.")
                else:
                    preview_lan.disable(PRIVATE)
                    print("LAN deshabilitada. Solo 127.0.0.1 al encender la demo.")
            elif arguments.action == "prepare":
                stopped()
                if ACTIVE.exists():
                    raise PreviewError(
                        "Ya existe una instancia activa. Use reset para crear otra "
                        "conservando la anterior."
                    )
                value = data.prepare(port=arguments.port)
                print(f"Instancia preparada: {value['instance_id']} · {value['origin']}")
            elif arguments.action == "build":
                resources()
                runtime.ensure_database()
                runtime.build()
                print("Imágenes locales Preview construidas.")
            elif arguments.action == "restore":
                stopped()
                if not arguments.backup:
                    raise PreviewError("Indique --backup con el identificador del respaldo local.")
                value = data.restore(arguments.backup)
                print(
                    f"Restauración aislada: {value['instance_id']}. "
                    "La referencia activa se conserva."
                )
            elif arguments.action == "select":
                stopped()
                if not arguments.instance:
                    raise PreviewError(
                        "Indique --instance con el UUID de una instancia conservada."
                    )
                value = data.select_instance(arguments.instance)
                print(f"Instancia activa: {value['instance_id']}")
            else:
                value = reference()
                if arguments.action == "tasks":
                    runtime.scheduled_task(
                        value,
                        arguments.task or "",
                        apply=arguments.apply,
                        confirmed=arguments.confirm,
                    )
                    print(
                        "Tarea manual completada para la instancia activa. "
                        "No se instaló un planificador."
                    )
                elif arguments.action == "start":
                    if sys.version_info[:2] != (3, 14):
                        raise PreviewError("Se requiere Python 3.14 mediante el entorno local uv.")
                    runtime.run(["uv", "sync", "--locked"], environment=runtime.environment())
                    print(
                        json.dumps(
                            runtime.start(value, open_browser=not arguments.no_open),
                            ensure_ascii=False,
                            indent=2,
                        )
                    )
                elif arguments.action == "stop":
                    print(json.dumps(runtime.stop(value), ensure_ascii=False, indent=2))
                elif arguments.action == "backup":
                    stopped()
                    target = data.backup(value)
                    print(
                        f"Respaldo local creado: {target.name}. "
                        "Restauración funcional aún no verificada para este respaldo."
                    )
                elif arguments.action == "reset":
                    stopped()
                    print(
                        f"Se conservará la instancia {value['instance_id']} y se creará una nueva."
                    )
                    if (
                        not arguments.confirm
                        and input("Escriba REINICIAR para confirmar: ").strip() != "REINICIAR"
                    ):
                        print("Reinicialización cancelada; referencia conservada.")
                        return 2
                    new = data.prepare(port=arguments.port)
                    print(
                        f"Instancia anterior: {value['instance_id']}\n"
                        f"Instancia nueva: {new['instance_id']}"
                    )
    except PreviewError as exc:
        print(f"BLOCKED: {exc}", file=sys.stderr)
        return 3
    except OSError, ValueError, KeyError, EOFError, RuntimeError, psycopg.Error:
        print(
            "ERROR: No se completó la operación. Se conservan los datos; consulte la guía local.",
            file=sys.stderr,
        )
        return 1
    return 0


def entrypoint() -> int:
    from scripts.evidence import evidence_path

    started = time.monotonic()
    code = 130
    try:
        code = main()
        return code
    finally:
        write_json(
            evidence_path("preview-operation.json"),
            {
                "action": sys.argv[1] if len(sys.argv) > 1 else "help",
                "status": "PASS" if code == 0 else "BLOCKED" if code == 3 else "FAIL",
                "exit_code": code,
                "elapsed_seconds": round(time.monotonic() - started, 3),
                "resources": resources(enforce=False),
                "scope": "Operator command result; not an assertion of full functional validation.",
            },
        )


if __name__ == "__main__":
    raise SystemExit(entrypoint())
