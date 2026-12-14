"""Operator state gates, private exports and keyboard behavior without live mutations."""

import asyncio
import json
import subprocess
import sys
import threading
from contextlib import nullcontext
from dataclasses import replace
from unittest.mock import Mock

import pytest
from textual.widgets import Button, TextArea

from scripts import control_tui as tui
from scripts.evidence import evidence_path


def ready_state(**changes):
    state = tui.Snapshot(
        machine="running",
        connected=True,
        prepared=True,
        credentials=True,
        excel="EXCEL.EXE",
        built=True,
        demo="STOPPED",
        origin="http://127.0.0.1:8080",
    )
    return replace(state, **changes)


@pytest.mark.parametrize(
    "changes,enabled,disabled",
    [
        ({"machine": "stopped", "connected": False}, {"start_podman"}, {"backup", "start_demo"}),
        (
            {"demo": "STOPPED"},
            {"build_demo", "backup", "start_demo"},
            {"stop_demo", "open_browser"},
        ),
        ({"demo": "READY"}, {"stop_demo", "open_browser"}, {"backup", "start_demo", "build_demo"}),
        ({"demo": "DEGRADED"}, {"stop_demo"}, {"backup", "open_browser", "start_demo"}),
        ({"demo": "ACTIVE"}, {"stop_demo"}, {"backup", "open_browser"}),
        ({"demo": "UNKNOWN"}, {"close"}, {"backup", "start_demo", "stop_demo"}),
        ({"connected": False}, {"export_users"}, {"backup", "start_demo", "build_demo"}),
        ({"prepared": False}, {"build_demo"}, {"backup", "start_demo"}),
        ({"built": False}, {"build_demo", "backup"}, {"start_demo"}),
        ({"excel": None}, {"backup"}, {"export_users"}),
        ({"credentials": False}, {"backup"}, {"export_users"}),
    ],
)
def test_TUI_001_state_gates(changes, enabled, disabled):
    allowed = ready_state(**changes).allowed()
    assert enabled <= allowed
    assert allowed.isdisjoint(disabled)
    assert not ready_state(**changes).allowed(busy=True)


@pytest.fixture
def probe_setup(monkeypatch, tmp_path):
    monkeypatch.setattr(
        tui,
        "resources",
        lambda **kwargs: {"memory_available_bytes": 10**12, "disk_free_bytes": 10**12},
    )
    monkeypatch.setattr(tui, "operation_available", lambda: True)
    monkeypatch.setattr(tui, "PRIVATE", tmp_path)
    monkeypatch.setattr(
        tui, "reference", lambda: {"instance_id": "synthetic", "origin": "http://127.0.0.1:8080"}
    )
    monkeypatch.setattr(tui, "excel_executable", lambda: "EXCEL.EXE")
    monkeypatch.setattr(tui.show_demo_users, "load_users", lambda root: {"synthetic": {}})
    monkeypatch.setattr(tui.runtime, "source_digest", lambda: "current")
    monkeypatch.setattr(tui.runtime, "http_status", lambda url: 200)
    (tmp_path / "build.json").write_text('{"source_sha256":"current"}', encoding="utf-8")
    replies = {
        "machine": (0, b"running"),
        "connection": (0, json.dumps([{"Name": tui.MACHINE, "Default": True}]).encode()),
        "ps": (0, b"[]"),
        "image": (0, b""),
    }
    calls = []

    def capture(command, **kwargs):
        calls.append(command)
        return replies["connection" if command[1] == "system" else command[1]]

    monkeypatch.setattr(tui, "capture", capture)
    return replies, calls


def containers(states=("running", "running"), instance="synthetic", project=tui.runtime.PROJECT):
    return json.dumps(
        [
            {
                "Names": [tui.runtime.PROJECT + suffix],
                "State": state,
                "Labels": {
                    "com.docker.compose.project": project,
                    "org.astrogato.preview.instance": instance,
                },
            }
            for suffix, state in zip(("_backend_1", "_proxy_1"), states, strict=True)
        ]
    ).encode()


def test_TUI_002_missing_containers_are_observed_stopped(probe_setup):
    _, calls = probe_setup
    state = tui.probe()
    assert state.demo == "STOPPED" and state.built
    assert "backup" in state.allowed()
    assert all("--filter" in command for command in calls if command[1] == "ps")


@pytest.mark.parametrize("reply", [(1, b""), (0, b"broken"), (0, b"{}"), (0, b"[{}]")])
def test_TUI_003_failed_probe_never_enables_backup(probe_setup, reply):
    replies, _ = probe_setup
    replies["ps"] = reply
    state = tui.probe()
    assert "backup" not in state.allowed()
    assert not state.connected


