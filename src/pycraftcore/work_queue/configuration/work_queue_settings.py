import re
from dataclasses import dataclass
from datetime import timedelta

from pycraftcore.work_queue.constant.work_queue_table import (
    DEFAULT_QUEUED_STATUS,
    DEFAULT_RUNNING_STATUS,
    TABLE_NAME_PATTERN,
)


@dataclass(frozen=True, slots=True)
class WorkQueueSettings:
    table: str
    lease: timedelta = timedelta(seconds=30)
    queued: str = DEFAULT_QUEUED_STATUS
    running: str = DEFAULT_RUNNING_STATUS

    def __post_init__(self) -> None:
        if not re.fullmatch(TABLE_NAME_PATTERN, self.table):
            raise ValueError(f"not a table name: {self.table!r}")
        if self.lease <= timedelta(0):
            raise ValueError("A lease lasts a positive time")
        if not self.queued.strip() or not self.running.strip() or self.queued == self.running:
            raise ValueError("The queued and running statuses are two different names")
