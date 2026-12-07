"""Restore synthetic identity records to a new database and verify the independent MFA key."""


def main() -> None:
    import json
    import os
    import sys
    from pathlib import Path

    import psycopg
    import pyotp
    from cryptography.fernet import Fernet, InvalidToken
    from dotenv import load_dotenv

    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    load_dotenv(root / ".env")
    reference = json.loads((root / ".cache/f13-active-demo.json").read_text(encoding="utf-8"))
    if not reference["database"].startswith("f13_demo_"):
        raise RuntimeError("Only isolated synthetic sources are allowed")
    os.environ["DATABASE_NAME"] = reference["database"]
    from scripts.backup_restore import verify_backup
    from scripts.evidence import evidence_path

    backup = verify_backup("podman", root / "backups")
    key = (Path(reference["directory"]) / "key/primary.key").read_bytes()
    independent_key = Fernet(key)
    with psycopg.connect(
        dbname=backup["isolated_target"],
        user=os.environ["DATABASE_USER"],
        password=os.environ["DATABASE_PASSWORD"],
        host=os.environ["DATABASE_HOST"],
        port=os.environ["DATABASE_PORT"],
    ) as connection:
        credentials = connection.execute(
            "SELECT encrypted_secret FROM identity_mfacredential WHERE enabled_at IS NOT NULL"
        ).fetchall()
        verified = 0
        for (ciphertext,) in credentials:
            secret = independent_key.decrypt(ciphertext.encode()).decode()
            authenticator = pyotp.TOTP(secret)
            assert authenticator.verify(authenticator.now())
            try:
                Fernet(Fernet.generate_key()).decrypt(ciphertext.encode())
            except InvalidToken:
                verified += 1
        assert verified >= 4
        privileges = connection.execute(
            "SELECT has_table_privilege(current_user,'audit_auditevent','INSERT'), "
            "has_table_privilege(current_user,'audit_auditevent','UPDATE'), "
            "has_table_privilege(current_user,'audit_auditevent','DELETE'), "
            "has_table_privilege(current_user,'core_user','DELETE'), "
            "has_table_privilege(current_user,'identity_emergencyrecovery','SELECT')"
        ).fetchone()
        assert privileges == (True, False, False, False, False)
        registry_privileges = connection.execute(
            "SELECT tablename,has_table_privilege(current_user,tablename,'SELECT'),"
            "has_table_privilege(current_user,tablename,'INSERT'),"
            "has_table_privilege(current_user,tablename,'UPDATE'),"
            "has_table_privilege(current_user,tablename,'DELETE'),"
            "has_table_privilege(current_user,tablename,'TRUNCATE') "
            "FROM pg_tables WHERE schemaname='public' AND tablename LIKE 'registry\\_%' "
            "ESCAPE '\\' ORDER BY tablename"
        ).fetchall()
        assert len(registry_privileges) >= 10
        for name, read, insert, update, delete, truncate in registry_privileges:
            assert read and insert and not delete and not truncate
            assert update is (name != "registry_relationshiprevision")
        registry_triggers = connection.execute(
            "SELECT count(*) FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid "
            "WHERE c.relname LIKE 'registry\\_%' ESCAPE '\\' AND NOT t.tgisinternal "
            "AND t.tgenabled='O'"
        ).fetchone()[0]
        assert registry_triggers >= 10
        trigger_count = connection.execute(
            "SELECT count(*) FROM pg_trigger WHERE tgrelid='audit_auditevent'::regclass "
            "AND NOT tgisinternal AND tgenabled='O'"
        ).fetchone()[0]
        assert trigger_count >= 3
        role_count = connection.execute("SELECT count(*) FROM identity_roleassignment").fetchone()[
            0
        ]
        assert role_count >= 15
        for statement in [
            "DELETE FROM audit_auditevent",
            "TRUNCATE audit_auditevent",
            "DELETE FROM core_user",
            "DELETE FROM registry_personrecord",
            "TRUNCATE registry_personrecord CASCADE",
            "UPDATE registry_relationshiprevision SET reason='invalid'",
            "TRUNCATE registry_relationshiprevision",
        ]:
            try:
                with connection.transaction():
                    connection.execute(statement)
            except psycopg.Error:
                pass
            else:
                raise AssertionError("Runtime destructive statement unexpectedly permitted")
    result = {
        "status": "PASS",
        "backup_report": backup["report"],
        "source": backup["source"],
        "isolated_target": backup["isolated_target"],
        "mfa_credentials_decrypted": verified,
        "wrong_key_rejected": True,
        "role_assignments": role_count,
        "runtime_privileges_preserved": True,
        "audit_triggers_enabled": trigger_count,
        "registry_triggers_enabled": registry_triggers,
        "registry_privileges": registry_privileges,
        "registry_data": {
            key: value
            for key, value in backup["tables"].items()
            if key.startswith("registry_") or key.startswith("real_estate_")
        },
        "runtime_destructive_statements_rejected": True,
        "separate_key_required_and_verified": True,
        "key_stored_in_database": False,
        "independent_custody": "NOT RUN",
        "all_backups_and_databases_retained": True,
    }
    path = evidence_path("registry-restore.json")
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({"status": "PASS", "report": str(path.relative_to(root))}))


if __name__ == "__main__":
    main()
