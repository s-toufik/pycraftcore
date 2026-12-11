import html
from collections.abc import Awaitable, Callable
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from typing import Any

import aiosmtplib
from markdown_it import MarkdownIt

from pycraftcore.application_configuration.model.connector.mail_connector import MailConnector
from pycraftcore.authentication import BasicAuth, NoAuth
from pycraftcore.mail.constant.mail import HTML_LAYOUT, SMTP_PERMANENT_CODE
from pycraftcore.mail.enum.mail_format import MailFormat
from pycraftcore.mail.exception.mail_delivery_exception import MailDeliveryException
from pycraftcore.mail.schema.mail_message import MailMessage
from pycraftcore.mail.schema.mail_receipt import MailReceipt

type SmtpSend = Callable[..., Awaitable[Any]]


class SmtpMailClient:
    def __init__(self, connector: MailConnector, send: SmtpSend) -> None:
        self._connector = connector
        self._send = send
        self._login = _login(connector)
        self._markdown = MarkdownIt("commonmark", {"html": False, "linkify": False}).enable("table")

    @classmethod
    def of(cls, connector: MailConnector) -> SmtpMailClient:
        return cls(connector, aiosmtplib.send)

    async def send(self, message: MailMessage) -> MailReceipt:
        email = self._email(message)
        try:
            await self._send(
                email,
                hostname=self._connector.host,
                port=self._connector.port,
                use_tls=self._connector.security == "tls",
                start_tls=self._connector.security == "starttls",
                timeout=self._connector.timeout,
                **self._login,
            )
        except aiosmtplib.SMTPRecipientsRefused as error:
            raise MailDeliveryException(f"The recipients were refused: {error}", True) from error
        except aiosmtplib.SMTPResponseException as error:
            raise MailDeliveryException(
                f"The mail server answered {error.code}: {error.message}",
                error.code >= SMTP_PERMANENT_CODE,
            ) from error
        except (aiosmtplib.SMTPException, OSError, TimeoutError) as error:
            raise MailDeliveryException(
                f"The mail server could not be reached: {error!r}", False
            ) from error
        return MailReceipt(message.recipients, str(email["Message-ID"]))

    async def close(self) -> None:
        return None

    def _email(self, message: MailMessage) -> EmailMessage:
        email = EmailMessage()
        email["From"] = self._connector.sender
        email["To"] = ", ".join(message.recipients)
        email["Subject"] = message.subject.strip()
        email["Date"] = formatdate(localtime=False, usegmt=True)
        email["Message-ID"] = make_msgid(domain=self._connector.sender.rpartition("@")[2])
        email.set_content(message.text or message.subject)
        if message.format is MailFormat.markdown and message.text.strip():
            email.add_alternative(
                HTML_LAYOUT.format(
                    subject=html.escape(message.subject.strip()),
                    body=self._markdown.render(message.text),
                ),
                subtype="html",
            )
        return email


def _login(connector: MailConnector) -> dict[str, str]:
    match connector.auth:
        case BasicAuth(username=username, password=password):
            return {"username": username, "password": password}
        case NoAuth():
            return {}
        case _:
            raise ValueError(f"mail connector {connector.name!r} takes a username and password")
