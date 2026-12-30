"""Tests of the ranges, the log axis, the numbers and the colours of a plot."""

import math
import re
from collections.abc import Sequence
from pathlib import Path

import pytest
from browsers import in_each_browser
from playwright.async_api import Locator, expect
from playwright.async_api import Page as Tab
from sample import Build, Sample, run
from test_plot import preview, x_at_left

from dreamland import Part, Plot, PlotLine, Section
from dreamland.parts.charts import Scale


def shown(plot: Plot) -> Build:
    """Put a plot in a card.

    Parameters
    ----------
    plot : Plot
        The plot.

    Returns
    -------
    Build
        What makes the page's parts.
    """

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [Section("Training", plot)]

    return build


def loss(
    values: Sequence[float] = (4, 2, 3, 1, 2),
    *,
    start: float | None = None,
    log: bool = False,
) -> Plot:
    """Make a plot with one line over 1, 2, 3 and so on.

    Returns
    -------
    Plot
        The plot.
    """
    return Plot(
        "Loss",
        range(1, len(values) + 1),
        [PlotLine("train", values)],
        scale="log" if log else "linear",
        x_range=(start, None),
    )


async def saved_numbers(tab: Tab) -> list[str]:
    """Read the numbers beside the y axis of the figure in the save menu.

    Returns
    -------
    list[str]
        The numbers, from the lowest.
    """
    await tab.get_by_role("button", name="Save Loss").click()
    return re.findall(r'text-anchor="end">([^<]+)<', await preview(tab))


async def settings(tab: Tab) -> Locator:
    """Open the plot's menu.

    Returns
    -------
    Locator
        The menu.
    """
    await tab.get_by_role("button", name="Settings of Loss").click()
    return tab.get_by_role("group", name="Settings of Loss")


@pytest.mark.parametrize("bounds", [(4, 2), (3, 3)])
def test_crossed_ranges(bounds: tuple[float, float]) -> None:
    """A range that does not start below its end stops the app, on each axis."""
    message = "must start below its end, not go from"
    with pytest.raises(ValueError, match=f"x_range of the plot 'P' {message}"):
        Plot("P", [1], [PlotLine("a", [1])], x_range=bounds)
    with pytest.raises(ValueError, match=f"y_range of the plot 'P' {message}"):
        Plot("P", [1], [PlotLine("a", [1])], y_range=bounds)


def test_crossed_band() -> None:
    """A band whose low is above its high stops the app, and says where."""
    line = PlotLine("a", [1, 2], low=[1, 3], high=[1, 2], band="b")
    message = (
        "The band of the line 'a' of the plot 'P' has its low 3.0 above its"
        " high 2.0 at x 20"
    )
    with pytest.raises(ValueError, match=message):
        Plot("P", [10, 20], [line])


@in_each_browser
def test_no_lines(browser: str, tmp_path: Path) -> None:
    """A plot without a line, as before a run starts, shows its axes."""

    async def check(tab: Tab, _: Sample) -> None:
        plot = tab.get_by_role("figure")
        await expect(plot.locator(".u-legend")).to_have_text(
            "x", use_inner_text=True
        )
        await expect(plot.locator("footer > span")).to_have_text("linear scale")
        assert "2" in await saved_numbers(tab)

    run(browser, tmp_path, shown(Plot("Loss", [1, 2, 3], [])), check)


@in_each_browser
def test_typed_ranges(browser: str, tmp_path: Path) -> None:
    """Typed ends that cannot be show all values, and a red text says why."""

    async def check(tab: Tab, _: Sample) -> None:
        menu = await settings(tab)
        start, end = menu.get_by_label("x from"), menu.get_by_label("x to")
        crossed = menu.get_by_text("From must be below To")
        await start.fill("3")
        await expect(crossed).to_be_hidden()
        await end.fill("2")
        await expect(crossed).to_be_visible()
        await expect(crossed).to_have_css("color", "rgb(255, 169, 180)")
        for field in (start, end):
            await expect(field).to_have_attribute("aria-invalid", "true")
        await expect(start).to_have_value("3")
        await tab.keyboard.press("Escape")
        assert "1" in await x_at_left(tab)
        await settings(tab)
        await end.fill("5")
        await expect(crossed).to_be_hidden()
        await expect(start).to_have_attribute("aria-invalid", "false")
        await tab.keyboard.press("Escape")
        assert "3" in await x_at_left(tab)
        await settings(tab)
        await menu.get_by_label("y from").fill("2")
        await menu.get_by_label("y to").fill("2")
        await expect(crossed).to_be_visible()

    run(browser, tmp_path, shown(loss()), check)


