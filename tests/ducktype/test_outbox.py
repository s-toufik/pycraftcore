from unittest.mock import MagicMock

from pycraftcore.outbox.adapter import PostgresOutbox, PostgresOutboxBatch
from pycraftcore.outbox.port import OutboxBatch, OutboxStore, OutboxWriter


def test_postgres_outbox_satisfies_outbox_store():
    store: OutboxStore = PostgresOutbox(MagicMock(), "outbox")

    assert isinstance(store, OutboxStore)


def test_postgres_outbox_satisfies_outbox_writer():
    writer: OutboxWriter = PostgresOutbox(MagicMock(), "outbox")

    assert isinstance(writer, OutboxWriter)


def test_postgres_outbox_batch_satisfies_outbox_batch():
    batch: OutboxBatch = PostgresOutboxBatch(MagicMock(), "outbox", ())

    assert isinstance(batch, OutboxBatch)
