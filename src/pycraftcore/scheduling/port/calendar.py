from datetime import datetime
from typing import Protocol, runtime_checkable

from pycraftcore.scheduling.schema.cron_schedule import CronSchedule


@runtime_checkable
class Calendar(Protocol):
    def next_after(self, schedule: CronSchedule, instant: datetime) -> datetime: ...
