"""Texts for times, durations and counts, the same in every app."""

from datetime import datetime


def clock(time: datetime, now: datetime | None = None) -> str:
    """Give the time of day, and the date too if it is not today.

    Parameters
    ----------
    time : datetime
        The moment, which is shown in the computer's time zone. One without
        a zone counts as a time of that zone.
    now : datetime | None
        The moment that counts as now, in any zone. Without it, the present
        moment.

    Returns
    -------
    str
        Such as "14:05" for today and "2026-12-08 14:05" for another day.
    """
    shown = time.astimezone()
    today = (now or datetime.now().astimezone()).astimezone().date()
    if shown.date() == today:
        return f"{shown:%H:%M}"
    return f"{shown:%Y-%m-%d %H:%M}"


def duration(seconds: float) -> str:
    """Give a length of time as minutes and seconds, with hours if any.

    Parameters
    ----------
    seconds : float
        The length, which is rounded down to whole seconds.

    Returns
    -------
    str
        Such as "0:05", "1:05" and "1:00:00".

    Raises
    ------
    ValueError
        If the length is below 0, or not a number.
    """
    if not seconds >= 0:
        message = f"A duration cannot be {seconds} seconds."
        raise ValueError(message)
    minutes, rest = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}:{minutes:02}:{rest:02}"
    return f"{minutes}:{rest:02}"


def plural(count: int, noun: str, many: str = "") -> str:
    """Give a count with its noun, and commas between the thousands.

    Parameters
    ----------
    count : int
        How many.
    noun : str
        The noun for one, such as "token".
    many : str
        The noun for more or none, if it is not the noun with an "s".

    Returns
    -------
    str
        Such as "1 token", "1,234 tokens" and "2 children".
    """
    word = noun if count == 1 else many or f"{noun}s"
    return f"{count:,} {word}"
