import pytest

from pycraftcore.scheduling import CronSchedule, InvalidScheduleException


def test_a_cron_schedule_tidies_its_expression() -> None:
    schedule = CronSchedule("  0   7 * * 1-5 ", "Europe/Paris")

    assert (schedule.expression, schedule.zone.key) == ("0 7 * * 1-5", "Europe/Paris")


def test_a_cron_schedule_runs_in_utc_by_default() -> None:
    assert CronSchedule("*/5 * * * *").timezone == "UTC"


@pytest.mark.parametrize(
    ("expression", "timezone"),
    [("* * * *", "UTC"), ("* * * * * *", "UTC"), ("0 7 * * *", "Mars/Olympus"), ("1" * 121, "UTC")],
)
def test_a_wrong_schedule_is_refused(expression: str, timezone: str) -> None:
    with pytest.raises(InvalidScheduleException):
        CronSchedule(expression, timezone)
