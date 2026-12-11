import asyncio
from collections.abc import Awaitable, Callable
from contextlib import suppress
from datetime import timedelta

from pycraftcore.logger.port import Logger

type Work = Callable[[], Awaitable[object]]


class PeriodicJob:
    def __init__(
        self,
        name: str,
        interval: timedelta,
        work: Work,
        logger: Logger,
        first_delay: timedelta = timedelta(0),
    ) -> None:
        if not name.strip():
            raise ValueError("A periodic job needs a name")
        if interval <= timedelta(0):
            raise ValueError("A periodic job runs at a positive interval")
        if first_delay < timedelta(0):
            raise ValueError("A periodic job cannot start in the past")
        self._name = name
        self._interval = interval
        self._work = work
        self._logger = logger
        self._first_delay = first_delay
        self._stopped = asyncio.Event()

    @property
    def name(self) -> str:
        return self._name

    async def run(self) -> None:
        await self._wait(self._first_delay)
        while not self._stopped.is_set():
            try:
                await self._work()
            except Exception as error:
                self._logger.error(f"{self._name} failed: {error!r}")
            await self._wait(self._interval)

    async def stop(self) -> None:
        self._stopped.set()

    async def _wait(self, delay: timedelta) -> None:
        if delay <= timedelta(0) or self._stopped.is_set():
            return
        with suppress(TimeoutError):
            await asyncio.wait_for(self._stopped.wait(), timeout=delay.total_seconds())
