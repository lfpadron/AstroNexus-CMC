"""Exercise real LAN HTTP ingress without logging credentials, cookies or bodies."""

import http.client
import json
import re
import sys
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import urlencode, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import preview_lan
from scripts.evidence import evidence_path
from scripts.preview_state import PRIVATE, reference, write_json


def main() -> None:
    origin = preview_lan.origin(PRIVATE, reference()["origin"])
    address = urlsplit(origin)
    rows = []

    def request(identifier, path, expected, *, method="GET", headers=None, body=None):
        connection = http.client.HTTPConnection(address.hostname, address.port, timeout=10)
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        content = response.read()
        values = dict((key.lower(), value) for key, value in response.getheaders())
        connection.close()
        rows.append(
            {
                "id": identifier,
                "path": path,
                "expected": expected,
                "observed": response.status,
                "status": "PASS" if response.status == expected else "FAIL",
            }
        )
        assert response.status == expected, identifier
        return values, content

    try:
        request("NET-HTTP-001", "/", 200)
        request("NET-HTTP-002", "/api/v1/health/ready/", 200)
        request("NET-HTTP-003", "/", 400, headers={"Host": "evil.example.test"})
        request("NET-HTTP-004", "/", 400, headers={"Host": address.hostname})
        for index, path in enumerate(("/.env", "/private/", "/backups/", "/admin/"), 5):
            request(f"NET-HTTP-{index:03}", path, 404)
        headers, content = request("NET-HTTP-009", "/portal/login/", 200)
        cookie = SimpleCookie(headers["set-cookie"])
        token = re.search(rb'name="csrfmiddlewaretoken" value="([^"]+)"', content)[1].decode()
        body = urlencode({"csrfmiddlewaretoken": token})
        protected = {
            "Cookie": "csrftoken=" + cookie["csrftoken"].value,
            "Content-Type": "application/x-www-form-urlencoded",
        }
        request(
            "NET-HTTP-010",
            "/portal/login/",
            403,
            method="POST",
            body=body,
            headers={**protected, "Origin": "http://evil.example.test"},
        )
        request(
            "NET-HTTP-011",
            "/portal/login/",
            200,
            method="POST",
            body=body,
            headers={**protected, "Origin": origin},
        )
        headers, _ = request(
            "NET-HTTP-012",
            "/portal/",
            302,
            headers={"X-Forwarded-Host": "evil.example.test", "X-Forwarded-Proto": "https"},
        )
        assert "evil" not in headers.get("location", "")
    finally:
        write_json(
            evidence_path("network-http.json"),
            {
                "command": "uv run python tests/validate_preview_lan.py",
                "checks": rows,
                "origin": origin,
                "physical_device": "NOT RUN",
                "scope": "Real HTTP through the host LAN IP; not a physical remote device test",
            },
        )
    print(json.dumps({"status": "PASS", "checks": len(rows), "origin": origin}))


if __name__ == "__main__":
    main()
