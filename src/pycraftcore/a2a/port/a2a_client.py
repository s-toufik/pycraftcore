from collections.abc import Awaitable, Callable
from typing import Protocol, runtime_checkable

from pycraftcore.a2a.schema.a2a_card import A2aCard
from pycraftcore.a2a.schema.a2a_message import A2aMessage
from pycraftcore.a2a.schema.a2a_reply import A2aReply
from pycraftcore.a2a.schema.a2a_update import A2aUpdate

type A2aUpdateListener = Callable[[A2aUpdate], Awaitable[None]]


@runtime_checkable
class A2aClient(Protocol):
    async def card(self) -> A2aCard: ...

    async def send(
        self, message: A2aMessage, on_update: A2aUpdateListener | None = None
    ) -> A2aReply: ...

    async def close(self) -> None: ...