@in_each_browser
def test_ends_past_values(browser: str, tmp_path: Path) -> None:
    """One typed end that leaves no value in the axis shows all values."""

    async def check(tab: Tab, _: Sample) -> None:
        menu = await settings(tab)
        late = menu.get_by_text("No value is past From yet")
        early = menu.get_by_text("No value is before To yet")
        await expect(late).to_be_hidden()
        for axis in ("x", "y"):
            await menu.get_by_label(f"{axis} from").fill("9")
            await expect(late).to_be_visible()
            await tab.keyboard.press("Escape")
            assert "1" in await x_at_left(tab)
            await settings(tab)
            await menu.get_by_label(f"{axis} from").fill("")
            await expect(late).to_be_hidden()
            await menu.get_by_label(f"{axis} to").fill("0.5")
            await expect(early).to_be_visible()
            await menu.get_by_label(f"{axis} to").fill("")
            await expect(early).to_be_hidden()

    run(browser, tmp_path, shown(loss()), check)


@in_each_browser
@pytest.mark.parametrize(
    ("start", "left"), [(9, "1"), (5, "1"), (4, "4")], ids=str
)
def test_late_start(
    browser: str, tmp_path: Path, start: float, left: str
) -> None:
    """An app's start shows all values until one is past it."""

    async def check(tab: Tab, _: Sample) -> None:
        assert left in await x_at_left(tab)
        # The user typed nothing, so there is nothing to tell them.
        menu = await settings(tab)
        await expect(menu.get_by_label("x from")).to_have_value(str(start))
        await expect(menu.get_by_text("No value is past")).to_have_count(0)

    run(browser, tmp_path, shown(loss(start=start)), check)


@in_each_browser
def test_late_y(browser: str, tmp_path: Path) -> None:
    """An app's start of the y axis waits for a value past it too."""
    lines = [PlotLine("train", [4, 2, 3])]

    async def check(tab: Tab, _: Sample) -> None:
        assert "2" in await saved_numbers(tab)

    plot = Plot("Loss", [1, 2, 3], lines, y_range=(50, None))
    run(browser, tmp_path, shown(plot), check)


@in_each_browser
def test_start_without_values(browser: str, tmp_path: Path) -> None:
    """A typed start says why it waits before the first value is in."""

    async def check(tab: Tab, _: Sample) -> None:
        menu = await settings(tab)
        await menu.get_by_label("x from").fill("3")
        await expect(menu.get_by_text("No value is past From")).to_be_visible()

    run(browser, tmp_path, shown(loss([])), check)


@in_each_browser
@pytest.mark.parametrize(
    ("values", "labels"),
    [
        ([2.8, 3, 3.6], ["2.5", "3", "3.5", "4", "4.5"]),
        ([0.031, 0.039, 0.044], ["0.03", "0.04", "0.05"]),
        ([30, 3, 0.3], ["1", "10"]),
    ],
    ids=["none", "one", "wide"],
)
def test_log_numbers(
    browser: str, tmp_path: Path, values: list[float], labels: list[str]
) -> None:
    """A log axis over a small range has numbers at even steps."""

    async def check(tab: Tab, _: Sample) -> None:
        found = await saved_numbers(tab)
        assert set(labels) <= set(found), found

    run(browser, tmp_path, shown(loss(values, log=True)), check)


@in_each_browser
@pytest.mark.parametrize(
    ("y_range", "labels"),
    [
        ((1000, 1002), ["1,000", "1,000.5", "1,001", "1,001.5", "1,002"]),
        ((1, math.nextafter(1, 2)), ["1"]),
    ],
    ids=["fine", "neighbours"],
)
def test_fine_log_numbers(
    browser: str,
    tmp_path: Path,
    y_range: tuple[float, float],
    labels: list[str],
) -> None:
    """The numbers have as many digits as the steps need, and an end."""
    lines = [PlotLine("train", [1, 1001])]

    async def check(tab: Tab, _: Sample) -> None:
        assert list(dict.fromkeys(await saved_numbers(tab))) == labels

    plot = Plot("Loss", [1, 2], lines, scale="log", y_range=y_range)
    run(browser, tmp_path, shown(plot), check)


