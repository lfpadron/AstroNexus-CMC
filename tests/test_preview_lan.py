"""HTTP test mode confines ingress and manages only its own forwarding process."""

import asyncio
import importlib
import ipaddress
import os
import socket
from contextlib import suppress
from types import SimpleNamespace
from unittest.mock import Mock

import psutil
import pytest
from django.core.exceptions import ImproperlyConfigured

from scripts import preview_lan as lan


@pytest.fixture
def private(tmp_path, monkeypatch):
    monkeypatch.setattr(lan, "private_directory", lambda p: p.mkdir(parents=True, exist_ok=True))
    return tmp_path


@pytest.mark.parametrize("address", ["0.0.0.0", "127.0.0.1", "8.8.8.8", "::1", "*", "169.254.1.2"])
def test_LAN_001_reject_non_private_or_wildcard_addresses(address):
    with pytest.raises(ValueError):
        lan.private_address(address)


@pytest.mark.parametrize("address", ["192.168.1.80", "10.8.0.2", "172.16.3.5"])
def test_LAN_002_private_hosts_only(address):
    assert lan.private_address(address) == address


@pytest.mark.parametrize(
    "payload",
    [
        "broken",
        "[]",
        '{"mode":"production"}',
        '{"mode":"http-test","address":"192.168.1.80","network":"0.0.0.0/0"}',
        '{"mode":"http-test","address":"192.168.1.80","network":"192.168.2.0/24"}',
    ],
)
def test_LAN_003_invalid_configuration_is_closed(private, payload):
    (private / "lan.json").write_text(payload, encoding="utf-8")
    with pytest.raises(lan.PreviewError):
        lan.settings(private)


def test_LAN_004_exact_up_interface_mask(monkeypatch, private):
    monkeypatch.setattr(lan.psutil, "net_if_stats", lambda: {"wifi": SimpleNamespace(isup=True)})
    monkeypatch.setattr(
        lan.psutil,
        "net_if_addrs",
        lambda: {
            "wifi": [
                SimpleNamespace(
                    family=socket.AF_INET, address="192.168.1.80", netmask="255.255.255.0"
                )
            ]
        },
    )
    assert lan.enable(private, "192.168.1.80")["network"] == "192.168.1.0/24"
    assert lan.origin(private, "http://127.0.0.1:8080") == "http://192.168.1.80:8080"
    with pytest.raises(lan.PreviewError):
        lan.enable(private, "192.168.2.80")
    with pytest.raises(lan.PreviewError):
        lan.enable(private, "8.8.8.8")
    monkeypatch.setattr(lan.psutil, "net_if_stats", lambda: {"wifi": SimpleNamespace(isup=False)})
    with pytest.raises(lan.PreviewError):
        lan.local_network("192.168.1.80")
    lan.disable(private)
    assert lan.settings(private) == {} and lan.origin(private, "http://127.0.0.1:8080") == ""


def test_LAN_005_never_terminate_foreign_or_reused_pid(private):
    for created in (psutil.Process().create_time(), 0):
        lan.write_json(
            private / "lan-process.json", {"pid": os.getpid(), "created": created}, replace=True
        )
        assert lan.owned_process(private) is None
        lan.stop(private)


