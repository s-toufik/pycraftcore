from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any, LiteralString, cast

from psycopg import AsyncConnection, AsyncCursor
from psycopg_pool import AsyncConnectionPool

from pycraftcore.repository.port import AsyncRepository


class PostgresRepository:
    def __init__(self, pool: AsyncConnectionPool) -> None:
        self._pool = pool

    async def execute(
        self,
        query: str,
        parameters: tuple[Any, ...] = (),
    ) -> list[dict[str, Any]]:
        async with self._pool.connection() as connection:
            return await PostgresConnectionRepository(connection).execute(query, parameters)

    @asynccontextmanager
    async def transaction(self) -> AsyncGenerator[AsyncRepository]:
        async with self._pool.connection() as connection:
            async with connection.transaction():
                yield PostgresConnectionRepository(connection)


class PostgresConnectionRepository:
    def __init__(self, connection: AsyncConnection) -> None:
        self._connection = connection

    async def execute(
        self,
        query: str,
        parameters: tuple[Any, ...] = (),
    ) -> list[dict[str, Any]]:
        async with self._connection.cursor() as cursor:
            await cursor.execute(cast(LiteralString, query), parameters)
            return await _rows(cursor)


async def _rows(cursor: AsyncCursor) -> list[dict[str, Any]]:
    if cursor.description is None:
        return []
    rows: list[Any] = await cursor.fetchall()
    column_names: list[str] = [column.name for column in cursor.description]
    return [dict(zip(column_names, row)) for row in rows]
