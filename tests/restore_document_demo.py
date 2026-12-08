"""Restore F3 database, private files and keys into new retained targets only."""


def main() -> None:
    import hashlib
    import json
    import os
    import shutil
    import sys
    import time
    from pathlib import Path
    from uuid import uuid4

    import psycopg
    import pyotp
    from cryptography.fernet import Fernet, InvalidToken
    from dotenv import load_dotenv

    root = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(root), str(root / "backend")]
    load_dotenv(root / ".env")
    reference = json.loads((root / ".cache/f3-active-demo.json").read_text(encoding="utf-8"))
    if not reference["database"].startswith("f3_demo_"):
        raise ValueError("An isolated F3 source is required")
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
        ), "Stop the source demonstration before backup"
    os.environ["DATABASE_NAME"] = reference["database"]
    from scripts.backup_restore import execute, snapshot, verify_backup
    from scripts.evidence import evidence_path

    source = Path(reference["directory"])
    bundle = root / ".cache/document-backups" / uuid4().hex

    def inventory(folder: Path) -> dict[str, str]:
        return {
            p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in folder.rglob("*")
            if p.is_file()
        }

    before = {part: inventory(source / part) for part in ("private", "key")}
    for part in before:
        shutil.copytree(source / part, bundle / part)
    backup = verify_backup("podman", root / "backups", report_name="document-database-backup.json")
    assert all(before[p] == inventory(source / p) == inventory(bundle / p) for p in before)
    # The exact restored database is retained untouched. A clone with the explicitly
    # synthetic namespace exercises delivery without enabling synthetic files globally.
    operational = "f3_demo_restore_" + uuid4().hex
    execute(
        "podman",
        ["createdb", "-U", "postgres", "--template=" + backup["isolated_target"], operational],
    )
    assert snapshot("podman", operational) == backup["tables"]
    target = root / ".cache/document-restores" / operational
    for part in before:
        shutil.copytree(bundle / part, target / part)
    fixture = json.loads((source / "browser-document-fixture.json").read_text(encoding="utf-8"))
    os.environ.update(
        DATABASE_NAME=operational,
        IDENTITY_PRIVATE_ROOT=str(target / "private"),
        IDENTITY_KEY_FILE=str(target / "key/primary.key"),
        DJANGO_SETTINGS_MODULE="config.settings.development",
        DJANGO_ALLOWED_HOSTS="testserver,localhost,127.0.0.1",
        DOCUMENTS_SYNTHETIC_FILES="1",
        DOCUMENTS_SYNTHETIC_HASHES=",".join(fixture["documents"]["synthetic_hashes"]),
        FILE_SCAN_TRANSPORT="disabled",
        TICKETS_SYNTHETIC_UPLOADS="1",
        TICKETS_SYNTHETIC_HASHES=",".join(fixture["tickets"]["synthetic_hashes"]),
    )
    import django

    django.setup()
    from apps.core.models import User
    from apps.documents import files, queries, reading, search, workbooks
    from apps.documents.models import DocumentAcknowledgement, DocumentVersion
    from apps.identity.local_files import private_directory, private_write
    from apps.identity.models import InstitutionMembership, MfaCredential
    from apps.tickets import attachments
    from apps.tickets import workbooks as tickets_excel
    from apps.tickets.models import TicketAttachment
    from django.core.exceptions import PermissionDenied
    from django.test import Client

    from tests.identity_helpers import context_for

    private_directory(bundle)
    private_directory(target)
    private_write(
        target / "reference.json",
        json.dumps({"database": operational, "directory": str(target)}).encode(),
    )
    key = Fernet((target / "key/primary.key").read_bytes())
    verified = 0
    for credential in MfaCredential.objects.filter(enabled_at__isnull=False):
        secret = key.decrypt(credential.encrypted_secret.encode()).decode()
        assert pyotp.TOTP(secret).verify(pyotp.TOTP(secret).now())
        try:
            Fernet(Fernet.generate_key()).decrypt(credential.encrypted_secret.encode())
        except InvalidToken:
            verified += 1
    admin = fixture["users"]["admin2"]
    client = Client()
    response = client.post(
        "/portal/login/", {"email": admin["email"], "password": admin["password"]}
    )
    assert response.status_code == 302
    credential = MfaCredential.objects.get(user_id=admin["id"])
    secret = key.decrypt(credential.encrypted_secret.encode()).decode()
    while int(time.time()) // 30 <= credential.last_counter:
        time.sleep(0.1)
    assert client.post(response.url, {"code": pyotp.TOTP(secret).now()}).status_code == 302
    assert client.get("/portal/").status_code == 200
    actors = {}
    for label in ("owner", "supervisor", "multiple"):
        user = User.objects.get(id=fixture["users"][label]["id"])
        actors[label] = context_for(user, InstitutionMembership.objects.get(user=user), mfa=True)
    examples = fixture["documents"]["examples"]
    version = DocumentVersion.objects.get(id=examples["rules_v3"])
    link = version.files.select_related("file").first()
    content, _, _ = reading.deliver(actors["owner"], version.id, link.file_id, download=True)
    assert hashlib.sha256(content).hexdigest() == link.file.content_hash
    initial = DocumentAcknowledgement.objects.filter(
        version=version, actor_id=actors["owner"].actor_id
    ).count()
    reading.acknowledge(actors["owner"], version.id, confirmed=True)
    reading.acknowledge(actors["owner"], version.id, confirmed=True)
    assert DocumentAcknowledgement.objects.filter(
        version=version, actor_id=actors["owner"].actor_id
    ).count() == max(1, initial)
    assert queries.require_version(actors["supervisor"], examples["rules_v1"], history=True)
    denied = 0
    for actor in actors.values():
        try:
            queries.require_version(actor, examples["restricted"], history=True)
        except PermissionDenied:
            denied += 1
    assert denied == len(actors)
    assert search.search(actors["owner"], "Reglamento")["count"] > 0
    assert (
        workbooks.export(actors["supervisor"], {"version": str(version.id)}, nominal=True)[:2]
        == b"PK"
    )
    reconciliation = files.reconcile()
    assert not reconciliation["missing"] and not reconciliation["corrupt"]
    ticket_files = 0
    for item in TicketAttachment.objects.select_related("upload", "ticket"):
        actor = User.objects.get(id=item.actor_id)
        context = context_for(actor, InstitutionMembership.objects.get(user=actor))
        content, _, _ = attachments.download(context, item.ticket_id, item.id)
        assert hashlib.sha256(content).hexdigest() == item.upload.sanitized_hash
        ticket_files += 1
    assert tickets_excel.export_tickets(actors["supervisor"])[:2] == b"PK"
    result = {
        "status": "PASS",
        "source": reference["database"],
        "exact_restored_target": backup["isolated_target"],
        "operational_clone": operational,
        "database_backup_report": backup["report"],
        "private_bundle": str(bundle.relative_to(root)),
        "restored_private_directory": str(target.relative_to(root)),
        "private_hashes": before["private"],
        "key_hashes": before["key"],
        "private_and_keys_identical": True,
        "mfa_credentials_decrypted": verified,
        "wrong_key_rejected": True,
        "password_and_mfa_login": True,
        "document_exact_download": True,
        "acknowledgement_idempotent": True,
        "authorized_history": True,
        "restricted_denials": denied,
        "search_restored": True,
        "document_excel_after_restore": True,
        "ticket_excel_after_restore": True,
        "ticket_files_verified": ticket_files,
        "reconciliation": reconciliation,
        "runtime_grants_restored": backup["schema_matches"],
        "independent_custody": "NOT RUN",
        "real_scanner": "BLOCKED",
        "synthetic_allowlist_only": True,
        "source_unchanged": True,
        "all_sources_backups_and_clones_retained": True,
    }
    path = evidence_path("document-restore.json")
    with path.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
    print(json.dumps({"status": "PASS", "report": str(path.relative_to(root))}), flush=True)


if __name__ == "__main__":
    main()
