from collections.abc import Callable, Mapping
from typing import Any

from aiokafka import AIOKafkaProducer
from opentelemetry import trace
from opentelemetry.trace import SpanKind

from pycraftcore.application_configuration.model import BrokerConnector
from pycraftcore.logger.port import Logger
from pycraftcore.messaging.adapter.json_event_codec import JsonEventCodec
from pycraftcore.messaging.adapter.kafka_client_options import kafka_client_options
from pycraftcore.messaging.adapter.kafka_headers import outgoing_headers
from pycraftcore.messaging.adapter.trace_context import trace_context_of
from pycraftcore.messaging.constant.event_format import MESSAGING_SYSTEM, TRACER_NAME
from pycraftcore.messaging.schema.event import Event

_TRACER = trace.get_tracer(TRACER_NAME)


class KafkaEventPublisher:
    def __init__(
        self,
        connector: BrokerConnector,
        logger: Logger,
        codec: JsonEventCodec | None = None,
        producer_factory: Callable[..., AIOKafkaProducer] = AIOKafkaProducer,
    ) -> None:
        self._connector = connector
        self._logger = logger
        self._codec = codec or JsonEventCodec()
        self._producer_factory = producer_factory
        self._producer: AIOKafkaProducer | None = None

    async def start(self) -> None:
        if self._producer is not None:
            return
        producer = self._producer_factory(
            **kafka_client_options(self._connector), acks="all", enable_idempotence=True
        )
        await producer.start()
        self._producer = producer
        self._logger.info(
            f"Publishing events to {', '.join(self._connector.servers)} as "
            f"'{self._connector.client_id}'"
        )

    async def close(self) -> None:
        if self._producer is None:
            return
        producer, self._producer = self._producer, None
        await producer.stop()

    async def publish(
        self,
        topic: str,
        event: Event,
        key: str | None = None,
        trace_context: Mapping[str, str] | None = None,
    ) -> None:
        if self._producer is None:
            raise RuntimeError(f"the publisher '{self._connector.name}' is not started")
        parent = None if trace_context is None else trace_context_of(trace_context)
        with _TRACER.start_as_current_span(
            f"{topic} publish",
            context=parent,
            kind=SpanKind.PRODUCER,
            attributes=span_attributes(topic, event),
        ):
            await self._producer.send_and_wait(
                topic,
                value=self._codec.encode(event),
                key=None if key is None else key.encode(),
                headers=outgoing_headers(),
            )


def span_attributes(topic: str, event: Event) -> dict[str, Any]:
    return {
        "messaging.system": MESSAGING_SYSTEM,
        "messaging.destination.name": topic,
        "messaging.message.id": event.id,
        "cloudevents.event_type": event.type,
        "cloudevents.event_source": event.source,
    }
