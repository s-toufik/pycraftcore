from contextlib import contextmanager
from typing import Any

from pycraftcore.migration import Migration, PostgresMigrator


class Rows:
    def __init__(self, rows: list[tuple[Any, ...]]) -> None:
        self._rows = rows

    def __iter__(self):
        return iter(self._rows)


class FakeConnection:
    def __init__(self, applied: set[str]) -> None:
        self.applied = set(applied)
        self.statements: list[str] = []
        self.transactions = 0

    def execute(self, query: Any, params: tuple[Any, ...] = ()) -> Rows:
        text = query.decode() if isinstance(query, bytes) else query
        text = text if isinstance(text, str) else text.as_string(None)
        self.statements.append(text)
        if text.startswith("SELECT version"):
            return Rows([(version,) for version in sorted(self.applied)])
        if text.startswith("INSERT INTO"):
            self.applied.add(params[0])
        return Rows([])

    @contextmanager
    def transaction(self):
        self.transactions += 1
        yield


def test_only_the_migrations_not_applied_yet_run_each_in_a_transaction() -> None:
    connection = FakeConnection({"001"})
    migrations = [Migration("001", "CREATE TABLE a ();"), Migration("002", "CREATE TABLE b ();")]

    applied = PostgresMigrator(connection).apply(migrations)

    assert applied == ["002"]
    assert connection.transactions == 1
    assert "CREATE TABLE b ();" in connection.statements
    assert "CREATE TABLE a ();" not in connection.statements
    assert connection.statements[0].startswith("SELECT pg_advisory_lock")
    assert connection.statements[-1].startswith("SELECT pg_advisory_unlock")


def test_an_up_to_date_database_changes_nothing() -> None:
    connection = FakeConnection({"001"})

    assert PostgresMigrator(connection).apply([Migration("001", "SELECT 1;")]) == []
