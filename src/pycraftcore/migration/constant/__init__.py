from typing import Final

UP_MARKER: Final[str] = "-- migrate:up"
DOWN_MARKER: Final[str] = "-- migrate:down"
MIGRATION_SUFFIX: Final[str] = ".sql"
MIGRATIONS_SCHEMA: Final[str] = "public"
MIGRATIONS_TABLE: Final[str] = "schema_migrations"
MIGRATION_LOCK: Final[int] = 7_420_013_311
DATABASE_URL_VARIABLE: Final[str] = "DATABASE_URL"

__all__ = [
    "DATABASE_URL_VARIABLE",
    "DOWN_MARKER",
    "MIGRATIONS_SCHEMA",
    "MIGRATIONS_TABLE",
    "MIGRATION_LOCK",
    "MIGRATION_SUFFIX",
    "UP_MARKER",
]
