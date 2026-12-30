"""Charts, plots, and what shows how much is done."""

import itertools
import math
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


# A number in a plot, which may be below 0.
type Measured = Annotated[float, AllowInfNan(allow_inf_nan=False)]

# A value of a line, or None where the measurement is missing.
type Reading = Measured | None

# The accent colours of the look. The theme decides their shades.
type Accent = Literal["purple", "blue", "emerald", "gold", "ruby"]

# How the y axis is spaced. Symlog is linear near 0 and logarithmic further
# out, so it shows values of both signs.
type Scale = Literal["linear", "log", "symlog"]


def _readings(values: Iterable[float | None]) -> tuple[Reading, ...]:
    # A diverged run gives NaN or inf. The plot shows a gap there.
    return tuple(
        None if value is None or not math.isfinite(value) else value
        for value in values
    )


class PlotLine(Part):
    """One line of a `Plot`.

    *   `values` has one value for each x of the plot. None, NaN and inf are
        missing values, which leave a gap marked with a red X. A value with no
        value on either side is drawn as a dot.
    *   `low` and `high`, if given, are the edges of a shaded band around the
        line, such as the spread over several runs. No low is above its high.
        `band` then says what the band shows, such as "min to max of 5 seeds",
        because a reader cannot tell a standard deviation from a range by its
        look. The plot shows it on the page and in the saved figure.
    *   `colour` names an accent colour. Without it, the line gets the next one.
    """

    name: str
    values: tuple[Reading, ...]
    band: tuple[tuple[Reading, ...], tuple[Reading, ...]] | None
    band_label: str | None
    colour: Accent | None

    def __init__(  # ruff: ignore[too-many-parameters]  # most have names
        self,
        name: str,
        values: Iterable[float | None],
        *,
        low: Iterable[float | None] | None = None,
        high: Iterable[float | None] | None = None,
        band: str | None = None,
        colour: Accent | None = None,
    ) -> None:
        if len({low is None, high is None, not band}) > 1:
            message = (
                f"The line {name!r} needs low, high and band, the text that"
                " says what the band shows, or none of them"
            )
            raise ValueError(message)
        edges = (
            None
            if low is None or high is None
            else (_readings(low), _readings(high))
        )
        super().__init__(
            name=name,
            values=_readings(values),
            band=edges,
            band_label=band or None,
            colour=colour,
        )


class Plot(Part):
    """Lines of measured numbers over a numeric x axis, which can change.

    The user can zoom in, read the values under the pointer, change the
    scale, the bounds and the colours in the chart's menu, and save it for a
    paper as PNG or SVG, or its values as CSV. The browser keeps what the
    user changed.

    *   `x` holds the x values, in ascending order, such as epochs or seconds.
    *   `scale` spaces the y axis: "linear", "log" or "symlog", which also
        shows values at or below 0. While a value is at or below 0, a log
        plot shows a linear scale.
    *   `x_range` and `y_range` are the bounds that the plot starts with. A
        bound that is None follows the values. A start is below its end. While
        no value lies past a start without an end, or before an end without a
        start, the axis shows all values.
    *   `filling` says that the values are still being measured, so the
        missing values after a line's last one get no X. Once the last value is
        measured, make the plot without it, so that a last value that failed is
        marked.
    """

    part: Literal["plot"] = "plot"
    label: str
    x: tuple[Measured, ...]
    lines: tuple[PlotLine, ...]
    x_label: str
    y_label: str
    scale: Scale
    x_range: tuple[Measured | None, Measured | None]
    y_range: tuple[Measured | None, Measured | None]
    filling: bool

    def __init__(  # ruff: ignore[too-many-parameters]  # most have names
        self,
        label: str,
        x: Iterable[float],
        lines: Iterable[PlotLine],
        *,
        x_label: str = "",
        y_label: str = "",
        scale: Scale = "linear",
        x_range: tuple[float | None, float | None] = (None, None),
        y_range: tuple[float | None, float | None] = (None, None),
        filling: bool = False,
    ) -> None:
        xs = tuple(x)
        given = tuple(lines)
        _check_plot(label, xs, given)
        _check_range(f"The x_range of the plot {label!r}", x_range)
        _check_range(f"The y_range of the plot {label!r}", y_range)
        super().__init__(
            label=label,
            x=xs,
            lines=given,
            x_label=x_label,
            y_label=y_label,
            scale=scale,
            x_range=x_range,
            y_range=y_range,
            filling=filling,
        )


def _check_plot(
    label: str, x: tuple[float, ...], lines: tuple[PlotLine, ...]
) -> None:
    if any(after <= before for before, after in itertools.pairwise(x)):
        message = f"The x values of the plot {label!r} must go up"
        raise ValueError(message)
    for line in lines:
        series = (line.values, *(line.band or ()))
        if any(len(values) != len(x) for values in series):
            message = (
                f"The line {line.name!r} of the plot {label!r} needs one value"
                " for each x"
            )
            raise ValueError(message)
        for at, low, high in zip(x, *(line.band or ((), ())), strict=False):
            if low is not None and high is not None and low > high:
                message = (
                    f"The band of the line {line.name!r} of the plot"
                    f" {label!r} has its low {low} above its high {high} at x"
                    f" {at}"
                )
                raise ValueError(message)
    names = [line.name for line in lines]
    if len(set(names)) != len(names):
        message = f"The plot {label!r} has two lines of the same name"
        raise ValueError(message)


def _check_range(name: str, bounds: tuple[float | None, float | None]) -> None:
    start, end = bounds
    if start is not None and end is not None and start >= end:
        message = (
            f"{name} must start below its end, not go from {start} to {end}"
        )
        raise ValueError(message)
