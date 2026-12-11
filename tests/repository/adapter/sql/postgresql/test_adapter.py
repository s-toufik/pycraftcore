from unittest.mock import AsyncMock, MagicMock

import pytest

from pycraftcore.repository.adapter.sql.postgresql.adapter import PostgresRepository


def make_column(name: str) -> MagicMock:
    column = MagicMock()
    column.name = name
    return column


@pytest.fixture
def fake_cursor():
    cursor = MagicMock()
    cursor.description = [make_column("id"), make_column("name")]
    cursor.execute = AsyncMock()
    cursor.fetchall = AsyncMock(
        return_value=[
            (1, "John"),
            (2, "Alice"),
        ]
    )
    cursor.__aenter__ = AsyncMock(return_value=cursor)
    cursor.__aexit__ = AsyncMock(return_value=False)
    return cursor


@pytest.fixture
def fake_connection(fake_cursor):
    connection = MagicMock()
    connection.cursor.return_value = fake_cursor
    connection.__aenter__ = AsyncMock(return_value=connection)
    connection.__aexit__ = AsyncMock(return_value=False)
    return connection


@pytest.fixture
def fake_pool(fake_connection):
    pool = MagicMock()
    pool.connection.return_value = fake_connection
    return pool


@pytest.fixture
def repository(fake_pool):
    return PostgresRepository(fake_pool)


@pytest.mark.asyncio
async def test_execute_returns_rows_zipped_with_column_names(repository, fake_cursor):
    result = await repository.execute("SELECT * FROM users")

    fake_cursor.execute.assert_awaited_once_with("SELECT * FROM users", ())
    assert result == [
        {"id": 1, "name": "John"},
        {"id": 2, "name": "Alice"},
    ]


@pytest.mark.asyncio
async def test_execute_passes_parameters_through(repository, fake_cursor):
    await repository.execute("SELECT * FROM users WHERE id = %s", (1,))

    fake_cursor.execute.assert_awaited_once_with("SELECT * FROM users WHERE id = %s", (1,))


@pytest.mark.asyncio
async def test_execute_returns_empty_list_when_no_result_set(repository, fake_cursor):
    fake_cursor.description = None

    result = await repository.execute("DELETE FROM users WHERE id = %s", (1,))

    assert result == []


@pytest.mark.asyncio
async def test_execute_acquires_connection_and_cursor_from_pool(
    repository, fake_pool, fake_connection
):
    await repository.execute("SELECT 1")

    fake_pool.connection.assert_called_once()
    fake_connection.cursor.assert_called_once()


@pytest.mark.asyncio
async def test_a_transaction_runs_every_statement_on_one_connection(
    repository, fake_connection, fake_cursor
):
    transaction = MagicMock()
    transaction.__aenter__ = AsyncMock(return_value=transaction)
    transaction.__aexit__ = AsyncMock(return_value=False)
    fake_connection.transaction.return_value = transaction

    async with repository.transaction() as tx:
        await tx.execute("INSERT INTO users VALUES (%s)", (1,))
        rows = await tx.execute("SELECT * FROM users")

    assert fake_connection.transaction.call_count == 1
    transaction.__aexit__.assert_awaited_once()
    assert fake_cursor.execute.await_count == 2
    assert rows == [{"id": 1, "name": "John"}, {"id": 2, "name": "Alice"}]


@pytest.mark.asyncio
async def test_a_failing_transaction_hands_the_error_to_the_connection(repository, fake_connection):
    transaction = MagicMock()
    transaction.__aenter__ = AsyncMock(return_value=transaction)
    transaction.__aexit__ = AsyncMock(return_value=False)
    fake_connection.transaction.return_value = transaction

    with pytest.raises(RuntimeError):
        async with repository.transaction():
            raise RuntimeError("boom")

    exit_args = transaction.__aexit__.await_args.args
    assert exit_args[0] is RuntimeError
