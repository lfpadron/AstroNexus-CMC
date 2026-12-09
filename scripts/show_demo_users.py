"""Display or export private synthetic F3 credentials without database access."""

import argparse
import csv
import io
import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]

# Initial roles from tests/identity_demo.py, ticket_demo.py and document_demo.py.
# These describe the prepared scenarios, never current authorization decisions.
DEMO_ROLES = {
    "admin": ("SYSTEM_ADMIN",),
    "doctor": ("DOCTOR",),
    "owner": ("OWNER",),
    "staff": ("SERVICE_STAFF",),
    "manager": ("AREA_MANAGER", "DOCUMENT_EDITOR"),
    "committee": ("COMMITTEE_MEMBER",),
    "publisher": ("PUBLISHER",),
    "multiple": ("DOCTOR", "OWNER"),
    "suspended": ("OWNER",),
    "admin2": ("SYSTEM_ADMIN",),
    "admin3": ("SYSTEM_ADMIN",),
    "reserve": ("SYSTEM_ADMIN",),
    "activation": ("OWNER",),
    "outsider": ("OWNER",),
    "coordinator": ("TICKET_COORDINATOR", "DOCUMENT_CUSTODIAN"),
    "supervisor": ("TICKET_SUPERVISOR", "DOCUMENT_APPROVER", "DOCUMENT_SUPERVISOR"),
    "receiver": ("AREA_MANAGER",),
}
DEMO_NOTES = {
    "suspended": "Preparada como suspendida: caso de acceso denegado.",
    "activation": (
        "Caso de activación: requiere enlace de invitación; puede haber vencido o sido usado. "
        "La contraseña mostrada es la propuesta para activar la cuenta."
    ),
    "outsider": "Pertenece a otra institución; no habilita acceso a la principal.",
    "reserve": "Suplente: requiere periodo de habilitación vigente y MFA.",
}


def load_users(root: Path) -> dict[str, dict[str, Any]]:
    integrated = root / ".cache/preview/active.json"
    if integrated.exists():
        sys.path.insert(0, str(root))
        from scripts.preview_state import reference as preview_reference

        reference = preview_reference(integrated)
        directory = Path(reference["directory"])
    else:
        reference = json.loads((root / ".cache/f3-active-demo.json").read_text(encoding="utf-8"))
        directory = Path(reference["directory"]).resolve()
        if not reference["database"].startswith("f3_demo_") or not directory.is_relative_to(
            (root / ".cache/document-demo").resolve()
        ):
            raise ValueError("Expected the private synthetic F3 fixture")
    fixture = json.loads((directory / "browser-document-fixture.json").read_text(encoding="utf-8"))
    users = fixture["users"]
    if not isinstance(users, dict) or not users:
        raise ValueError("Missing synthetic users")
    for label, user in users.items():
        if not isinstance(user, dict) or (
            label not in DEMO_ROLES and not user.get("initial_roles")
        ):
            raise ValueError("Unknown synthetic scenario")
        for field in ("email", "password"):
            value = user.get(field)
            if not isinstance(value, str) or not value.isprintable() or not value:
                raise ValueError("Invalid synthetic credential")
        if not user["email"].endswith("@example.test"):
            raise ValueError("Expected a synthetic email")
        if integrated.exists():
            user["preview_instance"] = reference["instance_id"]
            user["preview_origin"] = reference["origin"]
    return users


def user_rows(users: dict[str, dict[str, Any]]) -> list[tuple[str, ...]]:
    sys.path.insert(0, str(ROOT / "backend"))
    from apps.identity.policy import ROLE_LABELS

    rows: list[tuple[str, ...]] = []
    for label, user in users.items():
        codes = user.get("initial_roles", DEMO_ROLES.get(label, ()))
        roles = ", ".join(ROLE_LABELS[code] for code in codes)
        mfa = (
            "Sí: código TOTP del autenticador, 6 dígitos, cambia cada 30 segundos"
            if user.get("secret")
            else "No configurado"
        )
        note = DEMO_NOTES.get(label, "")
        if "SYSTEM_ADMIN" in codes and label != "reserve":
            note = "Requiere habilitación vigente; revisar vacaciones y suplencia."
        rows.append((label, user["email"], user["password"], roles, mfa, note))
    return rows


