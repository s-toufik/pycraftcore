import pytest

from pycraftcore.migration import Migration, MigrationException


def test_the_up_section_and_the_version_are_read(tmp_path) -> None:
    file = tmp_path / "002_create_orders.sql"
    file.write_text(
        "-- migrate:up\nCREATE TABLE orders ();\n\n-- migrate:down\nDROP TABLE orders;\n"
    )

    migration = Migration.from_file(file)

    assert migration == Migration("002", "CREATE TABLE orders ();")


@pytest.mark.parametrize(
    ("name", "text", "message"),
    [
        ("001_a.txt", "-- migrate:up\nSELECT 1;", "is not a .sql file"),
        ("001_a.sql", "SELECT 1;", "has no '-- migrate:up' section"),
        ("001_a.sql", "-- migrate:up\n-- migrate:down\nSELECT 1;", "changes nothing"),
    ],
)
def test_a_file_that_is_no_migration_is_refused(tmp_path, name, text, message) -> None:
    file = tmp_path / name
    file.write_text(text)

    with pytest.raises(MigrationException, match=message):
        Migration.from_file(file)
