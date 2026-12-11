from dataclasses import dataclass

from pycraftcore.chat.enum.message_format import MessageFormat


@dataclass(frozen=True, slots=True)
class ChatMessage:
    target: str
    title: str
    text: str
    format: MessageFormat = MessageFormat.markdown

    def __post_init__(self) -> None:
        if not self.target.strip():
            raise ValueError("A chat message needs a target")
        if not self.title.strip() and not self.text.strip():
            raise ValueError("A chat message needs a title or a text")