@pytest.mark.parametrize("reply", [(1, b""), (0, b"stopped"), (0, b"starting")])
def test_TUI_004_machine_unavailable(probe_setup, reply):
    replies, calls = probe_setup
    replies["machine"] = reply
    state = tui.probe()
    assert "backup" not in state.allowed()
    assert len(calls) == 1
    assert ("start_podman" in state.allowed()) == (reply == (0, b"stopped"))


@pytest.mark.parametrize(
    "connection",
    [[], [{"Name": "other", "Default": True}], [{"Name": tui.MACHINE, "Default": False}]],
)
def test_TUI_005_does_not_operate_other_connection(probe_setup, connection):
    replies, calls = probe_setup
    replies["connection"] = (0, json.dumps(connection).encode())
    assert not tui.probe().connected
    assert len(calls) == 2


@pytest.mark.parametrize(
    "states,public,ready,expected",
    [
        (("running", "running"), 200, 200, "READY"),
        (("running", "running"), 200, 503, "DEGRADED"),
        (("paused", "exited"), 0, 0, "ACTIVE"),
        (("exited", "running"), 0, 0, "ACTIVE"),
        (("exited", "exited"), 0, 0, "STOPPED"),
    ],
)
def test_TUI_006_running_partial_and_paused(
    probe_setup, monkeypatch, states, public, ready, expected
):
    replies, _ = probe_setup
    replies["ps"] = (0, containers(states))
    monkeypatch.setattr(
        tui.runtime, "http_status", lambda url: ready if "health" in url else public
    )
    assert tui.probe().demo == expected


@pytest.mark.parametrize(
    "payload",
    [
        containers(instance="foreign"),
        containers(project="foreign"),
        containers(states=("mystery", "running")),
    ],
)
def test_TUI_007_foreign_or_unknown_state_blocks(probe_setup, payload):
    replies, _ = probe_setup
    replies["ps"] = (0, payload)
    assert not tui.probe().connected


def test_TUI_008_missing_preparation_and_build(probe_setup, monkeypatch, tmp_path):
    monkeypatch.setattr(tui, "reference", Mock(side_effect=tui.PreviewError("missing")))
    (tmp_path / "build.json").write_text("invalid", encoding="utf-8")
    state = tui.probe()
    assert not state.prepared and not state.built
    assert "start_demo" not in state.allowed()


def test_TUI_009_stale_build_or_missing_image(probe_setup, monkeypatch):
    replies, _ = probe_setup
    replies["image"] = (1, b"")
    assert not tui.probe().built
    monkeypatch.setattr(tui.runtime, "source_digest", lambda: "changed")
    assert not tui.probe().built


@pytest.mark.parametrize(
    "action,fragment",
    [
        ("build_demo", ["scripts.preview", "build"]),
        ("start_demo", ["scripts.preview", "start", "--no-open"]),
        ("stop_demo", ["scripts.preview", "stop"]),
        ("backup", ["cmd.exe", "/d", "/c", "backup-astronexus.bat"]),
        ("start_podman", ["--update-connection=false", tui.MACHINE]),
    ],
)
def test_TUI_010_dispatch_existing_operations(monkeypatch, action, fragment):
    runner = Mock(return_value=(0, b"synthetic-private-output-must-not-be-logged"))
    monkeypatch.setattr(tui, "capture", runner)
    state = ready_state(demo="READY") if action == "stop_demo" else ready_state()
    if action == "start_podman":
        state = ready_state(machine="stopped", connected=False)
    message = tui.perform(action, state)
    command = runner.call_args.args[0]
    assert command[-len(fragment) :] == fragment
    assert "private-output" not in message
    assert "machine stop" not in " ".join(command)


def test_TUI_011_forbidden_and_failed_operations_are_safe(monkeypatch):
    runner = Mock(return_value=(124, b"secret-password"))
    monkeypatch.setattr(tui, "capture", runner)
    with pytest.raises(tui.PreviewError, match="no está disponible"):
        tui.perform("backup", ready_state(demo="ACTIVE"))
    runner.assert_not_called()
    with pytest.raises(tui.PreviewError, match="124") as failure:
        tui.perform("backup", ready_state())
    assert "secret-password" not in str(failure.value)


