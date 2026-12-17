from pathlib import Path

from pycraftcore.migration.constant import MIGRATION_SUFFIX
from pycraftcore.migration.exception import MigrationException
from pycraftcore.migration.schema.migration import Migration


class MigrationDirectory:
    def __init__(self, path: Path) -> None:
        if not path.is_dir():
            raise MigrationException(f"{path} is not a directory of migrations")
        self._path = path

    def migrations(self) -> list[Migration]:
        migrations = [
            Migration.from_file(file)
            for file in sorted(self._path.iterdir())
            if file.suffix == MIGRATION_SUFFIX
        ]
        versions = [migration.version for migration in migrations]
        duplicates = sorted({version for version in versions if versions.count(version) > 1})
        if duplicates:
            raise MigrationException(f"several migrations share the versions {duplicates}")
        return migrations
