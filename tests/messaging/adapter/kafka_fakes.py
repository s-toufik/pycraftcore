import asyncio
from dataclasses import dataclass, field
from typing import Any


@dataclass
class FakeRecord:
    topic: str
    partition: int
    offset: int
    value: bytes | None
    key: bytes | None = None
    headers: list[tuple[str, bytes]] = field(default_factory=list)


class FakeProducer:
    def __init__(self, **options: Any) -> None:
        self.options = options
        self.started = False
        self.stopped = False
        self.sent: list[dict[str, Any]] = []
        self.failure: Exception | None = None

    async def start(self) -> None:
        self.started = True

    async def stop(self) -> None:
        self.stopped = True

    async def send_and_wait(self, topic: str, value: bytes | None, key=None, headers=None) -> None:
        if self.failure is not None:
            raise self.failure
        self.sent.append({"topic": topic, "value": value, "key": key, "headers": headers or []})


class FakeConsumer:
    def __init__(self, records: list[FakeRecord]) -> None:
        self._records = list(records)
        self.topic: str | None = None
        self.options: dict[str, Any] = {}
        self.commits: list[dict[Any, int]] = []
        self.started = False
        self.stopped = False
        self._drained = asyncio.Event()

    def __call__(self, topic: str, **options: Any) -> FakeConsumer:
        self.topic = topic
        self.options = options
        return self

    async def start(self) -> None:
        self.started = True

    async def stop(self) -> None:
        self.stopped = True

    async def getone(self) -> FakeRecord:
        if self._records:
            return self._records.pop(0)
        self._drained.set()
        await asyncio.Event().wait()
        raise AssertionError("unreachable")

    async def commit(self, offsets: dict[Any, int]) -> None:
        self.commits.append(offsets)

    async def drained(self) -> None:
        await self._drained.wait()


class ProducerFactory:
    def __init__(self) -> None:
        self.producers: list[FakeProducer] = []

    def __call__(self, **options: Any) -> FakeProducer:
        producer = FakeProducer(**options)
        self.producers.append(producer)
        return producer


class RecordingLogger:
    def __init__(self) -> None:
        self.lines: list[tuple[str, str]] = []

    def info(self, message: str) -> None:
        self.lines.append(("info", message))

    def warning(self, message: str) -> None:
        self.lines.append(("warning", message))

    def error(self, message: str) -> None:
        self.lines.append(("error", message))

    def critical(self, message: str) -> None:
        self.lines.append(("critical", message))

    def debug(self, message: str) -> None:
        self.lines.append(("debug", message))

    def exception(self, message: str) -> None:
        self.lines.append(("exception", message))

    def messages(self, level: str) -> list[str]:
        return [message for kind, message in self.lines if kind == level]
