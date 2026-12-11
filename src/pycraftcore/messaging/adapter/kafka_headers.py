from collections.abc import Iterable, Mapping

from pycraftcore.context import request_id_context
from pycraftcore.messaging.adapter.trace_context import current_trace_context
from pycraftcore.messaging.constant.headers import (
    CONTENT_TYPE_HEADER,
    EVENT_CONTENT_TYPE,
    REQUEST_ID_HEADER,
)

type KafkaHeaders = list[tuple[str, bytes]]


def outgoing_headers() -> KafkaHeaders:
    headers: dict[str, str] = {CONTENT_TYPE_HEADER: EVENT_CONTENT_TYPE, **current_trace_context()}
    request_id: str | None = request_id_context.get()
    if request_id:
        headers[REQUEST_ID_HEADER] = request_id
    return encoded(headers)


def encoded(headers: Mapping[str, str]) -> KafkaHeaders:
    return [(name, value.encode()) for name, value in headers.items()]


def header_map(headers: Iterable[tuple[str, bytes | None]] | None) -> dict[str, str]:
    decoded: dict[str, str] = {}
    for name, value in headers or ():
        if value is None:
            continue
        try:
            decoded[name.lower()] = value.decode()
        except UnicodeDecodeError:
            continue
    return decoded
