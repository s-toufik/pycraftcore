from datetime import UTC, datetime

import pytest

from pycraftcore.messaging import Event


def test_a_new_event_gets_an_id_and_the_current_time():
    event = Event.new("order.created", "orders-api", {"order_id": "o-1"}, subject="o-1")

    assert event.id
    assert event.time.tzinfo is not None
    assert event.data == {"order_id": "o-1"}
    assert event.subject == "o-1"


def test_an_event_keeps_its_data_away_from_later_changes():
    data = {"order_id": "o-1"}
    event = Event.new("order.created", "orders-api", data)

    data["order_id"] = "o-2"

    assert event.data["order_id"] == "o-1"
    with pytest.raises(TypeError):
        event.data["order_id"] = "o-3"


@pytest.mark.parametrize("field", ["id", "type", "source"])
def test_an_event_needs_an_id_a_type_and_a_source(field):
    values = dict(id="e-1", type="order.created", source="orders-api", time=datetime.now(UTC))
    values[field] = " "

    with pytest.raises(ValueError, match=field):
        Event(**values)


def test_an_event_time_has_a_timezone():
    with pytest.raises(ValueError, match="timezone"):
        Event(id="e-1", type="order.created", source="orders-api", time=datetime(2026, 1, 1))
