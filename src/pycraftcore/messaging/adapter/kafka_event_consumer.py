import asyncio
from collections.abc import Awaitable, Callable
from contextlib import suppress
from typing import Any

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer, ConsumerRecord, TopicPartition
from aiokafka.errors import ConsumerStoppedError
from opentelemetry import trace
from opentelemetry.trace import SpanKind

from pycraftcore.application_configuration.model import TopicOperation
from pycraftcore.context import request_id_context
from pycraftcore.logger.port import Logger
from pycraftcore.messaging.adapter.json_event_codec import JsonEventCodec
from pycraftcore.messaging.adapter.kafka_client_options import kafka_client_options
from pycraftcore.messaging.adapter.kafka_event_publisher import span_attributes
from pycraftcore.messaging.adapter.kafka_headers import encoded, header_map
from pycraftcore.messaging.adapter.trace_context import trace_context_of
from pycraftcore.messaging.constant.event_format import (
    MAX_DEAD_LETTER_REASON,
    MAX_RETRY_DELAY_SECONDS,
    TRACER_NAME,
)
from pycraftcore.messaging.constant.headers import (
    DEAD_LETTER_OFFSET_HEADER,
    DEAD_LETTER_PARTITION_HEADER,
    DEAD_LETTER_REASON_HEADER,
    DEAD_LETTER_TOPIC_HEADER,
    REQUEST_ID_HEADER,
)
from pycraftcore.messaging.exception.malformed_event_exception import MalformedEventException
from pycraftcore.messaging.port.event_handler import EventHandler
from pycraftcore.messaging.schema.event import Event
from pycraftcore.messaging.schema.received_event import ReceivedEvent

_TRACER = trace.get_tracer(TRACER_NAME)

type Record = ConsumerRecord[Any, Any]


class KafkaEventConsumer:
    def __init__(
        self,
        operation: TopicOperation,
        logger: Logger,
        codec: JsonEventCodec | None = None,
        consumer_factory: Callable[..., AIOKafkaConsumer] = AIOKafkaConsumer,
        producer_factory: Callable[..., AIOKafkaProducer] = AIOKafkaProducer,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._operation = operation
        self._group: str = operation.consumer_group()
        self._logger = logger
        self._codec = codec or JsonEventCodec()
        self._consumer_factory = consumer_factory
        self._producer_factory = producer_factory
        self._sleep = sleep
        self._stop_requested = asyncio.Event()

    async def run(self, handler: EventHandler) -> None:
        options = kafka_client_options(self._operation.connector)
        consumer = self._consumer_factory(
            self._operation.topic,
            **options,
            group_id=self._group,
            enable_auto_commit=False,
            auto_offset_reset="earliest",
            max_poll_interval_ms=self._operation.max_poll_interval * 1000,
        )
        dead_letters = (
            self._producer_factory(**options, acks="all", enable_idempotence=True)
            if self._operation.dead_letter_topic
            else None
        )
        await consumer.start()
        try:
            if dead_letters is not None:
                await dead_letters.start()
            self._logger.info(f"Consuming '{self._operation.topic}' as group '{self._group}'")
            while (record := await self._next(consumer)) is not None:
                await self._process(record, handler, dead_letters)
                await consumer.commit(
                    {TopicPartition(record.topic, record.partition): record.offset + 1}
                )
        finally:
            await consumer.stop()
            if dead_letters is not None:
                await dead_letters.stop()
            self._logger.info(f"Stopped consuming '{self._operation.topic}'")

    async def stop(self) -> None:
        self._stop_requested.set()

    async def _next(self, consumer: AIOKafkaConsumer) -> Record | None:
        if self._stop_requested.is_set():
            return None
        fetching = asyncio.ensure_future(consumer.getone())
        stopping = asyncio.ensure_future(self._stop_requested.wait())
        done, _ = await asyncio.wait({fetching, stopping}, return_when=asyncio.FIRST_COMPLETED)
        if fetching in done:
            stopping.cancel()
            try:
                return fetching.result()
            except ConsumerStoppedError:
                return None
        fetching.cancel()
        with suppress(asyncio.CancelledError, ConsumerStoppedError):
            await fetching
        return None

    async def _process(
        self, record: Record, handler: EventHandler, dead_letters: AIOKafkaProducer | None
    ) -> None:
        headers = header_map(record.headers)
        try:
            event = self._codec.decode(record.value)
        except MalformedEventException as error:
            self._logger.error(f"Skipped a malformed message at {_position(record)}: {error}")
            await self._bury(dead_letters, record, str(error))
            return
        received = ReceivedEvent(
            event=event,
            topic=record.topic,
            key=_text(record.key),
            partition=record.partition,
            offset=record.offset,
        )
        token = request_id_context.set(headers.get(REQUEST_ID_HEADER) or event.id)
        try:
            with _TRACER.start_as_current_span(
                f"{record.topic} process",
                context=trace_context_of(headers),
                kind=SpanKind.CONSUMER,
                attributes=span_attributes(record.topic, event),
            ):
                await self._handle(received, handler, dead_letters, record)
        finally:
            request_id_context.reset(token)

    async def _handle(
        self,
        received: ReceivedEvent,
        handler: EventHandler,
        dead_letters: AIOKafkaProducer | None,
        record: Record,
    ) -> None:
        attempts: int = self._operation.retries + 1
        for attempt in range(1, attempts + 1):
            try:
                await handler(received)
                return
            except MalformedEventException as error:
                self._logger.error(
                    f"{_named(received.event)} was rejected on '{received.topic}': {error}"
                )
                await self._bury(dead_letters, record, str(error))
                return
            except Exception as error:
                if attempt == attempts:
                    self._logger.error(
                        f"{_named(received.event)} failed {attempts} time(s) on "
                        f"'{received.topic}': {error!r}"
                    )
                    await self._bury(dead_letters, record, repr(error))
                    return
                delay = min(
                    self._operation.retry_delay * 2 ** (attempt - 1), MAX_RETRY_DELAY_SECONDS
                )
                self._logger.warning(
                    f"{_named(received.event)} failed on attempt {attempt}/{attempts}: "
                    f"{error!r}; retrying in {delay:g}s"
                )
                await self._sleep(delay)

    async def _bury(
        self, dead_letters: AIOKafkaProducer | None, record: Record, reason: str
    ) -> None:
        topic = self._operation.dead_letter_topic
        if dead_letters is None or topic is None:
            self._logger.warning(
                f"No dead-letter topic: the message at {_position(record)} is dropped"
            )
            return
        headers = [
            *(record.headers or ()),
            *encoded(
                {
                    DEAD_LETTER_REASON_HEADER: reason[:MAX_DEAD_LETTER_REASON],
                    DEAD_LETTER_TOPIC_HEADER: record.topic,
                    DEAD_LETTER_PARTITION_HEADER: str(record.partition),
                    DEAD_LETTER_OFFSET_HEADER: str(record.offset),
                }
            ),
        ]
        await dead_letters.send_and_wait(topic, value=record.value, key=record.key, headers=headers)
        self._logger.warning(f"The message at {_position(record)} went to '{topic}'")


def _text(value: bytes | None) -> str | None:
    if value is None:
        return None
    return value.decode(errors="replace")


def _position(record: Record) -> str:
    return f"{record.topic}[{record.partition}]@{record.offset}"


def _named(event: Event) -> str:
    return f"Event {event.id} ({event.type})"
