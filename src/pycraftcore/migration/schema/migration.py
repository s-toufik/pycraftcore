from dataclasses import dataclass
from pathlib import Path

from pycraftcore.migration.constant import DOWN_MARKER, MIGRATION_SUFFIX, UP_MARKER
from pycraftcore.migration.exception import MigrationException


@dataclass(frozen=True, slots=True)
class Migration:
    version: str
    up: str

    def __post_init__(self) -> None:
        if not self.version.strip():
            raise MigrationException("a migration needs a version")
        if not self.up.strip():
            raise MigrationException(f"migration {self.version} changes nothing")

    @classmethod
    def from_file(cls, path: Path) -> Migration:
        if path.suffix != MIGRATION_SUFFIX:
            raise MigrationException(f"{path.name} is not a {MIGRATION_SUFFIX} file")
        text = path.read_text(encoding="utf-8")
        if UP_MARKER not in text:
            raise MigrationException(f"{path.name} has no {UP_MARKER!r} section")
        up = text.split(UP_MARKER, 1)[1].split(DOWN_MARKER, 1)[0]
        return cls(version=path.stem.split("_", 1)[0], up=up.strip())
