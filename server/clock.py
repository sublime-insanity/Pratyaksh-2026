"""What time it is, and which night that belongs to. Everything uses Indian time."""

import os
from collections.abc import Callable
from datetime import date, datetime, time, timedelta, timezone

INDIA = timezone(timedelta(hours=5, minutes=30))
Clock = Callable[[], datetime]


def real_clock() -> datetime:
    return datetime.now(timezone.utc)


def clock_starting_at(evening: str) -> Clock:
    """For demos only: a clock that starts at this time today and then runs normally."""
    started = real_clock()
    shift = datetime.combine(started.astimezone(INDIA).date(), time.fromisoformat(evening), INDIA) - started
    return lambda: real_clock() + shift


def clock_from_settings() -> Clock:
    evening = os.environ.get("PRATYAKSH_DEMO_CLOCK")
    return clock_starting_at(evening) if evening else real_clock


def night_of(moment: datetime) -> date:
    """A night runs from noon to noon, and is named after the evening it starts on."""
    return (moment.astimezone(INDIA) - timedelta(hours=12)).date()


def deadline_of(night: date, at: str) -> datetime:
    return datetime.combine(night, time.fromisoformat(at), INDIA)