def test_LAN_006_real_forwarding_idempotence_shutdown_and_conflict(private):
    async def exercise():
        config = lan.enable(private)

        async def echo(reader, writer):
            data = await reader.readexactly(100000)
            writer.write(data)
            await writer.drain()
            writer.close()
            await writer.wait_closed()

        server = await asyncio.start_server(echo, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        origin = f"http://127.0.0.1:{port}"
        async with server:
            try:
                await asyncio.to_thread(lan.start, private, origin)
                process = lan.owned_process(private)
                assert process is not None
                await asyncio.to_thread(lan.start, private, origin)
                assert lan.owned_process(private).pid == process.pid
                reader, writer = await asyncio.open_connection(config["address"], port)
                writer.write(b"synthetic-" * 10000 + b"x" * 10000)
                await writer.drain()
                assert len(await asyncio.wait_for(reader.readexactly(100000), 5)) == 100000
                writer.close()
                await writer.wait_closed()
            finally:
                await asyncio.to_thread(lan.stop, private)
            assert lan.owned_process(private) is None
            with socket.socket() as occupied:
                occupied.bind((config["address"], port))
                occupied.listen()
                with pytest.raises(lan.PreviewError, match="puerto LAN"):
                    await asyncio.to_thread(lan.start, private, origin)
                assert occupied.fileno() >= 0
            await asyncio.to_thread(lan.disable, private)
            await asyncio.to_thread(lan.start, private, origin)
            assert lan.owned_process(private) is None

    asyncio.run(exercise())


@pytest.mark.parametrize("peer,active_count", [("192.168.2.3", 0), ("192.168.1.5", 32)])
def test_LAN_007_relay_rejects_other_subnets_and_excess_connections(
    monkeypatch, peer, active_count
):
    async def exercise():
        writer = Mock()
        writer.get_extra_info.return_value = (peer, 12345)
        connect = Mock()
        monkeypatch.setattr(lan.asyncio, "open_connection", connect)
        await lan.relay(
            asyncio.StreamReader(),
            writer,
            network=ipaddress.IPv4Network("192.168.1.0/24"),
            port=8080,
            active=set(range(active_count)),
        )
        connect.assert_not_called()
        writer.close.assert_called_once()

    asyncio.run(exercise())


def test_LAN_008_preview_hosts_preserve_csrf_and_production_separation(monkeypatch):
    from config.settings import base

    monkeypatch.setitem(base.DATABASES["default"], "NAME", "f3_demo_preview_synthetic")
    monkeypatch.setattr(base, "PORTAL_ORIGIN", "http://127.0.0.1:8080")
    monkeypatch.setenv("PREVIEW_LAN_HTTP_ADDRESS", "192.168.1.80")
    module = importlib.import_module("config.settings.preview")
    module = importlib.reload(module)
    assert module.ALLOWED_HOSTS == ["127.0.0.1", "192.168.1.80"]
    assert module.CSRF_TRUSTED_ORIGINS == [] and not module.USE_X_FORWARDED_HOST
    monkeypatch.setenv("PREVIEW_LAN_HTTP_ADDRESS", "*")
    with pytest.raises(ImproperlyConfigured):
        importlib.reload(module)
    monkeypatch.delenv("PREVIEW_LAN_HTTP_ADDRESS")
    assert importlib.reload(module).ALLOWED_HOSTS == ["127.0.0.1"]


def test_LAN_009_changed_network_cannot_start(private, monkeypatch):
    lan.write_json(
        private / "lan.json",
        {"mode": "http-test", "address": "192.168.1.80", "network": "192.168.1.0/24"},
    )
    monkeypatch.setattr(lan, "local_network", lambda address: "192.168.0.0/16")
    with pytest.raises(lan.PreviewError, match="red cambió"):
        lan.start(private, "http://127.0.0.1:8080")
    with pytest.raises(lan.PreviewError):
        asyncio.run(lan.serve(private, 8080))


@pytest.mark.parametrize("upstream_available", [True, False])
def test_LAN_010_stream_forwarding_and_unavailable_upstream(private, upstream_available):
    async def exercise():
        config = lan.enable(private)
        payload = b"synthetic test data " * 10000

        async def echo(reader, writer):
            data = await reader.readexactly(len(payload))
            writer.write(data)
            await writer.drain()
            writer.close()
            await writer.wait_closed()

        server = await asyncio.start_server(echo, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        if not upstream_available:
            server.close()
            await server.wait_closed()
        task = asyncio.create_task(lan.serve(private, port))
        try:
            async with asyncio.timeout(10):
                while not (private / "lan-ready.json").exists():
                    if task.done():
                        await task
                    await asyncio.sleep(0.01)
                reader, writer = await asyncio.open_connection(config["address"], port)
                if upstream_available:
                    writer.write(payload)
                    await writer.drain()
                    assert await reader.readexactly(len(payload)) == payload
                assert await reader.read() == b""
                writer.close()
                await writer.wait_closed()
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
            server.close()
            await server.wait_closed()

    asyncio.run(exercise())
