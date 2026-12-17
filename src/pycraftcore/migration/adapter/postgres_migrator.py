from collections.abc import Sequence
from typing import Any

import psycopg
from psycopg import sql

from pycraftcore.migration.constant import MIGRATION_LOCK, MIGRATIONS_SCHEMA, MIGRATIONS_TABLE
from pycraftcore.migration.schema.migration import Migration

_TABLE = sql.Identifier(MIGRATIONS_SCHEMA, MIGRATIONS_TABLE)


class PostgresMigrator:
    def __init__(self, connection: psycopg.Connection[Any]) -> None:
        self._connection = connection

    def apply(self, migrations: Sequence[Migration]) -> list[str]:
        connection = self._connection
        connection.execute("SELECT pg_advisory_lock(%s)", (MIGRATION_LOCK,))
        try:
            connection.execute(
                sql.SQL(
                    "CREATE TABLE IF NOT EXISTS {} "
                    "(version text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())"
                ).format(_TABLE)
            )
            rows = connection.execute(sql.SQL("SELECT version FROM {}").format(_TABLE))
            done = {row[0] for row in rows}
            applied: list[str] = []
            for migration in migrations:
                if migration.version in done:
                    continue
                with connection.transaction():
                    connection.execute(migration.up.encode())
                    connection.execute(
                        sql.SQL("INSERT INTO {} (version) VALUES (%s)").format(_TABLE),
                        (migration.version,),
                    )
                applied.append(migration.version)
            return applied
        finally:
            connection.execute("SELECT pg_advisory_unlock(%s)", (MIGRATION_LOCK,))
