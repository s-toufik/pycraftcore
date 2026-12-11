import pytest

from pycraftcore.chat import ChatMessage, MessageFormat


def test_a_chat_message_is_markdown_by_default() -> None:
    assert ChatMessage("#alerts", "Backup", "done").format is MessageFormat.markdown


@pytest.mark.parametrize(("target", "title", "text"), [(" ", "a", "b"), ("#alerts", " ", " ")])
def test_an_empty_chat_message_is_refused(target: str, title: str, text: str) -> None:
    with pytest.raises(ValueError):
        ChatMessage(target, title, text)