def test_TUI_012_private_export_excel_and_browser(monkeypatch, tmp_path):
    path = tmp_path / "synthetic.csv"
    monkeypatch.setattr(tui.show_demo_users, "load_users", lambda root: {"private": "do-not-print"})
    export = Mock(return_value=path)
    monkeypatch.setattr(tui.show_demo_users, "export_users", export)
    opener = Mock()
    monkeypatch.setattr(tui.subprocess, "Popen", opener)
    assert "do-not-print" not in tui.perform("export_users", ready_state())
    assert opener.call_args.args[0] == ["EXCEL.EXE", str(path)]
    opener.side_effect = OSError("secret-do-not-print")
    with pytest.raises(tui.PreviewError, match="CSV conservado") as failure:
        tui.perform("export_users", ready_state())
    assert "secret-do-not-print" not in str(failure.value)
    browser = Mock(return_value=True)
    monkeypatch.setattr(tui.webbrowser, "open", browser)
    tui.perform("open_browser", ready_state(demo="READY"))
    browser.assert_called_once_with("http://127.0.0.1:8080/")
    browser.return_value = False
    with pytest.raises(tui.PreviewError, match="navegador"):
        tui.perform("open_browser", ready_state(demo="READY"))


def test_TUI_013_capture_timeout_and_missing_binary():
    assert tui.capture([sys.executable, "-c", "print('safe')"])[0] == 0
    assert tui.capture([sys.executable, "-c", "import time; time.sleep(5)"], timeout=1) == (
        124,
        b"",
    )
    assert tui.capture(["astronexus-nonexistent-command"]) == (127, b"")


def test_TUI_014_excel_detection(monkeypatch):
    monkeypatch.setattr(tui.shutil, "which", lambda name: "excel.exe")
    assert tui.excel_executable() == "excel.exe"
    if sys.platform == "win32":
        import winreg

        monkeypatch.setattr(tui.shutil, "which", lambda name: None)
        monkeypatch.setattr(winreg, "OpenKey", Mock(side_effect=OSError))
        assert tui.excel_executable() is None


@pytest.mark.parametrize("size", [(120, 40), (80, 24)])
def test_TUI_015_keyboard_busy_states_and_network_copy(monkeypatch, size):
    async def exercise():
        state = ready_state(message="Demo detenida", network_origin="http://192.168.1.80:8080")
        monkeypatch.setattr(tui, "probe", lambda: state)
        app = tui.DemoControlApp()
        async with app.run_test(size=size) as pilot:
            await app.workers.wait_for_complete()
            await pilot.pause()
            assert not app.query_one("#backup", Button).disabled
            assert app.query_one("#open_browser", Button).disabled
            assert not app.query_one("#lan_url", TextArea).disabled
            assert app.query_one("#local_url", TextArea).text == state.origin + "/"
            field = app.query_one("#local_url", TextArea)
            field.focus()
            await pilot.press("ctrl+a", "ctrl+c")
            assert app.clipboard == state.origin + "/"
            field = app.query_one("#lan_url", TextArea)
            field.focus()
            await pilot.press("ctrl+a", "ctrl+c")
            assert app.clipboard == state.network_origin + "/"
            state = ready_state(demo="READY")
            await pilot.press("f5")
            await app.workers.wait_for_complete()
            assert app.query_one("#backup", Button).disabled
            assert not app.query_one("#open_browser", Button).disabled
            app.busy = True
            app.update_controls()
            assert all(button.disabled for button in app.query(Button))
            await pilot.press("ctrl+q")
            assert app.is_running
            app.busy = False
            app.update_controls()
            app.save_screenshot(
                filename=f"tui-{size[0]}.svg", path=str(evidence_path("screens").parent)
            )
            await pilot.press("ctrl+q")

    asyncio.run(exercise())


def test_TUI_021_poll_keeps_controls_and_selection_until_state_changes(monkeypatch):
    async def exercise():
        state = ready_state()
        monkeypatch.setattr(tui, "probe", lambda: state)
        app = tui.DemoControlApp()
        interval = Mock(wraps=app.set_interval)
        monkeypatch.setattr(app, "set_interval", interval)
        async with app.run_test(size=(120, 40)) as pilot:
            await app.workers.wait_for_complete()
            assert any(call.args[0] == 60 for call in interval.call_args_list)
            began, release = threading.Event(), threading.Event()

            def slow_probe():
                began.set()
                assert release.wait(10)
                return state

            monkeypatch.setattr(tui, "probe", slow_probe)
            updates = Mock(wraps=app.update_controls)
            monkeypatch.setattr(app, "update_controls", updates)
            before = {button.id: button.disabled for button in app.query(Button)}
            app.action_refresh_status()
            try:
                async with asyncio.timeout(5):
                    while not began.is_set():
                        await asyncio.sleep(0.01)
                assert {button.id: button.disabled for button in app.query(Button)} == before
                field = app.query_one("#local_url", TextArea)
                field.focus()
                await pilot.press("ctrl+a", "ctrl+c")
                selection = field.selection
                assert app.clipboard == state.origin + "/"
                app.action_refresh_status()  # No overlapping poll.
            finally:
                release.set()
            await app.workers.wait_for_complete()
            updates.assert_not_called()
            assert field.selection == selection
            monkeypatch.setattr(tui, "probe", lambda: ready_state(demo="READY"))
            app.action_refresh_status()
            await app.workers.wait_for_complete()
            updates.assert_called_once()
            assert app.query_one("#backup", Button).disabled

    asyncio.run(exercise())


