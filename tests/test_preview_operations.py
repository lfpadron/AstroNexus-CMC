"""Preview confinement, preservation, resource guards and real OS-lock behavior."""

import hashlib
import json
import socket
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest

from scripts import preview, preview_data, preview_runtime, preview_state


@pytest.fixture
def preview_reference(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    private = tmp_path / ".cache/preview"
    for module in (preview_state, preview_runtime, preview_data):
        monkeypatch.setattr(module, "ROOT", tmp_path)
        monkeypatch.setattr(module, "PRIVATE", private)
    monkeypatch.setattr(preview_state, "ACTIVE", private / "active.json")
    monkeypatch.setattr(preview, "ACTIVE", private / "active.json")
    monkeypatch.setattr(preview, "PRIVATE", private)
    monkeypatch.setattr(preview_runtime, "COMPOSE", private / "runtime.compose.json")
    monkeypatch.setattr(
        preview_state, "private_directory", lambda p: p.mkdir(parents=True, exist_ok=True)
    )
    monkeypatch.setattr(
        preview_runtime, "private_directory", lambda p: p.mkdir(parents=True, exist_ok=True)
    )
    monkeypatch.setattr(
        preview_data, "private_directory", lambda p: p.mkdir(parents=True, exist_ok=True)
    )
    instance = uuid4()
    directory = private / "instances" / str(instance)
    (directory / "key").mkdir(parents=True)
    (directory / "private").mkdir()
    (directory / "key/primary.key").write_bytes(b"synthetic-unit-key")
    fixture = {
        "users": {},
        "documents": {"synthetic_hashes": ["a" * 64]},
        "tickets": {"synthetic_hashes": ["b" * 64]},
    }
    (directory / "browser-document-fixture.json").write_text(json.dumps(fixture), encoding="utf-8")
    return {
        "instance_id": str(instance),
        "schema_version": 1,
        "state": "PREPARED",
        "database": "f3_demo_preview_" + instance.hex,
        "directory": str(directory),
        "key_file": str(directory / "key/primary.key"),
        "key_sha256": hashlib.sha256(b"synthetic-unit-key").hexdigest(),
        "institution_id": str(uuid4()),
        "origin": "http://127.0.0.1:8080",
        "mode": "loopback",
        "preparation_commit": "a" * 40,
    }


@pytest.mark.parametrize(
    "field,value",
    [
        ("instance_id", "not-a-uuid"),
        ("schema_version", 2),
        ("state", "PREPARING"),
        ("database", "astronexus_cmc"),
        ("directory", "/outside"),
        ("key_file", "/outside/key"),
        ("origin", "https://127.0.0.1:8080"),
        ("origin", "http://localhost:8080"),
        ("origin", "http://127.0.0.1"),
        ("origin", "http://127.0.0.1:80"),
        ("origin", "http://127.0.0.1:70000"),
        ("origin", "http://user@127.0.0.1:8080"),
        ("origin", "http://127.0.0.1:8080/?secret=x"),
        ("origin", "http://127.0.0.1:8080/#x"),
        ("origin", "http://127.0.0.1:8080/other"),
        ("mode", "lan"),
        ("institution_id", "wrong"),
    ],
)
def test_reference_rejects_wrong_source_or_network(
    preview_reference: dict[str, Any], field: str, value: Any
) -> None:
    with pytest.raises(preview_state.PreviewError):
        preview_state.validate_reference({**preview_reference, field: value})


def test_reference_validates_key_and_missing_files(preview_reference: dict[str, Any]) -> None:
    assert preview_state.validate_reference(preview_reference) == preview_reference
    with pytest.raises(preview_state.PreviewError, match="clave"):
        preview_state.validate_reference({**preview_reference, "key_sha256": "wrong"})
    path = Path(preview_reference["directory"]) / "browser-document-fixture.json"
    path.rename(path.with_suffix(".preserved"))
    with pytest.raises(preview_state.PreviewError, match="datos iniciales"):
        preview_state.validate_reference(preview_reference)


def test_atomic_selection_retains_previous_and_refuses_invalid(
    preview_reference: dict[str, Any],
) -> None:
    preview_state.activate(preview_reference)
    initial = preview_state.ACTIVE.read_bytes()
    with pytest.raises(preview_state.PreviewError):
        preview_state.activate({**preview_reference, "database": "astronexus_cmc"})
    assert preview_state.ACTIVE.read_bytes() == initial
    preview_state.activate(preview_reference)
    assert len(list(preview_state.PRIVATE.glob("previous-*.json"))) == 1
    assert preview_state.reference(preview_state.ACTIVE) == preview_reference
    with pytest.raises(FileExistsError):
        preview_state.write_json(preview_state.ACTIVE, {})


@pytest.mark.parametrize("payload", ["invalid", "[]", "{}"])
def test_invalid_json_reference_is_operator_safe(
    preview_reference: dict[str, Any], payload: str
) -> None:
    path = preview_state.PRIVATE / "invalid.json"
    path.write_text(payload, encoding="utf-8")
    with pytest.raises(preview_state.PreviewError):
        preview_state.reference(path)


@pytest.mark.parametrize("memory,disk,match", [(1, 10**12, "Memoria"), (10**12, 1, "Espacio")])
def test_resource_guards_fail_closed(
    monkeypatch: pytest.MonkeyPatch, memory: int, disk: int, match: str
) -> None:
    monkeypatch.setattr(
        preview_state.psutil, "virtual_memory", lambda: SimpleNamespace(available=memory)
    )
    monkeypatch.setattr(preview_state.shutil, "disk_usage", lambda p: SimpleNamespace(free=disk))
    with pytest.raises(preview_state.PreviewError, match=match):
        preview_state.resources()
    assert preview_state.resources(enforce=False)["memory_available_bytes"] == memory


def test_real_os_lock_contention_and_abandoned_process_recovery(
    preview_reference: dict[str, Any],
) -> None:
    command = [
        sys.executable,
        "-c",
        "from pathlib import Path\nimport sys,os\nfrom scripts import preview_state as s\n"
        "s.PRIVATE=Path(sys.argv[1])\n"
        "s.private_directory=lambda p: p.mkdir(parents=True,exist_ok=True)\n"
        "try:\n with s.operation_lock():\n  print('ACQUIRED',flush=True)\n  os._exit(0)\n"
        "except s.PreviewError:\n print('LOCKED'); sys.exit(3)",
        str(preview_state.PRIVATE),
    ]
    with preview_state.operation_lock():
        result = subprocess.run(command, capture_output=True, text=True, timeout=15)
        assert result.returncode == 3 and result.stdout.strip() == "LOCKED"
    result = subprocess.run(command, capture_output=True, text=True, timeout=15)
    assert result.returncode == 0
    with preview_state.operation_lock():
        assert (preview_state.PRIVATE / "operation.lock").exists()


def test_port_conflict_does_not_stop_owner() -> None:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        assert not preview_runtime.port_available(listener.getsockname()[1])
        assert listener.fileno() >= 0


@pytest.mark.parametrize(
    "result",
    [
        subprocess.CompletedProcess([], 1, b"", b"private value"),
        OSError("private value"),
        subprocess.TimeoutExpired("sensitive", 1),
    ],
)
def test_process_errors_never_relay_private_output(
    monkeypatch: pytest.MonkeyPatch, result: Any
) -> None:
    def execute(*args: Any, **kwargs: Any) -> Any:
        if isinstance(result, BaseException):
            raise result
        return result

    monkeypatch.setattr(preview_runtime.subprocess, "run", execute)
    with pytest.raises(preview_state.PreviewError) as error:
        preview_runtime.run(["example"])
    assert "private value" not in str(error.value)


@pytest.mark.parametrize("lan_address", ["", "192.168.1.80"])
def test_compose_has_only_loopback_ingress_and_runtime_role(
    preview_reference: dict[str, Any], monkeypatch: pytest.MonkeyPatch, lan_address: str
) -> None:
    if lan_address:
        preview_state.write_json(
            preview_runtime.PRIVATE / "lan.json",
            {"mode": "http-test", "address": lan_address, "network": "192.168.1.0/24"},
        )
    source = Path(__file__).resolve().parents[1] / "infrastructure/preview"
    target = preview_runtime.ROOT / "infrastructure/preview"
    target.mkdir(parents=True)
    for name in ("nginx.conf.template", "proxy.conf.template"):
        (target / name).write_text((source / name).read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(
        preview_runtime,
        "environment",
        lambda: {
            "DJANGO_SECRET_KEY": "synthetic",
            "DATABASE_USER": "astronexus_app",
            "DATABASE_PASSWORD": "synthetic",
        },
    )
    preview_runtime.configure(preview_reference)
    config = json.loads(preview_runtime.COMPOSE.read_text(encoding="utf-8"))
    backend, proxy = config["services"]["backend"], config["services"]["proxy"]
    assert "ports" not in backend and proxy["ports"] == ["127.0.0.1:8080:8080"]
    assert backend["environment"]["DATABASE_USER"] == "astronexus_app"
    assert backend["environment"]["FILE_SCAN_TRANSPORT"] == "disabled"
    assert backend["environment"]["DATABASE_NAME"] == preview_reference["database"]
    assert backend["cap_drop"] == proxy["cap_drop"] == ["ALL"]
    assert config["networks"]["web"]["internal"] is True
    assert backend["environment"]["PREVIEW_LAN_HTTP_ADDRESS"] == lan_address
    nginx = (preview_runtime.PRIVATE / "nginx.conf").read_text(encoding="utf-8")
    assert ("192.168.1.80:8080" in nginx) == bool(lan_address)
    assert '"127.0.0.1:8080" 1;' in nginx and "default 0;" in nginx


@pytest.mark.parametrize(
    "public,ready,running,expected",
    [
        (200, 200, True, "READY"),
        (200, 503, True, "DEGRADED"),
        (0, 0, False, "STOPPED"),
        (0, 0, True, "ERROR"),
    ],
)
def test_status_states_do_not_expose_credentials(
    preview_reference: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    public: int,
    ready: int,
    running: bool,
    expected: str,
) -> None:
    monkeypatch.setattr(
        preview_runtime, "container_state", lambda name: "running" if running else "exited"
    )
    monkeypatch.setattr(
        preview_runtime, "http_status", lambda url: ready if "health/ready" in url else public
    )
    result = preview_runtime.status(preview_reference)
    assert result["state"] == expected
    assert not any(word in json.dumps(result) for word in ("PASSWORD", "SECRET", "primary.key"))


def test_start_idempotence_does_not_prepare_or_seed(
    preview_reference: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    preview_state.write_json(preview_runtime.PRIVATE / "build.json", {"source_sha256": "current"})
    monkeypatch.setattr(preview_runtime, "source_digest", lambda: "current")
    monkeypatch.setattr(preview_runtime, "verify_ownership", lambda value: None)
    monkeypatch.setattr(preview_runtime, "container_state", lambda name: "running")
    monkeypatch.setattr(preview_runtime, "http_status", lambda url: 200)
    monkeypatch.setattr(
        preview_runtime, "ensure_database", lambda: pytest.fail("must reuse active instance")
    )
    assert preview_runtime.start(preview_reference, open_browser=False)["state"] == "READY"


@pytest.mark.parametrize("action", ["lan-enable", "prepare", "select", "restore"])
def test_cli_safely_blocks_incomplete_operations(
    preview_reference: dict[str, Any], monkeypatch: pytest.MonkeyPatch, action: str
) -> None:
    preview_state.activate(preview_reference)
    monkeypatch.setattr(sys, "argv", ["preview", action])
    monkeypatch.setattr(preview, "stopped", lambda: None)
    assert preview.main() == 3


def test_reset_cancellation_preserves_active_reference(
    preview_reference: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    preview_state.activate(preview_reference)
    before = preview_state.ACTIVE.read_bytes()
    monkeypatch.setattr(preview, "reference", lambda: preview_reference)
    monkeypatch.setattr(preview, "stopped", lambda: None)
    monkeypatch.setattr("builtins.input", lambda prompt: "CANCELAR")
    monkeypatch.setattr(sys, "argv", ["preview", "reset"])
    assert preview.main() == 2
    assert preview_state.ACTIVE.read_bytes() == before


@pytest.mark.parametrize("state", ["running", "stopped", "starting"])
def test_database_start_uses_existing_machine_only(
    monkeypatch: pytest.MonkeyPatch, state: str
) -> None:
    calls = []

    def run(command: list[str], **kwargs: Any) -> bytes:
        calls.append(command)
        return state.encode() if command[1:3] == ["machine", "inspect"] else b""

    monkeypatch.setattr(preview_runtime, "run", run)
    monkeypatch.setattr(preview_runtime, "container_state", lambda name: "exited")
    monkeypatch.setattr(preview_runtime, "environment", dict)
    if state == "starting":
        with pytest.raises(preview_state.PreviewError):
            preview_runtime.ensure_database()
    else:
        assert preview_runtime.ensure_database()
    assert not any("init" in command or "rm" in command for command in calls)
    assert any(command[1:3] == ["machine", "start"] for command in calls) == (state == "stopped")


@pytest.mark.parametrize(
    "project,instance,running,allowed",
    [
        ("foreign", "same", False, False),
        ("astronexus-preview", "different", True, False),
        ("astronexus-preview", "different", False, True),
        ("astronexus-preview", "same", True, True),
    ],
)
def test_ownership_prevents_stopping_foreign_or_running_other_instance(
    preview_reference: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    project: str,
    instance: str,
    running: bool,
    allowed: bool,
) -> None:
    monkeypatch.setattr(
        preview_runtime, "container_state", lambda name: "running" if running else "exited"
    )
    label = project + "|" + (preview_reference["instance_id"] if instance == "same" else instance)
    monkeypatch.setattr(preview_runtime, "run", lambda *a, **kw: label.encode())
    if allowed:
        preview_runtime.verify_ownership(preview_reference)
    else:
        with pytest.raises(preview_state.PreviewError):
            preview_runtime.verify_ownership(preview_reference)


@pytest.mark.parametrize(
    "owned,clients,stop_db", [(False, "0", False), (True, "1", False), (True, "0", True)]
)
def test_stop_respects_database_ownership_and_other_clients(
    preview_reference: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    owned: bool,
    clients: str,
    stop_db: bool,
) -> None:
    from scripts import backup_restore, preview_storage

    monkeypatch.setattr(preview_storage, "snapshot", lambda value: None)

    calls = []
    preview_state.write_json(preview_runtime.PRIVATE / "runtime.json", {"database_started": owned})
    preview_runtime.COMPOSE.write_text("{}")
    monkeypatch.setattr(preview_runtime, "verify_ownership", lambda value: None)
    monkeypatch.setattr(preview_runtime, "container_state", lambda name: "running")
    monkeypatch.setattr(preview_runtime, "compose", lambda args: calls.append(args))
    monkeypatch.setattr(preview_runtime, "run", lambda args, **kwargs: calls.append(args))
    monkeypatch.setattr(preview_runtime, "environment", dict)
    monkeypatch.setattr(preview_runtime, "status", lambda value: {"state": "STOPPED"})
    monkeypatch.setattr(backup_restore, "query", lambda *args: clients)
    assert preview_runtime.stop(preview_reference)["state"] == "STOPPED"
    assert calls[0] == ["stop"]
    assert any("db" in item for item in calls) == stop_db


def test_start_blocked_port_preserves_reference_and_does_not_start_database(
    preview_reference: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(preview_runtime, "verify_ownership", lambda value: None)
    monkeypatch.setattr(preview_runtime, "container_state", lambda name: "exited")
    monkeypatch.setattr(preview_runtime, "port_available", lambda port: False)
    monkeypatch.setattr(preview_runtime, "ensure_database", lambda: pytest.fail("must not start"))
    with pytest.raises(preview_state.PreviewError, match="ocupado"):
        preview_runtime.start(preview_reference, open_browser=False)


@pytest.mark.parametrize(
    "action",
    ["start", "stop", "backup", "build", "restore", "select", "reset", "status", "lan-disable"],
)
def test_cli_dispatches_only_explicit_operation(
    preview_reference: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
    action: str,
) -> None:
    from scripts import preview_data

    calls = []
    monkeypatch.setattr(preview, "stopped", lambda: None)
    monkeypatch.setattr(preview, "reference", lambda: preview_reference)
    monkeypatch.setattr(preview_runtime, "run", lambda *args, **kwargs: b"")
    monkeypatch.setattr(preview_runtime, "environment", dict)
    for name in ("start", "stop", "status"):
        monkeypatch.setattr(
            preview_runtime,
            name,
            lambda *args, _name=name, **kwargs: calls.append(_name) or {"state": "TEST"},
        )
    monkeypatch.setattr(preview_runtime, "ensure_database", lambda: False)
    monkeypatch.setattr(preview_runtime, "build", lambda: calls.append("build"))
    monkeypatch.setattr(
        preview_data, "backup", lambda value: calls.append("backup") or Path("bundle")
    )
    for name in ("restore", "select_instance", "prepare"):
        monkeypatch.setattr(
            preview_data,
            name,
            lambda *args, _name=name, **kwargs: calls.append(_name) or preview_reference,
        )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "preview",
            action,
            "--no-open",
            "--confirm",
            "--backup",
            "bundle",
            "--instance",
            preview_reference["instance_id"],
        ],
    )
    assert preview.main() == 0
    if action != "lan-disable":
        assert calls == [{"reset": "prepare", "select": "select_instance"}.get(action, action)]


def test_restore_refuses_tampered_dump_before_creating_database(
    preview_reference: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = preview_data.PRIVATE / "backups" / "synthetic-unit"
    bundle.mkdir(parents=True)
    key = preview_data.PRIVATE / "key-custody/synthetic-unit/primary.key"
    key.parent.mkdir(parents=True)
    key.write_bytes(b"synthetic-unit-key")
    (bundle / "database.dump").write_bytes(b"modified")
    preview_state.write_json(
        bundle / "manifest.json", {"reference": preview_reference, "dump_sha256": "a" * 64}
    )
    monkeypatch.setattr(
        preview_runtime, "ensure_database", lambda: pytest.fail("no database mutation")
    )
    with pytest.raises(preview_state.PreviewError, match="integridad"):
        preview_data.restore(bundle.name)


@pytest.mark.parametrize(
    "task,apply,confirmed", [("unknown", False, False), ("close-tickets", True, False)]
)
def test_manual_task_requires_allowlist_and_confirmation(
    preview_reference: dict[str, Any],
    task: str,
    apply: bool,
    confirmed: bool,
) -> None:
    with pytest.raises(preview_state.PreviewError, match="permitida"):
        preview_runtime.scheduled_task(preview_reference, task, apply=apply, confirmed=confirmed)


def test_manual_task_needs_running_authoritative_storage(
    preview_reference: dict[str, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(preview_runtime, "resources", dict)
    monkeypatch.setattr(preview_runtime, "verify_ownership", lambda value: None)
    monkeypatch.setattr(preview_runtime, "status", lambda value: {"state": "STOPPED"})
    monkeypatch.setattr(preview_runtime, "run", lambda *args, **kwargs: pytest.fail("must not run"))
    with pytest.raises(preview_state.PreviewError, match="Inicie"):
        preview_runtime.scheduled_task(
            preview_reference, "close-tickets", apply=False, confirmed=False
        )
