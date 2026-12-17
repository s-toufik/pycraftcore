import pytest

from pycraftcore.migration import MigrationDirectory, MigrationException


def write(directory, name: str) -> None:
    (directory / name).write_text("-- migrate:up\nSELECT 1;\n")


def test_migrations_come_in_version_order(tmp_path) -> None:
    for name in ("002_b.sql", "001_a.sql", "010_c.sql", "notes.md"):
        write(tmp_path, name)

    versions = [m.version for m in MigrationDirectory(tmp_path).migrations()]

    assert versions == ["001", "002", "010"]


def test_two_migrations_with_one_version_are_refused(tmp_path) -> None:
    write(tmp_path, "001_a.sql")
    write(tmp_path, "001_b.sql")

    with pytest.raises(MigrationException, match="share the versions"):
        MigrationDirectory(tmp_path).migrations()


def test_a_missing_directory_is_refused(tmp_path) -> None:
    with pytest.raises(MigrationException, match="is not a directory"):
        MigrationDirectory(tmp_path / "missing")
