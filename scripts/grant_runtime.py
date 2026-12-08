"""Grant only runtime table privileges after migrations. No credentials in output."""

import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg import sql


def grant() -> None:
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    with psycopg.connect(
        dbname=os.environ["DATABASE_NAME"],
        user=os.environ["DATABASE_MIGRATION_USER"],
        password=os.environ["DATABASE_MIGRATION_PASSWORD"],
        host=os.environ["DATABASE_HOST"],
        port=os.environ["DATABASE_PORT"],
    ) as connection:
        role = sql.Identifier(os.environ["DATABASE_USER"])
        connection.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(role))
        for table in ("django_session",):
            connection.execute(
                sql.SQL("GRANT SELECT, INSERT, UPDATE, DELETE ON {} TO {}").format(
                    sql.Identifier(table), role
                )
            )
        connection.execute(sql.SQL("GRANT SELECT, INSERT ON audit_auditevent TO {}").format(role))
        connection.execute(sql.SQL("REVOKE DELETE ON core_user FROM {}").format(role))
        connection.execute(sql.SQL("GRANT SELECT, INSERT, UPDATE ON core_user TO {}").format(role))
        identity_tables = connection.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname='public' "
            "AND tablename LIKE 'identity\\_%' ESCAPE '\\'"
        ).fetchall()
        for (name,) in identity_tables:
            identity_table = sql.Identifier(name)
            connection.execute(sql.SQL("REVOKE ALL ON {} FROM {}").format(identity_table, role))
            if name == "identity_emergencyrecovery":
                continue
            connection.execute(
                sql.SQL("GRANT SELECT, INSERT, UPDATE ON {} TO {}").format(identity_table, role)
            )
        if identity_tables:
            connection.execute(sql.SQL("GRANT DELETE ON identity_attemptbucket TO {}").format(role))
        registry_tables = connection.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname='public' "
            "AND tablename LIKE 'registry\\_%' ESCAPE '\\'"
        ).fetchall()
        for (name,) in registry_tables:
            registry_table = sql.Identifier(name)
            connection.execute(sql.SQL("REVOKE ALL ON {} FROM {}").format(registry_table, role))
            if name == "registry_relationshiprevision":
                connection.execute(
                    sql.SQL("GRANT SELECT, INSERT ON {} TO {}").format(registry_table, role)
                )
                continue
            connection.execute(
                sql.SQL("GRANT SELECT, INSERT, UPDATE ON {} TO {}").format(registry_table, role)
            )
        ticket_tables = connection.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname='public' "
            "AND tablename LIKE 'tickets\\_%' ESCAPE '\\'"
        ).fetchall()
        for (name,) in ticket_tables:
            ticket_table = sql.Identifier(name)
            connection.execute(sql.SQL("REVOKE ALL ON {} FROM {}").format(ticket_table, role))
            privilege = (
                "SELECT, INSERT"
                if name
                in {
                    "tickets_ticketentry",
                    "tickets_tickettransition",
                    "tickets_ticketnotification",
                    "tickets_ticketrelation",
                }
                else "SELECT, INSERT, UPDATE"
            )
            connection.execute(
                sql.SQL("GRANT {} ON {} TO {}").format(sql.SQL(privilege), ticket_table, role)
            )
        document_tables = connection.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname='public' AND "
            "(tablename LIKE 'documents\\_%' ESCAPE '\\' "
            "OR tablename LIKE 'file_security\\_%' ESCAPE '\\')"
        ).fetchall()
        for (name,) in document_tables:
            document_table = sql.Identifier(name)
            connection.execute(sql.SQL("REVOKE ALL ON {} FROM {}").format(document_table, role))
            privilege = (
                "SELECT, INSERT, UPDATE"
                if name
                in {
                    "documents_documentcategory",
                    "documents_documentdraft",
                    "documents_documentfile",
                    "documents_documentsearchprojection",
                }
                else "SELECT, INSERT"
            )
            connection.execute(
                sql.SQL("GRANT {} ON {} TO {}").format(sql.SQL(privilege), document_table, role)
            )
        for kind in ("institution", "campus", "building", "floor", "office"):
            catalog_table = sql.Identifier(f"real_estate_{kind}")
            connection.execute(sql.SQL("REVOKE ALL ON {} FROM {}").format(catalog_table, role))
            connection.execute(
                sql.SQL("GRANT SELECT, INSERT, UPDATE ON {} TO {}").format(catalog_table, role)
            )
        # Django's local runserver checks migration state on startup; this is read-only.
        connection.execute(sql.SQL("GRANT SELECT ON django_migrations TO {}").format(role))


if __name__ == "__main__":
    grant()
    print("Runtime grants applied")
