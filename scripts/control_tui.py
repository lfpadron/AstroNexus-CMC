"""Local Textual controller; commands and credentials never become terminal logs."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import shutil
import subprocess
import sys
import webbrowser
from contextlib import suppress
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Button, Footer, Header, Label, RichLog, Static, TextArea

from scripts import preview_lan, show_demo_users
from scripts import preview_runtime as runtime
from scripts.preview_state import (
    MIN_DISK,
    MIN_MEMORY,
    PRIVATE,
    ROOT,
    PreviewError,
    identifier,
    operation_lock,
    reference,
    resources,
)

MACHINE = "astrogatolabs"
BUTTONS = {
    "start_podman": "Arrancar Podman",
    "build_demo": "Construir demo",
    "start_demo": "Encender demo",
    "open_browser": "Abrir navegador local",
    "stop_demo": "Apagar",
    "export_users": "CSV de usuarios → Excel",
    "backup": "Ejecutar respaldo",
    "close": "Cerrar",
}
STOPPED = {"exited", "stopped", "created", "configured", "missing"}
ACTIVE = {"running", "paused", "restarting", "stopping"}


def capture(command: list[str], *, timeout: int = 20) -> tuple[int, bytes]:
    """Keep raw output in memory only; terminate only this command's process tree."""
    environment = os.environ.copy()
    environment.update(ASTRONEXUS_NO_PAUSE="1", ASTRONEXUS_EVIDENCE_RUN=identifier())
    try:
        with subprocess.Popen(
            command,
            cwd=ROOT,
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        ) as process:
            try:
                output, _ = process.communicate(timeout=timeout)
                return process.returncode, output
            except subprocess.TimeoutExpired:
                import psutil

                # Only descendants of the process launched above, never containers or the VM.
                try:
                    children = psutil.Process(process.pid).children(recursive=True)
                except psutil.NoSuchProcess:
                    children = []
                for child in reversed(children):
                    with suppress(psutil.NoSuchProcess):
                        child.kill()
                process.kill()
                process.communicate()
                return 124, b""
    except OSError:
        return 127, b""


def excel_executable() -> str | None:
    executable = shutil.which("EXCEL.EXE")
    if executable or os.name != "nt":
        return executable
    import winreg

    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            try:
                with winreg.OpenKey(
                    hive,
                    r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\excel.exe",
                    0,
                    winreg.KEY_READ | view,
                ) as key:
                    value, _ = winreg.QueryValueEx(key, "")
                    if isinstance(value, str) and Path(value.strip('"')).is_file():
                        return value.strip('"')
            except OSError:
                continue
    return None


@dataclass(frozen=True)
class Snapshot:
    machine: str = "unknown"
    connected: bool = False
    prepared: bool = False
    credentials: bool = False
    excel: str | None = None
    built: bool = False
    demo: str = "UNKNOWN"
    origin: str = ""
    network_origin: str = ""
    network_message: str = "Acceso por red deshabilitado."
    message: str = "Consultando estado…"
    locked: bool = False
    resources_ready: bool = True

    def allowed(self, *, busy: bool = False) -> set[str]:
        if busy:
            return set()
        result = {"close"}
        if self.credentials and self.excel:
            result.add("export_users")
        if self.locked:
            return result
        if self.machine == "stopped":
            result.add("start_podman")
        if self.connected and self.demo == "STOPPED" and self.resources_ready:
            result.add("build_demo")
            if self.prepared:
                result.add("backup")
                if self.built:
                    result.add("start_demo")
        if self.connected and self.prepared and self.demo in {"READY", "DEGRADED", "ACTIVE"}:
            result.add("stop_demo")
        if self.demo == "READY" and self.prepared and self.connected:
            result.add("open_browser")
        return result


def operation_available() -> bool:
    try:
        with operation_lock():
            return True
    except OSError, PreviewError:
        return False


