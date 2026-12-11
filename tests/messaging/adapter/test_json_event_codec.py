import json
from datetime import UTC, datetime

import pytest

from pycraftcore.messaging import Event, MalformedEventException
from pycraftcore.messaging.adapter import JsonEventCodec

EVENT = Event(
    id="e-1",
    type="order.created",
    source="orders-api",
    time=datetime(2026, 12, 8, 7, 0, tzinfo=UTC),
    data={"order_id": "o-1", "lines": ({"sku": "a", "quantity": 2},)},
    subject="o-1",
)


def test_an_event_is_a_cloudevent_in_json():
    document = json.loads(JsonEventCodec().encode(EVENT))

    assert document == {
        "specversion": "1.0",
        "id": "e-1",
        "type": "order.created",
        "source": "orders-api",
        "time": "2026-12-08T07:00:00+00:00",
        "datacontenttype": "application/json",
        "subject": "o-1",
        "data": {"order_id": "o-1", "lines": [{"sku": "a", "quantity": 2}]},
    }


def test_an_encoded_event_decodes_to_the_same_event():
    codec = JsonEventCodec()

    decoded = codec.decode(codec.encode(EVENT))

    assert (decoded.id, decoded.type, decoded.source, decoded.time, decoded.subject) == (
        "e-1",
        "order.created",
        "orders-api",
        EVENT.time,
        "o-1",
    )
    assert decoded.data == {"order_id": "o-1", "lines": [{"sku": "a", "quantity": 2}]}


@pytest.mark.parametrize(
    "payload",
    [
        None,
        b"",
        b"not json",
        b"[1, 2]",
        b'{"id": "e-1"}',
        b'{"id": "e-1", "type": "t", "source": "s", "time": "yesterday"}',
        b'{"id": "e-1", "type": "t", "source": "s", "time": "2026-12-08T07:00:00+00:00", "data": [1]}',
    ],
)
def test_anything_else_is_a_malformed_event(payload):
    with pytest.raises(MalformedEventException):
        JsonEventCodec().decode(payload)
