from datetime import UTC, datetime

from cronsim import CronSim, CronSimError

from pycraftcore.scheduling.exception.invalid_schedule_exception import InvalidScheduleException
from pycraftcore.scheduling.schema.cron_schedule import CronSchedule


class CronsimCalendar:
    def next_after(self, schedule: CronSchedule, instant: datetime) -> datetime:
        if instant.tzinfo is None:
            raise ValueError("The instant needs a timezone")
        try:
            upcoming = CronSim(schedule.expression, instant.astimezone(schedule.zone))
            return next(upcoming).astimezone(UTC)
        except (CronSimError, StopIteration) as error:
            raise InvalidScheduleException(
                f"{schedule.expression!r} never runs: {error}"
            ) from error
