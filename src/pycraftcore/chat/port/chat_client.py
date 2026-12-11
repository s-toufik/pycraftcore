from typing import Protocol, runtime_checkable

from pycraftcore.chat.schema.chat_message import ChatMessage
from pycraftcore.chat.schema.chat_receipt import ChatReceipt


@runtime_checkable
class ChatClient(Protocol):
    async def post(self, message: ChatMessage) -> ChatReceipt: ...

    async def close(self) -> None: ...
