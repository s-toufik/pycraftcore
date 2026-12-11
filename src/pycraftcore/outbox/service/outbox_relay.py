import asyncio
from contextlib import suppress

from pycraftcore.logger.port import Logger
from pycraftcore.messaging.port.event_publisher import EventPublisher
from pycraftcore.outbox.configuration.relay_settings import RelaySettings
from pycraftcore.outbox.constant.outbox_table import MAX_RELAY_BACKOFF_SECONDS
from pycraftcore.outbox.port.outbox import OutboxStore
from pycraftcore.outbox.schema.relay_outcome import RelayOutcome


class OutboxRelay:
    def __init__(
        self,
        store: OutboxStore,
        publisher: EventPublisher,
        logger: Logger,
        settings: RelaySettings | None = None,
    ) -> None:
        self._store = store
        self._publisher = publisher
        self._logger = logger
        self._settings = settings or RelaySettings()
        self._stopped = asyncio.Event()

    async def run(self) -> None:
        failures = 0
        while not self._stopped.is_set():
            try:
                outcome = await self.run_once()
            except Exception as error:
                self._logger.error(f"The outbox could not be read: {error!r}")
                outcome = RelayOutcome(published=0, failed=True)
            failures = failures + 1 if outcome.failed else 0
            if outcome.published and not outcome.failed:
                continue
            await self._wait(self._delay(failures))

    async def stop(self) -> None:
        self._stopped.set()

    async def run_once(self) -> RelayOutcome:
        published = 0
        async with self._store.claim(self._settings.batch_size) as batch:
            for record in batch.records:
                try:
                    await self._publisher.publish(
                        record.topic, record.event, record.key, record.trace_context
                    )
                except Exception as error:
                    give_up = record.attempts + 1 >= self._settings.max_attempts
                    await batch.failed(record, repr(error), give_up)
                    verdict = "gave up on" if give_up else "will retry"
                    self._logger.warning(
                        f"Outbox {verdict} event {record.id} ({record.event.type}) for "
                        f"'{record.topic}': {error!r}"
                    )
                    return RelayOutcome(published=published, failed=True)
                await batch.published(record)
                published += 1
        return RelayOutcome(published=published, failed=False)

    def _delay(self, failures: int) -> float:
        if failures == 0:
            return self._settings.interval
        return min(self._settings.interval * 2**failures, MAX_RELAY_BACKOFF_SECONDS)

    async def _wait(self, seconds: float) -> None:
        with suppress(TimeoutError):
            await asyncio.wait_for(self._stopped.wait(), timeout=seconds)
