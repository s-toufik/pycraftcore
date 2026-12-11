from dataclasses import dataclass

from pycraftcore.mail.constant.mail import MAIL_ADDRESS_PATTERN
from pycraftcore.mail.enum.mail_format import MailFormat


@dataclass(frozen=True, slots=True)
class MailMessage:
    recipients: tuple[str, ...]
    subject: str
    text: str
    format: MailFormat = MailFormat.markdown

    def __post_init__(self) -> None:
        if not self.recipients:
            raise ValueError("A mail message needs a recipient")
        for recipient in self.recipients:
            if not MAIL_ADDRESS_PATTERN.fullmatch(recipient):
                raise ValueError(f"{recipient!r} is not a mail address")
        if not self.subject.strip():
            raise ValueError("A mail message needs a subject")
