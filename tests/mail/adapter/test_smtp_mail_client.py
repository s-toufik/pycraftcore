from email.message import EmailMessage
from typing import Any

import aiosmtplib
import pytest

from pycraftcore.application_configuration.enum.connector_type import ConnectorType
from pycraftcore.application_configuration.model import MailConnector
from pycraftcore.authentication import BasicAuth, NoAuth, TokenAuth
from pycraftcore.mail import MailDeliveryException, MailFormat, MailMessage
from pycraftcore.mail.adapter import SmtpMailClient

MESSAGE = MailMessage(("you@example.com",), "Nightly report", "**3 orders** waiting")


def connector(**overrides: Any) -> MailConnector:
    values: dict[str, Any] = {
        "name": "smtp",
        "type": ConnectorType.mail,
        "auth": BasicAuth(username="orders-api", password="<password>"),
        "engine": "smtp",
        "host": "smtp.example.com",
        "port": 587,
        "sender": "orders-api@example.com",
    }
    values.update(overrides)
    return MailConnector(**values)


class RecordingSmtp:
    def __init__(self, failure: Exception | None = None) -> None:
        self.sent: list[tuple[EmailMessage, dict[str, Any]]] = []
        self.failure = failure

    async def __call__(self, message: EmailMessage, **options: Any) -> None:
        if self.failure:
            raise self.failure
        self.sent.append((message, options))


@pytest.mark.asyncio
async def test_a_markdown_message_goes_out_as_text_and_html() -> None:
    smtp = RecordingSmtp()

    receipt = await SmtpMailClient(connector(), smtp).send(MESSAGE)

    [(email, options)] = smtp.sent
    text, page = email.get_body(("plain",)), email.get_body(("html",))
    assert (email["From"], email["To"], email["Subject"]) == (
        "orders-api@example.com",
        "you@example.com",
        "Nightly report",
    )
    assert text is not None and "**3 orders** waiting" in text.get_content()
    assert page is not None and "<strong>3 orders</strong>" in page.get_content()
    assert receipt.message_id == email["Message-ID"]
    assert receipt.message_id.endswith("@example.com>")
    assert options == {
        "hostname": "smtp.example.com",
        "port": 587,
        "use_tls": False,
        "start_tls": True,
        "timeout": 30,
        "username": "orders-api",
        "password": "<password>",
    }


@pytest.mark.asyncio
async def test_a_text_message_has_no_html_and_raw_html_is_not_rendered() -> None:
    smtp = RecordingSmtp()
    client = SmtpMailClient(connector(security="tls", auth=NoAuth()), smtp)

    await client.send(MailMessage(("you@example.com",), "Plain", "a <b>b</b>", MailFormat.text))
    await client.send(MailMessage(("you@example.com",), "Escaped", "<script>x</script>"))

    [(plain, options), (escaped, _)] = smtp.sent
    assert plain.get_body(("html",)) is None
    assert (options["use_tls"], options["start_tls"], "username" in options) == (True, False, False)
    page = escaped.get_body(("html",))
    assert page is not None and "<script>" not in page.get_content()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("failure", "permanent"),
    [
        (aiosmtplib.SMTPRecipientsRefused([]), True),
        (aiosmtplib.SMTPResponseException(550, "mailbox unavailable"), True),
        (aiosmtplib.SMTPResponseException(451, "try again later"), False),
        (aiosmtplib.SMTPConnectError("refused"), False),
        (TimeoutError(), False),
    ],
)
async def test_a_failure_says_whether_trying_again_can_help(
    failure: Exception, permanent: bool
) -> None:
    client = SmtpMailClient(connector(), RecordingSmtp(failure))

    with pytest.raises(MailDeliveryException) as raised:
        await client.send(MESSAGE)

    assert raised.value.permanent is permanent


def test_a_token_cannot_sign_in_to_a_mail_server() -> None:
    with pytest.raises(ValueError, match="username and password"):
        SmtpMailClient(connector(auth=TokenAuth(key_name="X", key_value="y")), RecordingSmtp())
