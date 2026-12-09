"""Tests of the texts for times, durations and counts."""

from datetime import UTC, datetime, timedelta

import pytest

from dreamland import clock, duration, plural


def test_clock() -> None:
    """A time of today has no date, and one of another day has it."""
    now = datetime(2026, 12, 9, 12, 0, tzinfo=UTC).astimezone()
    assert clock(now - timedelta(minutes=5), now) == (
        f"{now - timedelta(minutes=5):%H:%M}"
    )
    day_before = now - timedelta(days=1)
    assert clock(day_before, now) == f"{day_before:%Y-%m-%d %H:%M}"


def test_clock_now() -> None:
    """Without `now`, a time of this moment has no date."""
    assert len(clock(datetime.now().astimezone())) == len("14:05")


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [(0, "0:00"), (5.9, "0:05"), (65, "1:05"), (3600, "1:00:00")],
)
def test_duration(seconds: float, expected: str) -> None:
    """A duration has minutes and seconds, and hours only if it has some."""
    assert duration(seconds) == expected


@pytest.mark.parametrize(
    ("count", "noun", "many", "expected"),
    [
        (1, "token", "", "1 token"),
        (0, "token", "", "0 tokens"),
        (1234, "token", "", "1,234 tokens"),
        (2, "child", "children", "2 children"),
    ],
)
def test_plural(count: int, noun: str, many: str, expected: str) -> None:
    """A count has its noun, in the plural unless it is 1."""
    assert plural(count, noun, many) == expected
