from dataclasses import dataclass
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pycraftcore.scheduling.constant.cron import CRON_FIELDS, DEFAULT_TIMEZONE, MAX_CRON_LENGTH
from pycraftcore.scheduling.exception.invalid_schedule_exception import InvalidScheduleException


@dataclass(frozen=True, slots=True)
class CronSchedule:
    expression: str
    timezone: str = DEFAULT_TIMEZONE

    def __post_init__(self) -> None:
        expression: str = " ".join(self.expression.split())
        if len(expression) > MAX_CRON_LENGTH or len(expression.split(" ")) != CRON_FIELDS:
            raise InvalidScheduleException(f"A cron expression has {CRON_FIELDS} fields")
        try:
            ZoneInfo(self.timezone)
        except ZoneInfoNotFoundError, ValueError:
            raise InvalidScheduleException(f"Unknown timezone {self.timezone!r}") from None
        object.__setattr__(self, "expression", expression)

    @property
    def zone(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)
