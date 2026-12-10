"""Charts, and what shows how much is done."""

from collections.abc import Iterable, Mapping
from typing import Annotated, Literal

from pydantic import AllowInfNan, NonNegativeFloat

from dreamland.parts.base import Part

# A number in a chart, which starts at 0.
type Amount = Annotated[NonNegativeFloat, AllowInfNan(allow_inf_nan=False)]


def check_share(name: str, done: float, total: int) -> None:
    """Refuse a share of something that cannot be.

    Parameters
    ----------
    name : str
        What shows the share, for the text of the error.
    done : float
        How much is done.
    total : int
        How much there is to do.

    Raises
    ------
    ValueError
        If `done` is below 0 or above `total`.
    """
    if not 0 <= done <= total:
        message = f"{name} cannot show {done} of {total}"
        raise ValueError(message)


class ProgressBar(Part):
    """How much of something is done: `done` of `total`.

    If it is not known how much is done, `done` is None, and the bar moves.
    """

    part: Literal["progress_bar"] = "progress_bar"
    label: str
    done: float | None
    total: int

    def __init__(self, label: str, *, done: float | None, total: int) -> None:
        if total < 1 or (done is not None and not 0 <= done <= total):
            message = f"The bar {label!r} cannot show {done} of {total}"
            raise ValueError(message)
        super().__init__(label=label, done=done, total=total)


class ProgressRing(Part):
    """How much of something is done: `done` of `total`, as a percentage."""

    part: Literal["progress_ring"] = "progress_ring"
    label: str
    done: float
    total: int

    def __init__(self, label: str, *, done: float, total: int) -> None:
        check_share(f"The ring {label!r}", done, total)
        super().__init__(label=label, done=done, total=total)


class AreaChart(Part):
    """How a number changed over time, the oldest value first.

    The chart starts at 0, so no value is below it.
    """

    part: Literal["area_chart"] = "area_chart"
    label: str
    values: tuple[Amount, ...]

    def __init__(self, label: str, values: Iterable[float]) -> None:
        super().__init__(label=label, values=tuple(values))


MOST_LINES = 3


class LineChart(Part):
    """How up to three numbers changed, with their scale.

    *   `lines` is a dict from the name of each number to its values. The first
        one is the main one.
    *   `marks` are the texts below the values, such as days. A text may be
        empty.
    """

    part: Literal["line_chart"] = "line_chart"
    label: str
    lines: tuple[tuple[str, tuple[Amount, ...]], ...]
    marks: tuple[str, ...]

    def __init__(
        self,
        label: str,
        lines: Mapping[str, Iterable[float]],
        *,
        marks: Iterable[str],
    ) -> None:
        texts = tuple(marks)
        pairs = tuple((name, tuple(values)) for name, values in lines.items())
        if len(pairs) > MOST_LINES:
            message = f"The chart {label!r} has more than {MOST_LINES} lines"
            raise ValueError(message)
        if any(len(values) != len(texts) for _, values in pairs):
            message = f"The chart {label!r} needs one mark for each value"
            raise ValueError(message)
        super().__init__(label=label, lines=pairs, marks=texts)


class BarChart(Part):
    """Numbers next to each other, as bars. `bars` goes from name to number."""

    part: Literal["bar_chart"] = "bar_chart"
    label: str
    bars: tuple[tuple[str, Amount], ...]

    def __init__(self, label: str, bars: Mapping[str, float]) -> None:
        super().__init__(label=label, bars=tuple(bars.items()))