def probe() -> Snapshot:
    """Distinguish an observed stop from an unavailable or foreign container."""
    available = resources(enforce=False)
    state = Snapshot(
        excel=excel_executable(),
        resources_ready=available["memory_available_bytes"] >= MIN_MEMORY
        and available["disk_free_bytes"] >= MIN_DISK,
    )
    instance = ""
    try:
        value = reference()
        instance = value["instance_id"]
        state = replace(state, prepared=True, origin=value["origin"].rstrip("/"))
        try:
            network_origin = preview_lan.origin(PRIVATE, state.origin)
            state = replace(
                state,
                network_origin=network_origin,
                network_message=(
                    "Network · HTTP de prueba; conecte el dispositivo a la misma red."
                    if network_origin
                    else "Acceso por red deshabilitado."
                ),
            )
        except PreviewError:
            state = replace(state, network_message="Revise la configuración de red de prueba.")
        show_demo_users.load_users(ROOT)
        state = replace(state, credentials=True)
    except OSError, ValueError, KeyError, TypeError, RuntimeError:
        pass
    if not operation_available():
        return replace(state, locked=True, message="BLOCKED: otra operación Preview está en curso.")
    code, output = capture(["podman", "machine", "inspect", MACHINE, "--format", "{{.State}}"])
    machine = output.decode("utf-8", errors="replace").strip() if code == 0 else "unknown"
    if machine not in {"running", "stopped", "starting", "stopping"}:
        machine = "unknown"
    state = replace(state, machine=machine)
    if machine != "running":
        return replace(state, message=f"Podman: {machine}. Demo sin disponibilidad confirmada.")
    # The existing Preview provider uses the default connection. Never change that default.
    code, output = capture(["podman", "system", "connection", "list", "--format", "json"])
    try:
        connections = json.loads(output) if code == 0 else []
        if not any(item["Name"] == MACHINE and item["Default"] is True for item in connections):
            return replace(
                state, message="BLOCKED: la conexión predeterminada debe ser astrogatolabs."
            )
        code, output = capture(
            ["podman", "ps", "-a", "--filter", "name=astronexus-preview_", "--format", "json"]
        )
        if code:
            raise ValueError("Unavailable API")
        containers = json.loads(output)
        if not isinstance(containers, list):
            raise ValueError("Invalid container list")
        states = []
        for suffix in ("_backend_1", "_proxy_1"):
            name = runtime.PROJECT + suffix
            found = [item for item in containers if name in item["Names"]]
            if not found:
                states.append("missing")
                continue
            item = found[0]
            status = str(item["State"]).lower()
            labels = item["Labels"]
            if labels.get("com.docker.compose.project") != runtime.PROJECT or (
                status not in STOPPED and labels.get("org.astrogato.preview.instance") != instance
            ):
                return replace(state, message="BLOCKED: contenedores de otra instancia o proyecto.")
            states.append(status)
        if not all(status in STOPPED | ACTIVE for status in states):
            raise ValueError("Unknown container state")
    except ValueError, KeyError, TypeError, AttributeError:
        return replace(
            state, message="BLOCKED: no se pudo confirmar el estado de los contenedores."
        )
    state = replace(state, connected=True)
    if all(status in STOPPED for status in states):
        state = replace(state, demo="STOPPED")
        try:
            record = json.loads((PRIVATE / "build.json").read_text(encoding="utf-8"))
            built = record["source_sha256"] == runtime.source_digest() and all(
                capture(["podman", "image", "exists", image])[0] == 0
                for image in (runtime.PROXY_IMAGE, runtime.BACKEND_IMAGE)
            )
            state = replace(state, built=built)
        except OSError, ValueError, KeyError, TypeError:
            pass
    else:
        public = (
            runtime.http_status(state.origin + "/")
            if state.prepared and states[1] == "running"
            else 0
        )
        ready = runtime.http_status(state.origin + "/api/v1/health/ready/") if public == 200 else 0
        state = replace(
            state,
            demo="READY"
            if public == ready == 200 and states == ["running", "running"]
            else "DEGRADED"
            if public == 200
            else "ACTIVE",
        )
    detail = (
        "Recursos insuficientes: se requieren 1 GiB de RAM y 3 GiB de disco libres."
        if not state.resources_ready
        else "Sin instancia preparada; consulte la guía local."
        if not state.prepared
        else "Construya la demo antes de encenderla."
        if state.demo == "STOPPED" and not state.built
        else "Instancia persistente; datos sintéticos."
    )
    if state.network_origin:
        state = replace(
            state,
            network_message=(
                "HTTP de prueba configurado; se habilita al encender la demo."
                if state.demo == "STOPPED"
                else "Network · HTTP de prueba activo; use un dispositivo en la misma red."
                if preview_lan.owned_process(PRIVATE)
                else "Network pendiente: apague y encienda la demo para habilitarlo."
            ),
        )
    return replace(state, message=f"Podman encendido · Demo: {state.demo}. {detail}")


