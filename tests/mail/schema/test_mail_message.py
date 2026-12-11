import pytest

from pycraftcore.mail import MailFormat, MailMessage


def test_a_mail_message_is_markdown_by_default() -> None:
    assert MailMessage(("you@example.com",), "Backup", "done").format is MailFormat.markdown


@pytest.mark.parametrize(
    ("recipients", "subject"),
    [((), "Backup"), (("not-an-address",), "Backup"), (("you@example.com",), " ")],
)
def test_an_incomplete_mail_message_is_refused(recipients: tuple[str, ...], subject: str) -> None:
    with pytest.raises(ValueError):
        MailMessage(recipients, subject, "done")
