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
        for table in ("core_user", "django_session"):
            connection.execute(
                sql.SQL("GRANT SELECT, INSERT, UPDATE, DELETE ON {} TO {}").format(
                    sql.Identifier(table), role
                )
            )
        connection.execute(sql.SQL("GRANT SELECT, INSERT ON audit_auditevent TO {}").format(role))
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
