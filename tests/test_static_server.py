from collections.abc import Iterator
from functools import partial
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread

import pytest

from infrastructure.containers.serve_static import StaticHandler


@pytest.fixture
def static_server(tmp_path: Path) -> Iterator[tuple[HTTPConnection, Path]]:
    (tmp_path / "index.html").write_text("<h1>Inicio sintético</h1>", encoding="utf-8")
    (tmp_path / "404.html").write_text("<h1>Página no encontrada</h1>", encoding="utf-8")
    (tmp_path / "assets").mkdir()
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(StaticHandler, directory=str(tmp_path)))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    client = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
    yield client, tmp_path
    client.close()
    server.shutdown()
    server.server_close()
    thread.join(timeout=5)


def test_HP_static_success_and_headers(static_server: tuple[HTTPConnection, Path]) -> None:
    client, _ = static_server
    client.request("GET", "/")
    response = client.getresponse()
    assert response.status == 200
    assert response.getheader("X-Content-Type-Options") == "nosniff"
    assert response.getheader("Referrer-Policy") == "no-referrer"
    assert "sintético" in response.read().decode()


@pytest.mark.parametrize("method", ["GET", "HEAD"])
def test_HP_013_custom_404(static_server: tuple[HTTPConnection, Path], method: str) -> None:
    client, _ = static_server
    client.request(method, "/missing/")
    response = client.getresponse()
    assert response.status == 404
    assert response.getheader("Content-Type") == "text/html; charset=utf-8"
    body = response.read()
    assert ("Página no encontrada" in body.decode()) if method == "GET" else body == b""


def test_HP_no_directory_listing(static_server: tuple[HTTPConnection, Path]) -> None:
    client, _ = static_server
    client.request("GET", "/assets/")
    response = client.getresponse()
    assert response.status == 404
    assert b"Directory listing" not in response.read()


def test_HP_server_rejects_unsupported_method(static_server: tuple[HTTPConnection, Path]) -> None:
    client, _ = static_server
    client.request("POST", "/")
    response = client.getresponse()
    assert response.status == 501
    response.read()
