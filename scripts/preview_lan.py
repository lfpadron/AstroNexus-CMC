"""Opt-in synthetic HTTP LAN access through a bounded, project-owned TCP relay."""

from __future__ import annotations

import argparse
import asyncio
import ipaddress
import json
import os
import socket
import subprocess
import sys
import time
from contextlib import suppress
from pathlib import Path
from urllib.parse import urlsplit

import psutil

from scripts.preview_state import ROOT, PreviewError, private_directory, write_json

PRIVATE_NETWORKS = tuple(
    ipaddress.IPv4Network(value) for value in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
)


def private_address(value: str) -> str:
    address = ipaddress.IPv4Address(value)
    if not any(address in network for network in PRIVATE_NETWORKS):
        raise ValueError("An RFC1918 IPv4 address is required")
    return str(address)


def local_network(address: str) -> str:
    """Use the actual mask of an up interface, never an inferred broad network."""
    private_address(address)
    stats = psutil.net_if_stats()
    for name, addresses in psutil.net_if_addrs().items():
        if name not in stats or not stats[name].isup:
            continue
        for item in addresses:
            if item.family == socket.AF_INET and item.address == address and item.netmask:
                network = ipaddress.IPv4Network(f"{address}/{item.netmask}", strict=False)
                if any(network.subnet_of(allowed) for allowed in PRIVATE_NETWORKS):
                    return str(network)
    raise PreviewError("La dirección LAN ya no pertenece a una interfaz privada activa.")


def settings(private: Path) -> dict[str, str]:
    path = private / "lan.json"
    if not path.exists():
        return {}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        if value == {"mode": "loopback"}:
            return {}
        if value["mode"] != "http-test":
            raise ValueError("Invalid mode")
        address = private_address(value["address"])
        network = ipaddress.IPv4Network(value["network"])
        if address != value["address"] or ipaddress.IPv4Address(address) not in network:
            raise ValueError("Invalid address")
        if not any(network.subnet_of(allowed) for allowed in PRIVATE_NETWORKS):
            raise ValueError("Invalid network")
        return {"mode": "http-test", "address": address, "network": str(network)}
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise PreviewError("Configuración LAN inválida; use lan-disable o lan-enable.") from exc


def enable(private: Path, address: str | None = None) -> dict[str, str]:
    if not address:
        # UDP connect selects a local route without transmitting packets to this reserved IP.
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as route:
            route.connect(("192.0.2.1", 9))
            address = str(route.getsockname()[0])
    try:
        network = local_network(address)
    except ValueError as exc:
        raise PreviewError("Indique una IPv4 privada de esta computadora con --address.") from exc
    value = {"mode": "http-test", "address": address, "network": network}
    private_directory(private)
    write_json(private / "lan.json", value, replace=True)
    return value


def origin(private: Path, local_origin: str) -> str:
    value = settings(private)
    return f"http://{value['address']}:{urlsplit(local_origin).port}" if value else ""


def owned_process(private: Path) -> psutil.Process | None:
    path = private / "lan-process.json"
    if not path.exists():
        return None
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        process = psutil.Process(value["pid"])
        expected = ["-m", "scripts.preview_lan", "--private", str(private.resolve())]
        command = process.cmdline()
        if process.create_time() == value["created"] and command[1:5] == expected:
            return process
    except OSError, ValueError, KeyError, TypeError, psutil.Error:
        pass
    return None


def stop(private: Path) -> None:
    process = owned_process(private)
    if process:
        try:
            process.terminate()
            process.wait(timeout=5)
        except psutil.NoSuchProcess:
            pass
        except psutil.Error as exc:
            raise PreviewError("No se pudo detener el acceso LAN de este proyecto.") from exc


def disable(private: Path) -> None:
    stop(private)
    private_directory(private)
    write_json(private / "lan.json", {"mode": "loopback"}, replace=True)


def terminate_launcher(child: subprocess.Popen[bytes]) -> None:
    """Also close the Windows venv redirector's interpreter, when present."""
    try:
        processes = psutil.Process(child.pid).children(recursive=True)
    except psutil.NoSuchProcess:
        processes = []
    for process in reversed(processes):
        with suppress(psutil.NoSuchProcess):
            process.terminate()
    if child.poll() is None:
        child.terminate()
    child.wait(timeout=5)


