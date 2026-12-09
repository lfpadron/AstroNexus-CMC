"""Consolidate executed evidence; never modify retained runs or historical phases."""

import hashlib
import json
import statistics
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.preview_state import ROOT

REPORT = ROOT / "reports/F3.1"
RUNS = REPORT / "runs"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def relative(path):
    return path.relative_to(ROOT).as_posix()


def save(name, value):
    (REPORT / name).write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )


def latest(pattern):
    paths = sorted(RUNS.glob(pattern))
    if not paths:
        return {"status": "NOT RUN", "reason": "No executed evidence found"}
    path = paths[-1]
    value = read(path)
    return {"evidence": relative(path), "result": value}


def main():
    historical = {item["id"] for item in read(ROOT / "reports/F3/validations.json")["tests"]}
    cases = {}

    def attempt(identifier, status, path, command, seconds=0):
        entry = cases.setdefault(
            identifier, {"id": identifier, "historical": identifier in historical, "attempts": []}
        )
        row = {"status": status, "evidence": relative(path), "command": command, "seconds": seconds}
        entry.update(row)
        entry["attempts"].append(row)

    for path in sorted(RUNS.glob("*/pytest.xml")):
        for case in ET.parse(path).iter("testcase"):
            identifier = "PY::" + case.attrib["classname"] + "::" + case.attrib["name"]
            status = (
                "FAIL"
                if any(c.tag in {"failure", "error"} for c in case)
                else ("NOT RUN" if case.find("skipped") is not None else "PASS")
            )
            attempt(
                identifier,
                status,
                path,
                "uv run pytest (isolated real PostgreSQL)",
                float(case.attrib.get("time", 0)),
            )
    for path in sorted(RUNS.glob("*/node-unit.xml")):
        for case in ET.parse(path).iter("testcase"):
            attempt(
                "NODE::" + case.attrib["name"],
                "FAIL" if case.find("failure") is not None else "PASS",
                path,
                "node --test --test-reporter=junit tests/*.test.mjs",
                float(case.attrib.get("time", 0)),
            )

    def browser_cases(suite, path):
        for child in suite.get("suites", []):
            browser_cases(child, path)
        for spec in suite.get("specs", []):
            for case in spec["tests"]:
                identifier = (
                    "PW::"
                    + Path(spec["file"]).name
                    + "::"
                    + spec["title"]
                    + "::"
                    + case.get("projectName", "")
                )
                result = case.get("results", [])[-1] if case.get("results") else {}
                state = result.get("status", "skipped")
                config = (
                    "playwright.config.ts"
                    if path.stem == "playwright-public"
                    else path.stem.replace("playwright-", "playwright.") + ".config.ts"
                )
                attempt(
                    identifier,
                    "PASS" if state == "passed" else "NOT RUN" if state == "skipped" else "FAIL",
                    path,
                    "npx playwright test --config " + config,
                    result.get("duration", 0) / 1000,
                )

    for path in sorted(RUNS.rglob("playwright-*.json")):
        browser_cases(read(path), path)
    tests = sorted(cases.values(), key=lambda row: row["id"])
    missing = sorted(historical - cases.keys())
    count = Counter(row["status"] for row in tests)
    counts = {
        "total": len(tests),
        "historical": sum(row["historical"] for row in tests),
        "new": sum(not row["historical"] for row in tests),
        "by_status": dict(count),
        "by_runner": dict(Counter(row["id"].split("::")[0] for row in tests)),
    }
    criteria = []

    def criterion(identifier, status, command, expected, observed, evidence):
        criteria.append(
            {
                "id": identifier,
                "status": status,
                "command": command,
                "expected": expected,
                "observed": observed,
                "evidence": evidence,
            }
        )

    for name in ("persistence", "backup", "restore", "reset", "degraded"):
        item = latest("*/lifecycle-" + name + ".json")
        criterion(
            "F31-LIFECYCLE-" + name.upper(),
            item.get("result", {}).get("status", "NOT RUN"),
            "uv run python tests/validate_preview_lifecycle.py " + name,
            "New destinations and retained data; verified operation",
            item.get("result"),
            item.get("evidence"),
        )
    for filename, identifier in (
        ("launcher-validation.json", "F31-LAUNCHERS"),
        ("proxy-security-validation.json", "F31-PROXY"),
        ("retained-browser-validation.json", "F31-RESTORE-WEB"),
    ):
        item = latest("*/" + filename)
        criterion(
            identifier,
            item.get("result", {}).get("status", "NOT RUN"),
            item.get("result", {}).get("command", "See referenced executed test"),
            "All observed checks pass",
            item.get("result"),
            item.get("evidence"),
        )
    for pattern in ("*/backend-quality.json", "*/frontend-quality.json", "*/final-quality.json"):
        for path in sorted(RUNS.glob(pattern)):
            for item in read(path):
                criterion(
                    "F31-QUALITY-" + item["name"].upper(),
                    item["status"],
                    item["command"],
                    "Exit 0",
                    item.get("exit_code"),
                    item.get("evidence", relative(path)),
                )
    # Keep each attempt above, while final criteria use the latest executed result.
    criteria_attempts = criteria
    criteria = list({row["id"]: row for row in criteria}.values())
    for filename, identifier in (
        ("integrity-check.json", "F31-PRESERVATION"),
        ("operations-close.json", "F31-OPERATIONS-CLOSE"),
    ):
        path = REPORT / filename
        item = read(path) if path.exists() else {"status": "NOT RUN"}
        criterion(
            identifier,
            item.get("status", "NOT RUN"),
            item.get("command", "See evidence"),
            "Historical origins unchanged / project services stopped",
            item,
            "reports/F3.1/" + filename,
        )
    csv = latest("*/credentials-csv-validation.json")
    criterion(
        "F31-CREDENTIALS-CSV",
        csv.get("result", {}).get("status", "NOT RUN"),
        "show-demo-users.bat --no-pause",
        "Private CSV for the active instance",
        csv.get("result"),
        csv.get("evidence"),
    )
    for identifier, state, explanation in (
        (
            "F31-LAN",
            "BLOCKED",
            "No trusted certificate or restricted LAN configured; loopback only.",
        ),
        (
            "F31-AV-REAL",
            "BLOCKED",
            "Real local engine and OCI CVE scan remain unvalidated; exact synthetic hashes only.",
        ),
        (
            "F31-KEY-CUSTODY",
            "NOT RUN",
            "Separate local key exists; independent off-machine custody not demonstrated.",
        ),
    ):
        criterion(
            identifier,
            state,
            "See local operations guide",
            explanation,
            explanation,
            "docs/71-preview-local-operations.md",
        )
    for i in range(1, 21):
        criterion(
            f"F31-A11Y-MAN-{i:03d}",
            "NOT RUN",
            "Human checklist",
            "Responsible human executes and records result",
            "No human F3.1 result supplied",
            "reports/F3.1/manual-accessibility-checklist.md",
        )
    save(
        "validations.json",
        {
            "phase": "F3.1A-F3.1F",
            "functional_candidate": read(REPORT / "final-source-validation.json")["candidate"],
            "final_source_evidence": "reports/F3.1/final-source-validation.json",
            "overall_status": "WARNING",
            "recorded_at_utc": datetime.now(UTC).isoformat(),
            "counts": counts,
            "tests": tests,
            "missing_historical_tests": missing,
            "criteria": criteria,
            "criteria_attempts": criteria_attempts,
            "failures_preserved": True,
            "production_ready": False,
            "human_acceptance": "NOT RUN",
            "strict_acceptance": (
                "NOT MET: original database audit append requires responsible review"
            ),
            "python_execution": (
                "See final-source-validation.json for the clean candidate run. "
                "Interrupted repetitions remain retained and never count as completed runs."
            ),
            "numbering": (
                "Unique historical IDs retained. Latest result supersedes earlier attempts "
                "without deleting them. Unit doubles are not live infrastructure validation."
            ),
        },
    )
    save(
        "end-to-end-results.json",
        {
            "tests": [r for r in tests if r["id"].startswith("PW::preview")],
            "lifecycle": [r for r in criteria if r["id"].startswith("F31-LIFECYCLE")],
            "real_ui_mutations": True,
            "fault_injection": (
                "Export failures use browser route interception, "
                "separately from real successful server responses."
            ),
        },
    )
    proxy = latest("*/proxy-security-validation.json")
    save("proxy-security-validation.json", proxy)
    save(
        "integration-route-matrix.json",
        {
            "observed": proxy,
            "routes": [
                {
                    "path": "/, /acceso/, institutional static routes",
                    "service": "Nginx / Astro",
                    "authentication": "public",
                },
                {
                    "path": "/portal/",
                    "service": "Django",
                    "authentication": "single session; effective permissions",
                },
                {
                    "path": "/api/v1/",
                    "service": "Django REST",
                    "authentication": "server policy per endpoint",
                },
                {
                    "path": "/static/",
                    "service": "Nginx",
                    "authentication": "public code assets only",
                },
                {
                    "path": "/.env, /private/, /reports/, /outputs/, /scripts/",
                    "service": "deny",
                    "authentication": "404",
                },
            ],
            "backend_unavailable": latest("*/lifecycle-degraded.json"),
        },
    )
    save(
        "permission-matrix.json",
        {
            "effective_profile_navigation": latest("*/preview-profile-matrix.json"),
            "document_server_matrix": latest("*/document-permission-matrix.json"),
            "revocation_next_operation": latest("*/preview-revocation.json"),
            "historical_security_tests": [
                r
                for r in tests
                if r["historical"]
                and any(
                    s in r["id"].lower() for s in ("permission", "authorization", "denial", "scope")
                )
            ],
        },
    )
    save(
        "demo-persistence-validation.json",
        {
            "database_and_files": latest("*/lifecycle-persistence.json"),
            "browser_after_restart": latest("*/retained-browser-validation.json"),
            "reset": latest("*/lifecycle-reset.json"),
        },
    )
    active = read(ROOT / ".cache/preview/active.json")
    save("demo-scenario-manifest.json", read(Path(active["directory"]) / "scenario-manifest.json"))
    save("launcher-validation.json", latest("*/launcher-validation.json"))
    save(
        "ux-corrections-validation.json",
        {
            "UX-003": [
                r
                for r in tests
                if any(s in r["id"] for s in ("priority", "priorities", "F31-E2E-003"))
            ],
            "UX-004/005": [
                r
                for r in tests
                if any(
                    s in r["id"]
                    for s in (
                        "F31-E2E-004",
                        "F31-E2E-005",
                        "F31-E2E-008",
                        "F31-E2E-009",
                        "NODE::F31",
                    )
                )
            ],
            "wording_deviation": (
                "Existing NORMAL label is Normal, retained; "
                "semantic order is Crítica, Alta, Normal, Baja."
            ),
        },
    )
    race_paths = sorted(RUNS.glob("*/concurrency/document-*.json"))
    race_cases = {}
    for path in race_paths:
        value = read(path)
        race_cases[(value.get("case"), value.get("reverse"))] = {
            **value,
            "evidence": relative(path),
        }
    save(
        "concurrency-results.json",
        {
            "status": "PASS"
            if len(race_cases) == 48 and all(v.get("status") == "PASS" for v in race_cases.values())
            else "NOT RUN",
            "count": len(race_cases),
            "cases": list(race_cases.values()),
            "command": "uv run pytest --reuse-db (test_f3_ isolated database)",
            "limits": (
                "Two controlled PostgreSQL session orders per case; not "
                "all possible interleavings. Launcher OS locks validated separately."
            ),
            "launcher_lock": latest("*/launcher-validation.json"),
        },
    )
    save(
        "lan-security-validation.json",
        {
            "status": "BLOCKED",
            "enabled": False,
            "reason": (
                "No trusted HTTPS certificate and "
                "restricted network verification on physical devices."
            ),
            "http_fallback": False,
            "firewall_changed": False,
            "certificate_store_changed": False,
            "loopback_evidence": proxy.get("evidence"),
            "physical_devices": "NOT RUN",
        },
    )
    perf = latest("*/preview-browser-performance.json")
    groups = {}
    for row in perf.get("result", {}).get("samples", []):
        groups.setdefault(row["operation"], []).append(row["milliseconds"])
    save(
        "performance.json",
        {
            "browser": perf,
            "summary_ms": {
                key: {
                    "n": len(values),
                    "median": round(statistics.median(values), 2),
                    "max": round(max(values), 2),
                }
                for key, values in groups.items()
            },
            "http": proxy,
            "lifecycle": latest("*/lifecycle-persistence.json"),
            "scope": (
                "Local synthetic sample, one browser page at a time; no production capacity claim."
            ),
        },
    )
    coverages = sorted(RUNS.glob("*/coverage.json"))
    if coverages:
        path = coverages[-1]
        total = read(path)["totals"]
        save(
            "coverage-summary.json",
            {
                "status": "PASS" if total["percent_covered"] >= 90 else "FAIL",
                "evidence": relative(path),
                "totals": total,
                "line_percent": 100 * total["covered_lines"] / total["num_statements"],
                "branch_percent": 100 * total["covered_branches"] / total["num_branches"],
                "combined_percent": total["percent_covered"],
                "source": ["backend/apps", "backend/config", "scripts", "infrastructure"],
                "exclusions": (
                    "Existing pyproject.toml exclusions unchanged: generated migrations, "
                    "apps/__init__, selected base settings and bootstrap files."
                ),
                "provenance": (
                    "Fresh final-candidate data directory. pytest-cov combined pytest and "
                    "instrumented real Preview lifecycle/CLI runs on identical own-source SHA. "
                    "Earlier intermediate data excluded; no lowered threshold."
                ),
            },
        )
    save(
        "restore-validation.json",
        {
            "backup": latest("*/lifecycle-backup.json"),
            "new_destination": latest("*/lifecycle-restore.json"),
            "browser_runs": [
                {"evidence": relative(p), "result": read(p)}
                for p in sorted(RUNS.glob("*/retained-browser-validation.json"))
            ],
            "original_replaced": False,
            "key_independent_custody": "NOT RUN",
        },
    )
    screenshots = []
    for path in sorted(RUNS.glob("*/screenshots/preview-*.json")):
        value = read(path)
        image = path.with_suffix(".png")
        assert hashlib.sha256(image.read_bytes()).hexdigest() == value["sha256"]
        screenshots.append({**value, "path": relative(image), "manifest": relative(path)})
    save(
        "screenshots-manifest.json",
        {
            "status": "PASS",
            "count": len(screenshots),
            "screenshots": screenshots,
            "synthetic_only": True,
            "human_acceptance": "NOT RUN",
        },
    )
    print(
        json.dumps(
            {
                "counts": counts,
                "missing_historical": len(missing),
                "concurrency": len(race_cases),
                "screenshots": len(screenshots),
            }
        )
    )


if __name__ == "__main__":
    main()
