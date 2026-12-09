"""Observed HTTP checks on the single loopback ingress; no credentials in evidence."""

import http.client
import json
import statistics
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.evidence import evidence_path
from scripts.preview_state import reference, resources, write_json


def main() -> None:
    value = reference()
    origin = urlsplit(value["origin"])
    rows = []

    def check(
        identifier: str,
        path: str,
        expected: set[int],
        *,
        headers: dict[str, str] | None = None,
        method: str = "GET",
    ) -> tuple[dict[str, str], bytes]:
        connection = http.client.HTTPConnection("127.0.0.1", origin.port, timeout=8)
        started = time.monotonic()
        connection.request(method, path, headers=headers or {})
        response = connection.getresponse()
        data = response.read()
        observed = dict((key.lower(), val) for key, val in response.getheaders())
        passed = response.status in expected
        rows.append(
            {
                "id": identifier,
                "path": path,
                "method": method,
                "expected": sorted(expected),
                "observed": response.status,
                "status": "PASS" if passed else "FAIL",
                "elapsed_ms": round((time.monotonic() - started) * 1000, 2),
                "no_traceback": b"Traceback" not in data,
            }
        )
        connection.close()
        assert passed, identifier
        return observed, data

    public, _ = check("F31-PROXY-001", "/", {200})
    assert (
        public.get("x-content-type-options") == "nosniff"
        and public.get("x-frame-options") == "DENY"
    )
    private, _ = check("F31-PROXY-002", "/portal/login/", {200})
    assert "no-store" in private.get("cache-control", "") and "script-src 'self'" in private.get(
        "content-security-policy", ""
    )
    cookie = private.get("set-cookie", "")
    assert "SameSite=Lax" in cookie and "Domain=" not in cookie
    check("F31-PROXY-003", "/portal", {308})
    check("F31-PROXY-004", "/api/v1/health/ready/", {200})
    module, _ = check("F31-PROXY-005", "/static/document-export.mjs", {200})
    assert "javascript" in module.get("content-type", "")
    check("F31-PROXY-006", "/", {400}, headers={"Host": "evil.example.test"})
    redirected, _ = check(
        "F31-PROXY-007",
        "/portal/",
        {302},
        headers={
            "Forwarded": "host=evil.example.test;proto=https",
            "X-Forwarded-Host": "evil.example.test",
            "X-Forwarded-Proto": "https",
            "X-Original-URL": "/private/",
        },
    )
    assert "evil" not in redirected.get("location", "")
    for index, path in enumerate(
        [
            "/.env",
            "/.git/config",
            "/private/",
            "/media/",
            "/backups/",
            "/reports/",
            "/outputs/",
            "/scripts/preview.py",
            "/infrastructure/",
            "/diagnostics/",
            "/demo/real-estate/",
            "/admin/",
            "/unknown-preview/",
            "/portal/login/?next=https://evil.example.test",
        ],
        10,
    ):
        check(f"F31-PROXY-{index:03}", path, {200} if "?next=" in path else {404})
    for index, path in enumerate(
        [
            "/%2e%2e/.env",
            "/portal/%2f../private/",
            "/portal/%5c../private/",
            "/portal/%252e%252e/",
            "/portal//login/",
        ],
        30,
    ):
        check(f"F31-PROXY-{index:03}", path, {400})
    for index, supplied in enumerate(
        [{}, {"Origin": "http://evil.example.test"}, {"Origin": "null"}], 40
    ):
        check(f"F31-PROXY-{index:03}", "/portal/login/", {403}, headers=supplied, method="POST")
    check(
        "F31-PROXY-043",
        "/portal/login/",
        {413},
        headers={"Content-Length": str(28 * 1024**2)},
        method="POST",
    )
    samples = []
    for _ in range(3):
        for path in ("/", "/portal/login/", "/api/v1/health/ready/"):
            check("F31-PERF-HTTP", path, {200})
            samples.append({"path": path, "milliseconds": rows[-1]["elapsed_ms"]})
    report = {
        "status": "PASS",
        "origin": value["origin"],
        "instance_id": value["instance_id"],
        "command": "uv run python tests/validate_preview_proxy.py",
        "checks": rows,
        "resources": resources(enforce=False),
        "cookie_scope": {
            "same_site": "Lax",
            "domain": "host-only",
            "transport": "HTTP loopback only",
        },
        "performance": [
            {
                "path": path,
                "rounds": 3,
                "median_ms": statistics.median(
                    s["milliseconds"] for s in samples if s["path"] == path
                ),
                "max_ms": max(s["milliseconds"] for s in samples if s["path"] == path),
            }
            for path in ("/", "/portal/login/", "/api/v1/health/ready/")
        ],
    }
    target = evidence_path("proxy-security-validation.json")
    write_json(target, report)
    print(json.dumps({"status": "PASS", "checks": len(rows), "report": str(target)}))


if __name__ == "__main__":
    main()
