from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class MailReceipt:
    recipients: tuple[str, ...]
    message_id: str
