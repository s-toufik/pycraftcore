from typing import Any

import httpx

from pycraftcore.application_configuration.model.connector.chat_connector import ChatConnector
from pycraftcore.authentication import NoAuth, TokenAuth
from pycraftcore.chat.constant.slack import (
    ELLIPSIS,
    SLACK_MAX_HEADER_LENGTH,
    SLACK_MAX_MARKDOWN_LENGTH,
    SLACK_MAX_SECTION_LENGTH,
    SLACK_POST_MESSAGE_PATH,
    SLACK_TRANSIENT_ERRORS,
)
from pycraftcore.chat.enum.message_format import MessageFormat
from pycraftcore.chat.exception.chat_delivery_exception import ChatDeliveryException
from pycraftcore.chat.schema.chat_message import ChatMessage
from pycraftcore.chat.schema.chat_receipt import ChatReceipt


class SlackChatClient:
    def __init__(self, http: httpx.AsyncClient) -> None:
        self._http = http

    @classmethod
    def of(cls, connector: ChatConnector) -> SlackChatClient:
        return cls(
            httpx.AsyncClient(
                base_url=connector.base_url,
                timeout=connector.timeout,
                headers=_headers(connector),
            )
        )

    async def post(self, message: ChatMessage) -> ChatReceipt:
        try:
            response = await self._http.post(SLACK_POST_MESSAGE_PATH, json=_payload(message))
        except httpx.HTTPError as error:
            raise ChatDeliveryException(f"Slack could not be reached: {error!r}", False) from error
        if response.status_code == 429 or response.status_code >= 500:
            raise ChatDeliveryException(f"Slack answered {response.status_code}", False)
        if response.status_code >= 400:
            raise ChatDeliveryException(f"Slack answered {response.status_code}", True)
        try:
            answer: dict[str, Any] = response.json()
        except ValueError as error:
            raise ChatDeliveryException("Slack answered no JSON", False) from error
        if not answer.get("ok"):
            reason = str(answer.get("error", "unknown_error"))
            raise ChatDeliveryException(
                f"Slack refused: {reason}", reason not in SLACK_TRANSIENT_ERRORS
            )
        return ChatReceipt(str(answer.get("channel", message.target)), str(answer.get("ts", "")))

    async def close(self) -> None:
        await self._http.aclose()


def _headers(connector: ChatConnector) -> dict[str, str]:
    match connector.auth:
        case TokenAuth(key_name=name, key_value=value):
            return {name: value}
        case NoAuth():
            return {}
        case _:
            raise ValueError(f"chat connector {connector.name!r}: Slack takes a token")


def _payload(message: ChatMessage) -> dict[str, Any]:
    blocks: list[dict[str, Any]] = []
    if message.title.strip():
        blocks.append(
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": _cut(message.title, SLACK_MAX_HEADER_LENGTH),
                },
            }
        )
    if message.text.strip():
        blocks.extend(_body(message))
    return {
        "channel": message.target,
        "text": _cut(message.title.strip() or message.text, SLACK_MAX_SECTION_LENGTH),
        "blocks": blocks,
    }


def _body(message: ChatMessage) -> list[dict[str, Any]]:
    text = _cut(message.text, SLACK_MAX_MARKDOWN_LENGTH)
    if message.format is MessageFormat.markdown:
        return [{"type": "markdown", "text": text}]
    return [
        {"type": "section", "text": {"type": "plain_text", "text": chunk}}
        for chunk in _chunks(text, SLACK_MAX_SECTION_LENGTH)
    ]


def _chunks(text: str, size: int) -> list[str]:
    return [text[start : start + size] for start in range(0, len(text), size)]


def _cut(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - len(ELLIPSIS)] + ELLIPSIS
