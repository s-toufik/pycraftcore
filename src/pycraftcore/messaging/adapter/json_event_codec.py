import json
from collections.abc import Mapping
from datetime import datetime
from typing import Any

from pycraftcore.messaging.constant.event_format import DATA_CONTENT_TYPE, SPEC_VERSION
from pycraftcore.messaging.exception.malformed_event_exception import MalformedEventException
from pycraftcore.messaging.schema.event import Event


class JsonEventCodec:
    def to_dict(self, event: Event) -> dict[str, Any]:
        document: dict[str, Any] = {
            "specversion": SPEC_VERSION,
            "id": event.id,
            "type": event.type,
            "source": event.source,
            "time": event.time.isoformat(),
            "datacontenttype": DATA_CONTENT_TYPE,
            "data": _plain(event.data),
        }
        if event.subject is not None:
            document["subject"] = event.subject
        return document

    def from_dict(self, document: Mapping[str, Any]) -> Event:
        try:
            data = document.get("data") or {}
            if not isinstance(data, Mapping):
                raise MalformedEventException("an event's data must be a JSON object")
            return Event(
                id=str(document["id"]),
                type=str(document["type"]),
                source=str(document["source"]),
                time=datetime.fromisoformat(str(document["time"])),
                data=data,
                subject=document.get("subject"),
            )
        except MalformedEventException:
            raise
        except (KeyError, TypeError, ValueError) as error:
            raise MalformedEventException(f"not an event: {error}") from error

    def encode(self, event: Event) -> bytes:
        return json.dumps(self.to_dict(event), separators=(",", ":"), ensure_ascii=False).encode()

    def decode(self, payload: bytes | None) -> Event:
        if not payload:
            raise MalformedEventException("an event cannot be empty")
        try:
            document = json.loads(payload)
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise MalformedEventException(f"an event must be JSON: {error}") from error
        if not isinstance(document, dict):
            raise MalformedEventException("an event must be a JSON object")
        return self.from_dict(document)


def _plain(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(item) for item in value]
    return value
