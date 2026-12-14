"""Project-local Compose and bounded readiness checks for the integrated Preview."""

import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from dotenv import dotenv_values

from scripts import preview_lan
from scripts.preview_state import (
    PRIVATE,
    ROOT,
    VERSION,
    PreviewError,
    identifier,
    private_directory,
    resources,
    write_json,
)

COMPOSE = PRIVATE / "runtime.compose.json"
PROJECT = "astronexus-preview"
DB_CONTAINER = "astronexus-cmc_db_1"
PROXY_IMAGE = "localhost/astronexus-preview_proxy:0.1"
BACKEND_IMAGE = "localhost/astronexus-preview_backend:0.1"


def run(
    command: list[str],
    *,
    environment: dict[str, str] | None = None,
    timeout: int = 120,
    data: bytes | None = None,
) -> bytes:
    try:
        result = subprocess.run(
            command,
            cwd=ROOT,
            env=environment,
            capture_output=True,
            timeout=timeout,
            check=False,
            input=data,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise PreviewError(
            f"No se pudo completar {Path(command[0]).name}; revise prerrequisitos."
        ) from exc
    if result.returncode:
        raise PreviewError(
            f"Falló {Path(command[0]).name} (código {result.returncode}); "
            "revise el estado del sistema."
        )
    return result.stdout


def environment() -> dict[str, str]:
    result = os.environ.copy()
    result.update({key: value for key, value in dotenv_values(ROOT / ".env").items() if value})
    result["UV_CACHE_DIR"] = str(ROOT / ".cache/uv-pristine")
    result["PODMAN_COMPOSE_PROVIDER"] = str(
        ROOT / ".venv" / ("Scripts/podman-compose.exe" if os.name == "nt" else "bin/podman-compose")
    )
    return result


def compose(arguments: list[str]) -> bytes:
    return run(
        [
            "podman",
            "compose",
            "-f",
            COMPOSE.relative_to(ROOT).as_posix(),
            "-p",
            PROJECT,
            *arguments,
        ],
        environment=environment(),
    )


def container_state(name: str) -> str:
    try:
        return (
            run(["podman", "inspect", "--format", "{{.State.Status}}", name], timeout=15)
            .decode()
            .strip()
        )
    except PreviewError:
        return "unavailable"


def verify_ownership(value: dict[str, Any]) -> None:
    for suffix in ("_backend_1", "_proxy_1"):
        name = PROJECT + suffix
        if container_state(name) == "unavailable":
            continue
        labels = (
            run(
                [
                    "podman",
                    "inspect",
                    "--format",
                    '{{index .Config.Labels "com.docker.compose.project"}}|'
                    '{{index .Config.Labels "org.astrogato.preview.instance"}}',
                    name,
                ]
            )
            .decode()
            .strip()
        )
        project, _, instance = labels.partition("|")
        if project != PROJECT or (
            instance != value["instance_id"] and container_state(name) == "running"
        ):
            raise PreviewError("Existe un contenedor de otra instancia. No se detuvo ni reemplazó.")


def ensure_database() -> bool:
    state = (
        run(["podman", "machine", "inspect", "astrogatolabs", "--format", "{{.State}}"], timeout=20)
        .decode()
        .strip()
    )
    if state == "stopped":
        run(["podman", "machine", "start", "astrogatolabs"], timeout=120)
    elif state != "running":
        raise PreviewError("La máquina Podman existente no está lista; revise su estado.")
    was_running = container_state(DB_CONTAINER) == "running"
    run([sys.executable, "scripts/compose.py", "up", "-d", "db"], environment=environment())
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        try:
            run(
                ["podman", "exec", DB_CONTAINER, "pg_isready", "-U", "postgres", "-d", "postgres"],
                timeout=5,
            )
            return not was_running
        except PreviewError:
            time.sleep(0.5)
    raise PreviewError("PostgreSQL no quedó disponible en el plazo esperado.")


def http_status(url: str) -> int:
    try:
        with urllib.request.urlopen(url, timeout=4) as response:
            return int(response.status)
    except urllib.error.HTTPError as exc:
        return exc.code
    except OSError, urllib.error.URLError:
        return 0


def port_available(port: int) -> bool:
    with socket.socket() as listener:
        try:
            listener.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def configure(value: dict[str, Any]) -> None:
    from scripts.preview_storage import volume_name

    private_directory(PRIVATE)
    directory = Path(value["directory"])
    fixture = json.loads((directory / "browser-document-fixture.json").read_text(encoding="utf-8"))
    env = environment()
    port = urlsplit(value["origin"]).port
    lan = preview_lan.settings(PRIVATE)
    hosts = ["127.0.0.1"] + ([lan["address"]] if lan else [])
    for source, target in (
        ("nginx.conf.template", "nginx.conf"),
        ("proxy.conf.template", "proxy.conf"),
    ):
        text = (ROOT / "infrastructure/preview" / source).read_text(encoding="utf-8")
        (PRIVATE / target).write_text(
            text.replace("__PORT__", str(port))
            .replace("__HOSTS__", " ".join(hosts))
            .replace("__HOST_MAP__", "\n".join(f'        "{host}:{port}" 1;' for host in hosts)),
            encoding="utf-8",
            newline="\n",
        )
    backend_environment = {
        "DJANGO_SETTINGS_MODULE": "config.settings.preview",
        "DJANGO_ALLOWED_HOSTS": "127.0.0.1",
        "DJANGO_SECRET_KEY": env["DJANGO_SECRET_KEY"],
        "DATABASE_NAME": value["database"],
        "DATABASE_USER": env["DATABASE_USER"],
        "DATABASE_PASSWORD": env["DATABASE_PASSWORD"],
        "DATABASE_HOST": "db",
        "DATABASE_PORT": "5432",
        "IDENTITY_PRIVATE_ROOT": "/app/private",
        "IDENTITY_KEY_FILE": "/run/secrets/identity.key",
        "PORTAL_ORIGIN": value["origin"],
        "PORTAL_PUBLIC_URL": "/",
        "PREVIEW_LAN_HTTP_ADDRESS": lan.get("address", ""),
        "FILE_SCAN_TRANSPORT": "disabled",
        "DOCUMENTS_SYNTHETIC_FILES": "1",
        "DOCUMENTS_SYNTHETIC_HASHES": ",".join(fixture["documents"]["synthetic_hashes"]),
        "TICKETS_SYNTHETIC_UPLOADS": "1",
        "TICKETS_SYNTHETIC_HASHES": ",".join(fixture["tickets"]["synthetic_hashes"]),
    }
    common = {
        "read_only": True,
        "tmpfs": ["/tmp"],
        "cap_drop": ["ALL"],
        "security_opt": ["no-new-privileges:true"],
        "pids_limit": 100,
        "restart": "no",
        "labels": {"org.astrogato.preview.instance": value["instance_id"]},
    }
    # Mount sources are relative to this private compose file, never a Windows drive URL.
    relative = "./instances/" + value["instance_id"]
    configuration = {
        "name": PROJECT,
        "services": {
            "backend": {
                **common,
                "image": BACKEND_IMAGE,
                "container_name": PROJECT + "_backend_1",
                "environment": backend_environment,
                "networks": ["database", "web"],
                "mem_limit": "512m",
                "volumes": [
                    "private:/app/private",
                    relative + "/key/primary.key:/run/secrets/identity.key:ro",
                ],
                "healthcheck": {
                    "test": [
                        "CMD",
                        "python",
                        "-c",
                        "import urllib.request; "
                        "urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health/ready/', "
                        "timeout=3)",
                    ],
                    "interval": "5s",
                    "timeout": "4s",
                    "retries": 10,
                },
            },
            "proxy": {
                **common,
                "image": PROXY_IMAGE,
                "container_name": PROJECT + "_proxy_1",
                "networks": ["web"],
                "mem_limit": "96m",
                "ports": [f"127.0.0.1:{port}:8080"],
                "volumes": [
                    "./nginx.conf:/etc/nginx/nginx.conf:ro",
                    "./proxy.conf:/etc/nginx/preview-proxy.conf:ro",
                ],
                "depends_on": ["backend"],
                "healthcheck": {
                    "test": [
                        "CMD",
                        "wget",
                        "--quiet",
                        "--spider",
                        "--header",
                        f"Host: 127.0.0.1:{port}",
                        "http://127.0.0.1:8080/",
                    ],
                    "interval": "5s",
                    "timeout": "3s",
                    "retries": 10,
                },
            },
        },
        "networks": {
            "database": {"external": True, "name": "astronexus-cmc_database"},
            "web": {"internal": True},
        },
        "volumes": {"private": {"external": True, "name": volume_name(value)}},
    }
    write_json(COMPOSE, configuration, replace=True)


def source_digest() -> str:
    paths: list[Path] = []
    for folder in (
        "backend",
        "scripts",
        "frontend/public-site/src",
        "frontend/public-site/public",
        "frontend/public-site/scripts",
        "infrastructure",
    ):
        paths.extend(
            path
            for path in (ROOT / folder).rglob("*")
            if path.is_file()
            and not set(path.parts).intersection(
                {"__pycache__", ".cache", "node_modules", "staticfiles"}
            )
        )
    paths.extend(
        ROOT / name
        for name in (
            "pyproject.toml",
            "uv.lock",
            "institution.json",
            "frontend/public-site/package-lock.json",
            "frontend/public-site/package.json",
            "frontend/public-site/astro.config.mjs",
        )
    )
    digest = hashlib.sha256()
    for path in sorted(set(paths)):
        digest.update(path.relative_to(ROOT).as_posix().encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def build() -> None:
    resources()
    source = source_digest()
    build_dir = PRIVATE / "builds" / identifier()
    build_dir.mkdir(parents=True)
    env = environment()
    env.update(
        SITE_MODE="DEMO",
        PORTAL_INTEGRATED="1",
        ASTRO_TELEMETRY_DISABLED="1",
        SITE_OUTPUT_DIR=str(build_dir / "public"),
    )
    npm = "npm.cmd" if os.name == "nt" else "npm"
    if not (ROOT / "frontend/public-site/node_modules/astro/package.json").is_file():
        run([npm, "--prefix", "frontend/public-site", "ci"], environment=env, timeout=180)
    run([npm, "--prefix", "frontend/public-site", "run", "build"], environment=env, timeout=120)
    shutil.copytree(ROOT / "backend/static", build_dir / "static")
    for name in ("proxy.Containerfile", "unavailable.html"):
        shutil.copy2(ROOT / "infrastructure/preview" / name, build_dir / name)
    run(
        [
            "podman",
            "build",
            "-t",
            PROXY_IMAGE,
            "-f",
            str((build_dir / "proxy.Containerfile").relative_to(ROOT)),
            str(build_dir.relative_to(ROOT)),
        ],
        timeout=180,
    )
    resources()
    run(
        [
            "podman",
            "build",
            "-t",
            BACKEND_IMAGE,
            "-f",
            "infrastructure/containers/backend.Containerfile",
            ".",
        ],
        timeout=300,
    )
    if source_digest() != source:
        raise PreviewError(
            "El código cambió durante la compilación. Repita build con el código estable."
        )
    write_json(
        PRIVATE / "build.json",
        {
            "built_at": identifier(),
            "commit": run(["git", "rev-parse", "HEAD"]).decode().strip(),
            "source_sha256": source,
        },
        replace=True,
    )


def start(value: dict[str, Any], *, open_browser: bool = True) -> dict[str, Any]:
    verify_ownership(value)
    proxy_state = container_state(PROJECT + "_proxy_1")
    build_record = PRIVATE / "build.json"
    current_build = (
        build_record.exists()
        and json.loads(build_record.read_text(encoding="utf-8")).get("source_sha256")
        == source_digest()
    )
    if proxy_state == "running" and not current_build:
        resources()
        compose(["stop"])
        proxy_state = "exited"
    if proxy_state == "running" and http_status(value["origin"] + "/api/v1/health/ready/") == 200:
        preview_lan.start(PRIVATE, value["origin"])
        return status(value)
    port = urlsplit(value["origin"]).port
    assert port is not None
    if proxy_state != "running" and not port_available(port):
        raise PreviewError(f"El puerto {port} está ocupado. No se cambió ni detuvo otro servicio.")
    resources()
    database_started = ensure_database()
    previous = PRIVATE / "runtime.json"
    owned = (
        json.loads(previous.read_text(encoding="utf-8")).get("database_started", False)
        if previous.exists()
        else False
    )
    write_json(
        previous,
        {"instance_id": value["instance_id"], "database_started": database_started or owned},
        replace=True,
    )
    if not current_build:
        build()
    from scripts.preview_storage import ensure

    ensure(value)
    configure(value)
    # Podman Compose may otherwise reuse an exited container made from the old image.
    # Only ephemeral containers of this verified project are replaced, never data volumes.
    compose(["up", "-d", "--no-build", "--force-recreate"])
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        if (
            http_status(value["origin"] + "/") == 200
            and http_status(value["origin"] + "/api/v1/health/ready/") == 200
        ):
            preview_lan.start(PRIVATE, value["origin"])
            if open_browser:
                import webbrowser

                webbrowser.open(value["origin"] + "/")
            return status(value)
        time.sleep(0.5)
    raise PreviewError("La demostración no quedó disponible. Use status; la instancia se conserva.")


def stop(value: dict[str, Any]) -> dict[str, Any]:
    verify_ownership(value)
    preview_lan.stop(PRIVATE)
    if COMPOSE.exists():
        compose(["stop"])
    from scripts.preview_storage import snapshot

    snapshot(value)
    runtime = PRIVATE / "runtime.json"
    if (
        runtime.exists()
        and json.loads(runtime.read_text(encoding="utf-8")).get("database_started")
        and container_state(DB_CONTAINER) == "running"
    ):
        from scripts.backup_restore import query

        clients = query(
            "podman",
            "postgres",
            "SELECT count(*) FROM pg_stat_activity WHERE backend_type='client backend' "
            "AND pid<>pg_backend_pid()",
        )
        if clients == "0":
            run([sys.executable, "scripts/compose.py", "stop", "db"], environment=environment())
            write_json(
                runtime,
                {"instance_id": value["instance_id"], "database_started": False},
                replace=True,
            )
    return status(value)


def status(value: dict[str, Any]) -> dict[str, Any]:
    build_record = PRIVATE / "build.json"
    built = json.loads(build_record.read_text(encoding="utf-8")) if build_record.exists() else {}
    proxy = container_state(PROJECT + "_proxy_1")
    backend = container_state(PROJECT + "_backend_1")
    database = container_state(DB_CONTAINER)
    public = http_status(value["origin"] + "/") if proxy == "running" else 0
    ready = http_status(value["origin"] + "/api/v1/health/ready/") if proxy == "running" else 0
    state = (
        "READY"
        if public == ready == 200
        else "DEGRADED"
        if public == 200
        else "STOPPED"
        if proxy != "running" and backend != "running"
        else "ERROR"
    )
    return {
        "state": state,
        "instance_id": value["instance_id"],
        "version": VERSION,
        "commit": built.get("commit"),
        "source_sha256": built.get("source_sha256"),
        "preparation_commit": value["preparation_commit"],
        "origin": value["origin"],
        "mode": "http-test" if preview_lan.settings(PRIVATE) else "loopback",
        "network_origin": preview_lan.origin(PRIVATE, value["origin"]),
        "network_running": preview_lan.owned_process(PRIVATE) is not None,
        "proxy": proxy,
        "public_http": public,
        "backend": backend,
        "database": database,
        "ready_http": ready,
        "private_storage": "present",
        "antimalware": "SYNTHETIC_ONLY; motor real BLOCKED",
        "reservations": [
            "Archivos reales bloqueados",
            "HTTP LAN solo para pruebas sintéticas; HTTPS productivo no habilitado",
            "No autorizado para producción",
        ],
        "resources": resources(enforce=False),
    }


def scheduled_task(value: dict[str, Any], task: str, *, apply: bool, confirmed: bool) -> None:
    commands = {
        "close-tickets": "close_expired_tickets",
        "publish-documents": "publish_scheduled_documents",
    }
    if task not in commands or (apply and not confirmed):
        raise PreviewError("Indique una tarea permitida; aplicar requiere --apply --confirm.")
    resources()
    verify_ownership(value)
    if status(value)["state"] != "READY":
        raise PreviewError("Inicie la demostración antes de ejecutar una tarea manual.")
    # The running backend owns the authoritative Linux files and validated environment.
    # Calling the domain services also keeps command evidence on the Windows host.
    program = """import json, os, sys
sys.path.insert(0, '/app/backend')
import django
django.setup()
from django.conf import settings
if settings.DATABASES['default']['NAME'] != sys.argv[1]:
    raise SystemExit('Instance mismatch')
apply = sys.argv[3] == 'apply'
if sys.argv[2] == 'close-tickets':
    from apps.tickets.services import automatic_close
    result = automatic_close(apply=apply, confirmed=apply, limit=100)
else:
    from apps.documents.scheduled import publish_due
    result = publish_due(apply=apply, confirmed=apply, limit=100)
print(json.dumps(result))
"""
    result = json.loads(
        run(
            [
                "podman",
                "exec",
                PROJECT + "_backend_1",
                "python",
                "-c",
                program,
                value["database"],
                task,
                "apply" if apply else "review",
            ]
        )
    )
    from scripts.evidence import evidence_path

    write_json(
        evidence_path("manual-task.json"),
        {
            "instance_id": value["instance_id"],
            "task": task,
            "mode": "APPLY" if apply else "DRY_RUN",
            "results": result,
            "persistent_schedule": False,
        },
    )
