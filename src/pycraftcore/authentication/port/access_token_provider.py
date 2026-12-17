from typing import Protocol, runtime_checkable


@runtime_checkable
class AccessTokenProvider(Protocol):
    async def access_token(self) -> str: ...
