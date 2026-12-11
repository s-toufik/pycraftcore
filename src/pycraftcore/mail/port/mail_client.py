from typing import Protocol, runtime_checkable

from pycraftcore.mail.schema.mail_message import MailMessage
from pycraftcore.mail.schema.mail_receipt import MailReceipt


@runtime_checkable
class MailClient(Protocol):
    async def send(self, message: MailMessage) -> MailReceipt: ...

    async def close(self) -> None: ...
