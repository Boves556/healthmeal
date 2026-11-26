import sys

import psycopg
from psycopg import sql

from app.database import database_url


def provision_roles() -> None:
    admin = database_url("admin")
    migration = database_url("migration")
    application = database_url("application")
    if len({admin.username, migration.username, application.username}) != 3:
        raise ValueError("Administrator, migration, and application usernames must be distinct.")
    if len({admin.password, migration.password, application.password}) != 3:
        raise ValueError("Administrator, migration, and application passwords must be distinct.")

    with psycopg.connect(
        host=admin.host, port=admin.port, dbname=admin.database,
        user=admin.username, password=admin.password, connect_timeout=5,
    ) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(2735022)")
            for role in (migration, application):
                cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role.username,))
                if cursor.fetchone() is None:
                    cursor.execute(sql.SQL("CREATE ROLE {}").format(sql.Identifier(role.username)))
                cursor.execute(
                    sql.SQL("ALTER ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS NOINHERIT PASSWORD {}")
                    .format(sql.Identifier(role.username), sql.Literal(role.password))
                )
            owner = sql.Identifier(migration.username)
            reader = sql.Identifier(application.username)
            cursor.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS healthmeal AUTHORIZATION {}").format(owner))
            cursor.execute(sql.SQL("ALTER SCHEMA healthmeal OWNER TO {}").format(owner))
            cursor.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
            cursor.execute("REVOKE ALL ON SCHEMA healthmeal FROM PUBLIC")
            cursor.execute(sql.SQL("REVOKE CREATE ON SCHEMA public, healthmeal FROM {}").format(reader))
            cursor.execute(sql.SQL("GRANT USAGE ON SCHEMA healthmeal TO {}").format(reader))
            cursor.execute(
                sql.SQL("GRANT CONNECT ON DATABASE {} TO {}, {}")
                .format(sql.Identifier(admin.database), owner, reader)
            )


def main() -> int:
    try:
        provision_roles()
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except psycopg.Error as exc:
        print(f"Role provisioning failed (SQLSTATE {exc.sqlstate or 'unavailable'}). Check connection settings and administrator permissions.", file=sys.stderr)
        return 1
    print("HealthMeal database roles and schema are ready.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