def perform(action: str, state: Snapshot) -> str:
    """Revalidated actions use existing Preview entry points, never Compose shortcuts."""
    if action not in state.allowed() or action == "close":
        raise PreviewError("La acción ya no está disponible; revise el estado actualizado.")
    if action == "open_browser":
        if not webbrowser.open(state.origin + "/"):
            raise PreviewError("No se pudo abrir el navegador. Copie la dirección local.")
        return "Navegador local solicitado."
    if action == "export_users":
        destination = show_demo_users.export_users(show_demo_users.load_users(ROOT))
        try:
            subprocess.Popen(
                [str(state.excel), str(destination)],
                cwd=ROOT,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError as exc:
            raise PreviewError(f"CSV conservado en {destination}. No se pudo abrir Excel.") from exc
        return f"CSV privado creado; apertura en Excel solicitada: {destination}"
    commands = {
        "start_podman": ["podman", "machine", "start", "--update-connection=false", MACHINE],
        "build_demo": [sys.executable, "-X", "utf8", "-m", "scripts.preview", "build"],
        "start_demo": [sys.executable, "-X", "utf8", "-m", "scripts.preview", "start", "--no-open"],
        "stop_demo": [sys.executable, "-X", "utf8", "-m", "scripts.preview", "stop"],
        "backup": ["cmd.exe", "/d", "/c", "backup-astronexus.bat"],
    }
    code, _ = capture(commands[action], timeout=1800)
    if code:
        raise PreviewError(
            f"{BUTTONS[action]} no se completó (código {code}). "
            "Revise el estado y la guía; las evidencias de Preview se conservan por ejecución."
        )
    return f"{BUTTONS[action]}: comando completado; verificando estado."


class AddressField(TextArea):
    BINDINGS = [Binding("ctrl+a", "select_all", show=False)]


class DemoControlApp(App[None]):
    TITLE = "AstroNexus CMC · Control del demo"
    SUB_TITLE = "Preview 0.1 · Astrogato Labs"
    BINDINGS = [("ctrl+q", "quit", "Cerrar"), ("f5", "refresh_status", "Actualizar")]
    CSS = """
    Screen { background: #101a25; color: #edf3fa; }
    Header, Footer { background: #21364b; }
    #status { height: auto; min-height: 3; padding: 1; color: #e3eef9; }
    #body { height: 1fr; }
    #controls { width: 30; padding: 0 1; border-right: solid #526d87; }
    Button { width: 100%; margin-bottom: 1; }
    #content { width: 1fr; padding: 0 1; }
    Label { height: auto; margin-top: 1; }
    TextArea { height: 3; }
    #notes { height: auto; margin: 1 0; }
    #logs { min-height: 5; height: 1fr; border: solid #526d87; }
    .narrow #body { layout: vertical; overflow-y: auto; }
    .narrow #controls { width: 100%; height: 13; border-right: none; }
    .narrow #content { width: 100%; height: auto; min-height: 24; }
    """

    def __init__(self) -> None:
        super().__init__()
        self.snapshot = Snapshot()
        self.busy = False
        self.refreshing = False
        self.status_generation = 0

    def compose(self) -> ComposeResult:
        yield Header(show_clock=False)
        yield Static("Consultando estado…", id="status", markup=False)
        with Horizontal(id="body"):
            with VerticalScroll(id="controls"):
                for name, label in BUTTONS.items():
                    yield Button(label, id=name, disabled=name != "close")
            with Vertical(id="content"):
                yield Label("Dirección local · Ctrl+A / Ctrl+C para copiar")
                yield AddressField("", id="local_url", read_only=True, show_line_numbers=False)
                yield Label("Network · celular o tableta · Ctrl+A / Ctrl+C para copiar")
                yield AddressField("", id="lan_url", read_only=True, show_line_numbers=False)
                yield Static("Acceso por red deshabilitado.", id="network_status", markup=False)
                yield Static(
                    "Apagar detiene la demo; Podman compartido permanece encendido.\n"
                    "El CSV conserva contraseñas iniciales; no refleja cambios del portal.",
                    id="notes",
                    markup=False,
                )
                yield RichLog(id="logs", wrap=True, markup=False, max_lines=200)
        yield Footer()

    def on_mount(self) -> None:
        self.set_interval(60, self.action_refresh_status)
        self.action_refresh_status()

    def on_resize(self) -> None:
        self.screen.set_class(self.size.width < 88, "narrow")

    def write_log(self, message: str) -> None:
        stamp = datetime.now(UTC).astimezone(ZoneInfo("America/Mexico_City")).strftime("%H:%M:%S")
        self.query_one(RichLog).write(f"{stamp}  {message}")

    def copy_to_clipboard(self, text: str) -> None:
        super().copy_to_clipboard(text)
        if os.name == "nt":
            try:
                subprocess.run(
                    ["clip.exe"],
                    input=text.encode("utf-16le"),
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=3,
                    check=True,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
            except OSError, subprocess.SubprocessError:
                self.write_log("No se pudo copiar al portapapeles de Windows.")

    def update_controls(self) -> None:
        allowed = self.snapshot.allowed(busy=self.busy)
        for button in self.query(Button):
            disabled = button.id not in allowed
            if button.disabled != disabled:
                button.disabled = disabled
        self.query_one("#status", Static).update(
            "Operación en curso… Espere a que termine." if self.busy else self.snapshot.message
        )
        for name, origin in (
            ("local_url", self.snapshot.origin),
            ("lan_url", self.snapshot.network_origin),
        ):
            address = origin + "/" if origin else ""
            field = self.query_one("#" + name, TextArea)
            if field.text != address:
                field.load_text(address)
        self.query_one("#network_status", Static).update(self.snapshot.network_message)
        self.query_one("#export_users", Button).tooltip = (
            "Genera un CSV privado y solicita su apertura en Excel."
            if self.snapshot.excel
            else "No se encontró Excel. Puede generar el CSV con show-demo-users.bat."
        )
        self.query_one("#backup", Button).tooltip = "Requiere demo detenida y Podman disponible."
        self.query_one("#close", Button).tooltip = "Cierra la TUI; conserva el estado de la demo."

    def action_refresh_status(self) -> None:
        if not self.busy and not self.refreshing:
            self.refreshing = True
            self.run_worker(self.refresh_status(self.status_generation), group="status")

    async def read_status(self) -> Snapshot:
        try:
            return await asyncio.to_thread(probe)
        except Exception:
            # Never let a library exception print credentials or process output in the TUI.
            return Snapshot(message="BLOCKED: no se pudo consultar el estado.")

    async def refresh_status(self, generation: int | None = None) -> None:
        generation = self.status_generation if generation is None else generation
        try:
            state = await self.read_status()
            # A slow poll started before a command must not overwrite its newer result.
            if generation == self.status_generation and not self.busy and state != self.snapshot:
                self.snapshot = state
                self.update_controls()
        finally:
            self.refreshing = False

    async def on_button_pressed(self, event: Button.Pressed) -> None:
        action = event.button.id or ""
        if action == "close":
            await self.action_quit()
        elif action in self.snapshot.allowed(busy=self.busy):
            self.status_generation += 1
            self.busy = True
            self.update_controls()
            self.run_worker(self.execute(action), group="commands")

    async def execute(self, action: str) -> None:
        self.write_log(f"{BUTTONS[action]}…")
        try:
            # Check again immediately before dispatch; old enabled buttons grant no authority.
            fresh = await asyncio.to_thread(probe)
            result = await asyncio.to_thread(perform, action, fresh)
            self.write_log(result)
        except PreviewError as exc:
            self.write_log(str(exc))
        except Exception:
            self.write_log(
                "No se completó la operación. Se conservan los archivos; revise la guía."
            )
        finally:
            self.snapshot = await self.read_status()
            self.busy = False
            self.update_controls()

    async def action_quit(self) -> None:
        if self.busy:
            self.write_log("Espere a que termine la operación antes de cerrar.")
        else:
            self.exit()


async def smoke_test() -> None:
    class OfflineApp(DemoControlApp):
        def action_refresh_status(self) -> None:
            self.update_controls()

    async with OfflineApp().run_test(size=(110, 38)) as pilot:
        await pilot.pause()
        assert len(pilot.app.query(Button)) == len(BUTTONS)
        assert pilot.app.query_one("#lan_url", TextArea).read_only
        await pilot.press("ctrl+q")


def main() -> int:
    parser = argparse.ArgumentParser(description="Control local de la demo AstroNexus CMC.")
    parser.add_argument(
        "--smoke-test", action="store_true", help="Probar la TUI sin operar la demo."
    )
    arguments = parser.parse_args()
    if arguments.smoke_test:
        asyncio.run(smoke_test())
        print("TUI_SMOKE_TEST_PASS")
    else:
        DemoControlApp().run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
