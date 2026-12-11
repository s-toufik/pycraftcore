from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ChatReceipt:
    target: str
    message_id: str
