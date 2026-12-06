"""Local synthetic validation harness; no production account provisioning."""


def main() -> None:
    import json
    import os
    import statistics
    import sys
    import threading
    import time
    from concurrent.futures import ThreadPoolExecutor
    from pathlib import Path
    from uuid import UUID

    root = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(root), str(root / "backend")]
    ref = json.loads((root / ".cache/f12-active-demo.json").read_text())
    directory = Path(ref["directory"])
    os.environ["DATABASE_NAME"] = ref["database"]
    os.environ["IDENTITY_PRIVATE_ROOT"] = str(directory / "private")
    os.environ["IDENTITY_KEY_FILE"] = str(directory / "key/primary.key")
    os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.development"
    import django

    django.setup()
    import psutil
    import pyotp
    from apps.core.models import User
    from apps.identity import real_estate
    from apps.identity.accounts import password_login
    from apps.identity.administrators import administrative_status
    from apps.identity.authorization import require_permission
    from apps.identity.mfa import verify_factor
    from apps.identity.models import InstitutionMembership
    from django.contrib.auth.hashers import check_password, make_password

    from scripts.evidence import evidence_path
    from tests.identity_helpers import context_for

    fixture = json.loads((directory / "browser-fixture.json").read_text())
    user = User.objects.get(id=fixture["users"]["admin"]["id"])
    context = context_for(user, InstitutionMembership.objects.get(user=user), mfa=True)
    metrics = {}

    def measure(name, function, n=3):
        times = []
        result = None
        for _ in range(n):
            start = time.perf_counter()
            result = function()
            times.append((time.perf_counter() - start) * 1000)
        metrics[name] = {
            "samples": n,
            "median_ms": round(statistics.median(times), 3),
            "max_ms": round(max(times), 3),
        }
        return result

    password = fixture["users"]["owner"]["password"]
    encoded = measure("argon2id_hash", lambda: make_password(password))
    assert measure("argon2id_verify", lambda: check_password(password, encoded))
    for role in ["doctor", "committee", "publisher"]:
        account = fixture["users"][role]
        measure(
            "login_" + role,
            lambda account=account: password_login(
                account["email"], account["password"], origin="performance-local"
            ),
            1,
        )
    for role in ["admin2", "admin3"]:
        account = fixture["users"][role]
        measure(
            "mfa_" + role,
            lambda account=account: verify_factor(
                UUID(account["id"]), pyotp.TOTP(account["secret"]).now(), origin="performance-local"
            ),
            1,
        )
    measure("authorization", lambda: require_permission(context, "real_estate.view"), 20)
    measure(
        "users_list",
        lambda: (
            require_permission(context, "identity.view_users"),
            list(
                InstitutionMembership.objects.filter(
                    institution_id=context.institution_id
                ).select_related("user__profile")[:25]
            ),
        ),
    )
    measure("catalog_list", lambda: list(real_estate.scoped_query(context, "office")[:25]))
    measure("administrative_calendar", lambda: administrative_status(context))
    building_id = UUID(fixture["building_id"])
    data = (directory / "performance.xlsx").read_bytes()
    receipt = measure(
        "excel_dry_run_250", lambda: real_estate.prepare_import(context, building_id, data)
    )
    measure("excel_apply_250", lambda: real_estate.apply_review(context, receipt.id), 1)
    measure("excel_export", lambda: real_estate.export(context, building_id))
    process = psutil.Process()
    baseline = process.memory_info().rss
    peak = [baseline]
    stop = threading.Event()

    def monitor():
        while not stop.wait(0.01):
            peak[0] = max(peak[0], process.memory_info().rss)

    thread = threading.Thread(target=monitor)
    thread.start()
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            start = time.perf_counter()
            results = list(pool.map(make_password, [password, password]))
            assert len(results) == 2
            metrics["argon2id_two_concurrent"] = {
                "workers": 2,
                "elapsed_ms": round((time.perf_counter() - start) * 1000, 3),
            }
    finally:
        stop.set()
        thread.join()
    result = {
        "status": "PASS",
        "kind": "local_lab_not_capacity_certification",
        "metrics": metrics,
        "memory": {
            "process_baseline_rss_bytes": baseline,
            "peak_rss_bytes": peak[0],
            "available_host_bytes": psutil.virtual_memory().available,
            "sample_interval_ms": 10,
        },
        "argon2": {"time_cost": 2, "memory_cost_kib": 102400, "parallelism": 8},
        "dataset": {"users": 15, "excel_rows": 250},
        "limits": [
            "Muestras pequeñas; no se estima percentil 95.",
            "Sin carga productiva ni garantía de capacidad.",
            "Concurrencia máxima de dos en este equipo.",
        ],
    }
    path = evidence_path("performance.json")
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({"status": "PASS", "report": str(path.relative_to(root))}))


if __name__ == "__main__":
    main()
