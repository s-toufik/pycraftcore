import asyncio
from datetime import timedelta

import pytest

from pycraftcore.scheduling import PeriodicJob

pytestmark = pytest.mark.asyncio


class RecordingLogger:
    def __init__(self) -> None:
        self.errors: list[str] = []

    def error(self, message: str, *args, **kwargs) -> None:
        self.errors.append(message)

    def __getattr__(self, name: str):
        return lambda *args, **kwargs: None


async def test_a_job_keeps_working_after_a_failure_and_stops_on_demand() -> None:
    calls: list[int] = []
    logger = RecordingLogger()

    async def work() -> None:
        calls.append(len(calls))
        if len(calls) == 1:
            raise RuntimeError("boom")

    job = PeriodicJob("reaper", timedelta(milliseconds=5), work, logger)
    task = asyncio.create_task(job.run())
    while len(calls) < 3:
        await asyncio.sleep(0.005)
    await job.stop()
    await asyncio.wait_for(task, 1)

    assert len(calls) >= 3
    assert logger.errors == ["reaper failed: RuntimeError('boom')"]


async def test_a_stopped_job_does_not_wait_for_its_first_delay() -> None:
    async def work() -> None:
        raise AssertionError("never called")

    job = PeriodicJob(
        "ticker", timedelta(seconds=30), work, RecordingLogger(), timedelta(seconds=30)
    )
    task = asyncio.create_task(job.run())
    await asyncio.sleep(0)
    await job.stop()

    await asyncio.wait_for(task, 1)


@pytest.mark.parametrize(
    ("name", "interval", "first_delay"),
    [
        (" ", timedelta(seconds=1), timedelta(0)),
        ("x", timedelta(0), timedelta(0)),
        ("x", timedelta(seconds=1), timedelta(seconds=-1)),
    ],
)
def test_a_wrong_job_is_refused(name: str, interval: timedelta, first_delay: timedelta) -> None:
    async def work() -> None: ...

    with pytest.raises(ValueError):
        PeriodicJob(name, interval, work, RecordingLogger(), first_delay)
