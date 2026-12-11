from typing import Protocol, runtime_checkable


@runtime_checkable
class WorkQueue(Protocol):
    async def claim(self, worker: str) -> str | None: ...

    async def renew(self, worker: str, item_id: str) -> bool: ...

    async def expired(self, limit: int) -> tuple[str, ...]: ...
