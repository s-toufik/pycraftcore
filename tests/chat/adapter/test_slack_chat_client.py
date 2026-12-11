import json

import httpx
import pytest

from pycraftcore.application_configuration.enum.connector_type import ConnectorType
from pycraftcore.application_configuration.model import ChatConnector
from pycraftcore.authentication import BasicAuth, TokenAuth
from pycraftcore.chat import ChatDeliveryException, ChatMessage, ChatReceipt, MessageFormat
from pycraftcore.chat.adapter import SlackChatClient

pytestmark = pytest.mark.asyncio


def client(answer: httpx.Response, seen: list[httpx.Request] | None = None) -> SlackChatClient:
    def handle(request: httpx.Request) -> httpx.Response:
        (seen if seen is not None else []).append(request)
        return answer

    return SlackChatClient(
        httpx.AsyncClient(base_url="https://slack.test/api", transport=httpx.MockTransport(handle))
    )


async def test_a_markdown_message_is_posted_with_a_header() -> None:
    seen: list[httpx.Request] = []
    slack = client(httpx.Response(200, json={"ok": True, "channel": "C1", "ts": "1.2"}), seen)

    receipt = await slack.post(ChatMessage("#alerts", "Backup", "*done*"))

    body = json.loads(seen[0].content)
    assert receipt == ChatReceipt("C1", "1.2")
    assert seen[0].url.path == "/api/chat.postMessage"
    assert body["channel"] == "#alerts"
    assert body["text"] == "Backup"
    assert body["blocks"] == [
        {"type": "header", "text": {"type": "plain_text", "text": "Backup"}},
        {"type": "markdown", "text": "*done*"},
    ]


async def test_plain_text_is_split_into_sections() -> None:
    seen: list[httpx.Request] = []
    slack = client(httpx.Response(200, json={"ok": True}), seen)

    await slack.post(ChatMessage("#alerts", "", "x" * 3500, MessageFormat.text))

    blocks = json.loads(seen[0].content)["blocks"]
    assert [len(block["text"]["text"]) for block in blocks] == [3000, 500]


@pytest.mark.parametrize(
    ("answer", "permanent"),
    [
        (httpx.Response(429), False),
        (httpx.Response(503), False),
        (httpx.Response(404), True),
        (httpx.Response(200, json={"ok": False, "error": "ratelimited"}), False),
        (httpx.Response(200, json={"ok": False, "error": "channel_not_found"}), True),
        (httpx.Response(200, text="<html>"), False),
    ],
)
async def test_a_refusal_says_whether_to_try_again(answer: httpx.Response, permanent: bool) -> None:
    with pytest.raises(ChatDeliveryException) as caught:
        await client(answer).post(ChatMessage("#alerts", "Backup", "done"))

    assert caught.value.permanent is permanent


async def test_an_unreachable_slack_is_worth_another_try() -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    slack = SlackChatClient(
        httpx.AsyncClient(base_url="https://slack.test/api", transport=httpx.MockTransport(fail))
    )

    with pytest.raises(ChatDeliveryException) as caught:
        await slack.post(ChatMessage("#alerts", "Backup", "done"))
    assert caught.value.permanent is False


async def test_a_client_built_from_its_connector_sends_the_token() -> None:
    connector = ChatConnector(
        "slack", ConnectorType.chat, TokenAuth("Authorization", "Bearer t"), "slack"
    )

    slack = SlackChatClient.of(connector)

    assert slack._http.headers["Authorization"] == "Bearer t"
    await slack.close()


def test_slack_takes_no_password() -> None:
    connector = ChatConnector("slack", ConnectorType.chat, BasicAuth("you", "<password>"), "slack")

    with pytest.raises(ValueError, match="token"):
        SlackChatClient.of(connector)