def start(private: Path, local_origin: str) -> None:
    value = settings(private)
    if not value:
        stop(private)
        return
    if local_network(value["address"]) != value["network"]:
        raise PreviewError("La red cambió. Detenga la demo y repita lan-enable --http-test.")
    port = urlsplit(local_origin).port
    assert port is not None
    record = private / "lan-process.json"
    process = owned_process(private)
    if process and json.loads(record.read_text(encoding="utf-8")).get("origin") == origin(
        private, local_origin
    ):
        return
    stop(private)
    # A Windows process binds the exact LAN IP and relays only to Nginx's loopback port.
    # This avoids global WSL portproxy rules and leaves Podman/backend/database private.
    child = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "scripts.preview_lan",
            "--private",
            str(private.resolve()),
            "--port",
            str(port),
        ],
        cwd=ROOT,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )
    try:
        created = psutil.Process(child.pid).create_time()
        write_json(
            record,
            {"pid": child.pid, "created": created, "origin": origin(private, local_origin)},
            replace=True,
        )
    except OSError, psutil.Error:
        terminate_launcher(child)
        raise
    for _ in range(50):
        if child.poll() is not None:
            raise PreviewError("No se pudo abrir el puerto LAN; revise la interfaz y el puerto.")
        try:
            ready = json.loads((private / "lan-ready.json").read_text(encoding="utf-8"))
            server = psutil.Process(ready["pid"])
            descendants = [child.pid] + [
                item.pid for item in psutil.Process(child.pid).children(recursive=True)
            ]
            if (
                server.pid in descendants
                and server.create_time() == ready["created"]
                and ready["port"] == port
            ):
                write_json(
                    record,
                    {
                        "pid": server.pid,
                        "created": server.create_time(),
                        "origin": origin(private, local_origin),
                    },
                    replace=True,
                )
                return
        except OSError, ValueError, KeyError, TypeError, psutil.Error:
            pass
        time.sleep(0.1)
    terminate_launcher(child)
    raise PreviewError("El acceso LAN no quedó disponible; la demo local se conserva.")


async def relay(
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
    *,
    network: ipaddress.IPv4Network,
    port: int,
    active: set[asyncio.Task[None]],
) -> None:
    peer = writer.get_extra_info("peername")
    task = asyncio.current_task()
    upstream: asyncio.StreamWriter | None = None
    transfers: list[asyncio.Task[None]] = []
    try:
        if not peer or ipaddress.ip_address(peer[0]) not in network or len(active) >= 32:
            return
        assert task is not None
        active.add(task)

        async def copy(source: asyncio.StreamReader, target: asyncio.StreamWriter) -> None:
            while data := await asyncio.wait_for(source.read(65536), timeout=60):
                target.write(data)
                await target.drain()

        async with asyncio.timeout(300):
            remote, upstream = await asyncio.open_connection("127.0.0.1", port)
            transfers = [
                asyncio.create_task(copy(reader, upstream)),
                asyncio.create_task(copy(remote, writer)),
            ]
            await asyncio.wait(transfers, return_when=asyncio.FIRST_COMPLETED)
    except OSError, TimeoutError, ValueError:
        pass  # No request contents, headers, cookies or credentials are logged.
    finally:
        for transfer in transfers:
            transfer.cancel()
        await asyncio.gather(*transfers, return_exceptions=True)
        for stream in (writer, upstream):
            if stream:
                stream.close()
        if task:
            active.discard(task)


async def serve(private: Path, port: int) -> None:
    value = settings(private)
    if not value or local_network(value["address"]) != value["network"]:
        raise PreviewError("La interfaz LAN cambió.")
    active: set[asyncio.Task[None]] = set()
    network = ipaddress.IPv4Network(value["network"])

    async def accept(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        await relay(reader, writer, network=network, port=port, active=active)

    server = await asyncio.start_server(accept, value["address"], port, family=socket.AF_INET)
    async with server:
        write_json(
            private / "lan-ready.json",
            {"pid": os.getpid(), "created": psutil.Process().create_time(), "port": port},
            replace=True,
        )
        await server.serve_forever()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--private", type=Path, required=True)
    parser.add_argument("--port", type=int, required=True)
    arguments = parser.parse_args()
    if not 1024 <= arguments.port <= 65535:
        raise PreviewError("Puerto LAN inválido.")
    asyncio.run(serve(arguments.private, arguments.port))


if __name__ == "__main__":
    main()
