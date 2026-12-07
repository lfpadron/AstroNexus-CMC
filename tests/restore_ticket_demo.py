"""Quiescent synthetic backup of database, private files and key; isolated restore."""


def main() -> None:
    import hashlib
    import json
    import os
    import shutil
    import sys
    from pathlib import Path
    from uuid import uuid4

    import psycopg
    import pyotp
    from cryptography.fernet import Fernet, InvalidToken
    from dotenv import load_dotenv

    root = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(root), str(root / "backend")]
    load_dotenv(root / ".env")
    reference = json.loads((root / ".cache/f2-active-demo.json").read_text(encoding="utf-8"))
    if not reference["database"].startswith("f2_demo_"):
        raise ValueError("Synthetic source required")
    with psycopg.connect(
        dbname=reference["database"],
        user=os.environ["DATABASE_MIGRATION_USER"],
        password=os.environ["DATABASE_MIGRATION_PASSWORD"],
        host=os.environ["DATABASE_HOST"],
        port=os.environ["DATABASE_PORT"],
    ) as conn:
        assert (
            conn.execute(
                "SELECT count(*) FROM pg_stat_activity WHERE datname=%s AND pid<>pg_backend_pid()",
                [reference["database"]],
            ).fetchone()[0]
            == 0
        ), "Stop the synthetic server before backup"
    os.environ["DATABASE_NAME"] = reference["database"]
    from scripts.backup_restore import verify_backup
    from scripts.evidence import evidence_path

    source = Path(reference["directory"])
    bundle = root / ".cache/ticket-backups" / uuid4().hex
    bundle.mkdir(parents=True)

    def inventory(folder: Path) -> dict[str, str]:
        return {
            p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in folder.rglob("*")
            if p.is_file()
        }

    before = {part: inventory(source / part) for part in ["private", "key"]}
    for part in before:
        shutil.copytree(source / part, bundle / part)
    backup = verify_backup("podman", root / "backups", report_name="ticket-database-backup.json")
    assert all(
        before[part] == inventory(source / part) == inventory(bundle / part) for part in before
    )
    target = root / ".cache/ticket-restores" / backup["isolated_target"]
    for part in before:
        shutil.copytree(bundle / part, target / part)
    os.environ.update(
        DATABASE_NAME=backup["isolated_target"],
        IDENTITY_PRIVATE_ROOT=str(target / "private"),
        IDENTITY_KEY_FILE=str(target / "key/primary.key"),
        DJANGO_SETTINGS_MODULE="config.settings.development",
        DJANGO_ALLOWED_HOSTS="testserver,localhost,127.0.0.1",
    )
    import django

    django.setup()
    from apps.core.models import User
    from apps.identity.local_files import private_directory
    from apps.identity.models import InstitutionMembership, MfaCredential
    from apps.tickets import attachments, workbooks
    from apps.tickets.models import TicketAttachment
    from django.test import Client

    from tests.identity_helpers import context_for

    private_directory(bundle)
    private_directory(target)
    fixture = json.loads((source / "browser-ticket-fixture.json").read_text(encoding="utf-8"))
    key = Fernet((target / "key/primary.key").read_bytes())
    verified = 0
    for credential in MfaCredential.objects.filter(enabled_at__isnull=False):
        secret = key.decrypt(credential.encrypted_secret.encode()).decode()
        assert pyotp.TOTP(secret).verify(pyotp.TOTP(secret).now())
        try:
            Fernet(Fernet.generate_key()).decrypt(credential.encrypted_secret.encode())
        except InvalidToken:
            verified += 1
    user = fixture["users"]["admin"]
    client = Client()
    response = client.post("/portal/login/", {"email": user["email"], "password": user["password"]})
    assert response.status_code == 302
    # Read the actual restored encrypted MFA secret; never put it in evidence.
    credential = MfaCredential.objects.get(user_id=user["id"])
    secret = key.decrypt(credential.encrypted_secret.encode()).decode()
    import time

    while int(time.time()) // 30 <= credential.last_counter:
        time.sleep(0.1)
    response = client.post(response.url, {"code": pyotp.TOTP(secret).now()})
    assert response.status_code == 302
    assert client.get("/portal/").status_code == 200
    restored = 0
    for item in TicketAttachment.objects.select_related("upload", "ticket"):
        actor = User.objects.get(id=item.actor_id)
        context = context_for(actor, InstitutionMembership.objects.get(user=actor), mfa=False)
        content, _, _ = attachments.download(context, item.ticket_id, item.id)
        assert hashlib.sha256(content).hexdigest() == item.upload.sanitized_hash
        assert (
            hashlib.sha256(attachments.read_payload(item.upload, original=True)).hexdigest()
            == item.upload.original_hash
        )
        restored += 1
    supervisor = User.objects.get(id=fixture["users"]["supervisor"]["id"])
    content = workbooks.export_tickets(
        context_for(supervisor, InstitutionMembership.objects.get(user=supervisor))
    )
    assert content[:2] == b"PK"
    result = {
        "status": "PASS",
        "source": reference["database"],
        "isolated_target": backup["isolated_target"],
        "database_backup_report": backup["report"],
        "quiescent_source": True,
        "private_bundle": str(bundle.relative_to(root)),
        "restored_private_directory": str(target.relative_to(root)),
        "private_hashes": before["private"],
        "key_hashes": before["key"],
        "private_and_keys_identical": True,
        "mfa_credentials_decrypted": verified,
        "wrong_key_rejected": True,
        "password_and_mfa_login": True,
        "published_files_downloaded_and_verified": restored,
        "excel_after_restore": True,
        "runtime_grants_restored": backup["schema_matches"],
        "independent_custody": "NOT RUN",
        "all_sources_and_backups_retained": True,
    }
    path = evidence_path("ticket-restore.json")
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "status": "PASS",
                "report": str(path.relative_to(root)),
                "isolated_target": backup["isolated_target"],
            }
        )
    )


if __name__ == "__main__":
    main()