def test_TUI_022_buttons_work_during_poll_and_stale_result_is_discarded(monkeypatch):
    async def exercise():
        monkeypatch.setattr(tui, "probe", lambda: ready_state())
        runner = Mock(return_value="Completado")
        monkeypatch.setattr(tui, "perform", runner)
        app = tui.DemoControlApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await app.workers.wait_for_complete()
            began, release = threading.Event(), threading.Event()

            def slow_probe():
                began.set()
                assert release.wait(10)
                return ready_state()

            monkeypatch.setattr(tui, "probe", slow_probe)
            app.action_refresh_status()
            try:
                async with asyncio.timeout(5):
                    while not began.is_set():
                        await asyncio.sleep(0.01)
                monkeypatch.setattr(tui, "probe", lambda: ready_state(demo="READY"))
                await pilot.click("#export_users")
                async with asyncio.timeout(5):
                    while app.busy or not runner.called:
                        await asyncio.sleep(0.01)
                assert app.snapshot.demo == "READY"
            finally:
                release.set()
            await app.workers.wait_for_complete()
            assert app.snapshot.demo == "READY"
            assert app.query_one("#backup", Button).disabled
            assert not app.query_one("#stop_demo", Button).disabled

    asyncio.run(exercise())


def test_TUI_016_revalidate_before_action_and_recover(monkeypatch):
    async def exercise():
        monkeypatch.setattr(tui, "probe", lambda: ready_state())
        runner = Mock(return_value="Completado")
        monkeypatch.setattr(tui, "perform", runner)
        app = tui.DemoControlApp()
        async with app.run_test(size=(120, 40)) as pilot:
            await app.workers.wait_for_complete()
            monkeypatch.setattr(tui, "probe", lambda: ready_state(demo="READY"))
            await pilot.click("#backup")
            await app.workers.wait_for_complete()
            assert runner.call_args.args[1].demo == "READY"
            assert not app.busy
            runner.side_effect = tui.PreviewError("BLOCKED")
            await pilot.click("#stop_demo")
            await app.workers.wait_for_complete()
            assert not app.busy
            runner.side_effect = ValueError("private-value")
            await pilot.click("#stop_demo")
            await app.workers.wait_for_complete()
            assert not app.busy
            monkeypatch.setattr(tui, "probe", Mock(side_effect=ValueError("private-value")))
            await app.refresh_status()
            assert app.snapshot.demo == "UNKNOWN"

    asyncio.run(exercise())


def test_TUI_018_operation_lock_blocks_mutations(probe_setup, monkeypatch):
    monkeypatch.setattr(tui, "operation_available", lambda: False)
    assert tui.probe().allowed() == {"close", "export_users"}


def test_TUI_019_operation_lock_probe(monkeypatch):
    monkeypatch.setattr(tui, "operation_lock", lambda: nullcontext())
    assert tui.operation_available()
    monkeypatch.setattr(tui, "operation_lock", Mock(side_effect=tui.PreviewError("busy")))
    assert not tui.operation_available()


def test_TUI_020_resource_guards_keep_stop_available(probe_setup, monkeypatch):
    monkeypatch.setattr(
        tui, "resources", lambda **kwargs: {"memory_available_bytes": 1, "disk_free_bytes": 1}
    )
    state = tui.probe()
    assert not state.allowed().intersection({"build_demo", "start_demo", "backup"})
    assert "stop_demo" in replace(state, demo="READY").allowed()


def test_TUI_017_real_bat_from_unrelated_directory(tmp_path):
    if sys.platform != "win32":
        pytest.skip("Windows launcher")
    environment = tui.os.environ.copy()
    environment["ASTRONEXUS_NO_PAUSE"] = "1"
    result = subprocess.run(
        ["cmd.exe", "/d", "/c", str(tui.ROOT / "control_tui.bat"), "--smoke-test"],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        timeout=60,
    )
    assert result.returncode == 0
    assert b"TUI_SMOKE_TEST_PASS" in result.stdout
