from contextlib import AbstractAsyncContextManager
from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class AsyncRepository(Protocol):
    async def execute(
        self,
        query: str,
        parameters: tuple[Any, ...] = (),
    ) -> list[dict[str, Any]]: ...


@runtime_checkable
class AsyncTransactionalRepository(AsyncRepository, Protocol):
    def transaction(self) -> AbstractAsyncContextManager[AsyncRepository]: ...


@runtime_checkable
class AsyncRepositoryFactory(Protocol):
    async def connection(self) -> Any: ...
    async def disconnect(self) -> None: ...
    async def connect(self) -> AsyncRepository: ...