def csv_delimiter() -> str:
    """Match Excel's Windows list separator while keeping a regular CSV header."""
    if os.name == "nt":
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\International") as key:
                value, _ = winreg.QueryValueEx(key, "sList")
                if isinstance(value, str) and value in (",", ";"):
                    return value
        except OSError:
            pass
    return ","


def export_users(users: dict[str, dict[str, Any]], root: Path = ROOT) -> Path:
    rows = user_rows(users)
    integrated = any(user.get("preview_instance") for user in users.values())
    headers: tuple[str, ...] = (
        "Usuario demo",
        "Correo",
        "Contraseña inicial" if integrated else "Contraseña",
        "Roles iniciales",
        "MFA / token",
        "Notas",
    )
    if integrated:
        headers += ("Instancia Preview", "Escenario", "Vigencia")
        rows = [
            row
            + (
                users[row[0]]["preview_instance"],
                users[row[0]].get("scenario", ""),
                users[row[0]].get("validity_note", ""),
            )
            for row in rows
        ]
    # Reject spreadsheet formulas without changing a password's literal value.
    if any(value.lstrip().startswith(("=", "+", "-", "@")) for row in rows for value in row):
        raise ValueError("A field cannot be exported as literal CSV text")
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, delimiter=csv_delimiter(), quoting=csv.QUOTE_ALL)
    writer.writerow(headers)
    writer.writerows(rows)

    from apps.identity.local_files import private_directory, private_write

    directory = root / ".cache/demo-credentials"
    private_directory(directory)
    filename = datetime.now(UTC).strftime("demo-users-%Y%m%dT%H%M%SZ-") + uuid4().hex[:8] + ".csv"
    destination = directory / filename
    private_write(destination, buffer.getvalue().encode("utf-8-sig"))
    return destination


def display_users(users: dict[str, dict[str, Any]]) -> None:
    first = next(iter(users.values()))
    print(
        "AstroNexus CMC — "
        + (
            "Preview 0.1 · " + first["preview_instance"]
            if first.get("preview_instance")
            else "usuarios demo F3"
        )
    )
    print(
        "Portal de esta demo: "
        + first.get("preview_origin", "http://127.0.0.1:8001")
        + "/portal/login/"
    )
    print(
        "Datos y roles de la preparación: los cambios posteriores en el portal no se reflejan aquí."
    )
    print("No requiere iniciar Podman ni el servidor para consultar esta lista.\n")
    for label, email, password, roles, mfa, note in user_rows(users):
        line = f"{label} | Correo: {email} | Contraseña: {password} | Roles: {roles} | MFA: {mfa}"
        print(f"{line} | Nota: {note}" if note else line)
    print(f"\nTotal: {len(users)} cuentas sintéticas con credenciales guardadas.")
    print("MFA: código temporal de 6 dígitos, cambia cada 30 segundos; no es la contraseña.")
    print("La semilla del autenticador está en el campo secret del archivo privado de la demo.")
    print("Las operaciones sensibles también pueden pedir confirmar la contraseña.")
    print("El administrador técnico no recibe por su rol permisos de tickets ni documentos.")
    print("Las vigencias, suspensiones y permisos efectivos se verifican en el portal.")
    print(
        "Este comando solo muestra información en pantalla; no genera archivos ni cambia cuentas."
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Consultar las cuentas de la demo privada activa.")
    parser.add_argument("--csv", action="store_true", help="Crear un CSV privado para Excel.")
    arguments = parser.parse_args()
    try:
        users = load_users(ROOT)
    except OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError:
        print(
            "ERROR: No se pudo leer la demo privada. Revisa .cache/preview/active.json "
            "y su fixture privado. Consulta docs/71-preview-local-operations.md.",
            file=sys.stderr,
        )
        return 1
    if arguments.csv:
        try:
            destination = export_users(users)
        except OSError, ValueError, subprocess.SubprocessError:
            print("ERROR: No se pudo generar el CSV privado de la demo.", file=sys.stderr)
            return 1
        first = next(iter(users.values()))
        if first.get("preview_instance"):
            print(f"Instancia integral: {first['preview_instance']} · {first['preview_origin']}")
        print(f"CSV generado: {destination}")
        print(f"{len(users)} cuentas en columnas, listo para abrir en Excel.")
        print("Se guarda en .cache/demo-credentials, excluido de Git, sin reemplazar archivos.")
        print("Contiene contraseñas demo; conserva este archivo para tus pruebas locales.")
        print("Roles y credenciales de la preparación; no refleja cambios posteriores del portal.")
        return 0
    display_users(users)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
