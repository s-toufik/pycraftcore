from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any


class RecordingRepository:
    def __init__(self, answers: dict[str, list[dict[str, Any]]] | None = None) -> None:
        self.answers = answers or {}
        self.statements: list[tuple[str, tuple[Any, ...]]] = []
        self.transactions = 0

    async def execute(self, query: str, parameters: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        statement = " ".join(query.split())
        self.statements.append((statement, parameters))
        for prefix, rows in self.answers.items():
            if statement.startswith(prefix):
                return rows
        return []

    @asynccontextmanager
    async def transaction(self) -> AsyncGenerator[RecordingRepository]:
        self.transactions += 1
        yield self
