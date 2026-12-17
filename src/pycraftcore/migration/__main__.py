import os
import sys
from pathlib import Path

import psycopg

from pycraftcore.migration.adapter import MigrationDirectory, PostgresMigrator
from pycraftcore.migration.constant import DATABASE_URL_VARIABLE
from pycraftcore.migration.exception import MigrationException


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: pycraftcore-migrate <directory of migrations>")
    url = os.environ.get(DATABASE_URL_VARIABLE, "")
    if not url:
        raise SystemExit(f"{DATABASE_URL_VARIABLE} names the database to migrate")
    try:
        migrations = MigrationDirectory(Path(sys.argv[1])).migrations()
        with psycopg.connect(url, autocommit=True) as connection:
            applied = PostgresMigrator(connection).apply(migrations)
    except (MigrationException, psycopg.Error) as error:
        raise SystemExit(f"migration failed: {error}") from error
    print(f"applied {', '.join(applied)}" if applied else "the database is up to date")


if __name__ == "__main__":
    main()