@in_each_browser
@pytest.mark.parametrize("scale", ["linear", "log", "symlog"])
def test_long_numbers(browser: str, tmp_path: Path, scale: Scale) -> None:
    """Numbers of more than four digits are in full under the pointer."""

    async def check(tab: Tab, _: Sample) -> None:
        assert "12,345" in await x_at_left(tab)
        row = tab.get_by_role("row", name="train 23,456", exact=True)
        await expect(row).to_be_visible()

    lines = [PlotLine("train", [23456.4, 98765])]
    plot = Plot("Loss", [12345, 23456], lines, scale=scale)
    run(browser, tmp_path, shown(plot), check)


@in_each_browser
def test_fine_numbers(browser: str, tmp_path: Path) -> None:
    """On a short range far from 0, no two numbers of an axis are alike."""

    async def check(tab: Tab, _: Sample) -> None:
        assert "10,000.123" in await x_at_left(tab)
        await tab.get_by_role("button", name="Save Loss").click()
        figure = await preview(tab)
        for anchor in ("middle", "end"):
            found = re.findall(rf'text-anchor="{anchor}">(10,00[^<]+)<', figure)
            assert {"10,000.5", "10,001", "10,001.5"} <= set(found), found
            assert len(found) == len(set(found)), found

    steps = [10000.123, 10001, 10002]
    plot = Plot("Loss", steps, [PlotLine("train", steps)])
    run(browser, tmp_path, shown(plot), check)


@in_each_browser
@pytest.mark.parametrize(
    "steps",
    [
        [1_700_000_000, 1_700_000_000.25, 1_700_000_001],
        [10_000.000_001, 10_000.000_003, 10_000.000_005],
    ],
    ids=["long", "fine"],
)
def test_long_numbers_apart(
    browser: str, tmp_path: Path, steps: list[float]
) -> None:
    """Long numbers below the x axis do not run into each other."""

    async def check(tab: Tab, _: Sample) -> None:
        await tab.get_by_role("button", name="Save Loss").click()
        gaps = await tab.evaluate(
            """(svg) => {
                const holder = document.createElement("div");
                holder.innerHTML = svg;
                document.body.append(holder);
                const boxes = [...holder.querySelectorAll("text")]
                    .filter((text) => text.textContent.startsWith("1") &&
                        text.textContent.includes(","))
                    .map((text) => text.getBoundingClientRect());
                return boxes.slice(1).map(
                    (box, at) => box.left - boxes[at].right);
            }""",
            await preview(tab),
        )
        assert gaps
        assert min(gaps) > 0

    plot = Plot("Loss", steps, [PlotLine("train", [1, 2, 3])])
    run(browser, tmp_path, shown(plot), check)


@in_each_browser
@pytest.mark.parametrize(
    ("top", "label"), [(1e30, "1E30"), (1e-15, "1E-15")], ids=str
)
def test_extreme_numbers(
    browser: str, tmp_path: Path, top: float, label: str
) -> None:
    """Very large and very small numbers leave the line its room."""

    async def check(tab: Tab, _: Sample) -> None:
        figure = tab.get_by_role("figure")
        whole = await figure.locator(".u-wrap").bounding_box()
        area = await figure.locator(".u-over").bounding_box()
        assert whole is not None
        assert area is not None
        assert area["width"] > whole["width"] * 0.8
        assert label in await saved_numbers(tab)

    lines = [PlotLine("train", [0, top])]
    run(browser, tmp_path, shown(Plot("Loss", [1, 2], lines)), check)


@in_each_browser
@pytest.mark.parametrize(
    "colour", ["rgb(255 0 0)", "oklch(0.628 0.2577 29.23)"]
)
def test_any_css_colour(browser: str, tmp_path: Path, colour: str) -> None:
    """A look can write its colours in any way that CSS knows."""

    async def check(tab: Tab, _: Sample) -> None:
        await tab.add_style_tag(
            content=f":root {{ --accent-bright: {colour} !important }}"
        )
        await tab.evaluate("dispatchEvent(new Event('look'))")
        menu = await settings(tab)
        await menu.get_by_role("button", name="gold").click()
        await menu.get_by_role("button", name="purple").click()
        # The browser may round the last digit of a part.
        await expect(menu.get_by_label("Any colour for train")).to_have_value(
            re.compile(r"^#f[ef]0[0-3]0[0-3]$")
        )

    run(browser, tmp_path, shown(loss()), check)
