from datetime import UTC, datetime

import pytest

from pycraftcore.scheduling import CronSchedule, InvalidScheduleException
from pycraftcore.scheduling.adapter import CronsimCalendar


def test_the_next_run_follows_the_schedules_timezone() -> None:
    upcoming = CronsimCalendar().next_after(
        CronSchedule("0 7 * * *", "Europe/Paris"), datetime(2026, 12, 10, 8, 0, tzinfo=UTC)
    )

    assert upcoming == datetime(2026, 12, 11, 6, 0, tzinfo=UTC)


def test_a_schedule_that_never_fires_is_refused() -> None:
    with pytest.raises(InvalidScheduleException, match="never runs"):
        CronsimCalendar().next_after(CronSchedule("0 0 30 2 *"), datetime(2026, 1, 1, tzinfo=UTC))


def test_a_naive_instant_is_refused() -> None:
    with pytest.raises(ValueError, match="timezone"):
        CronsimCalendar().next_after(CronSchedule("* * * * *"), datetime(2026, 1, 1))
