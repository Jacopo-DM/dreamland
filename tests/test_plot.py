"""Tests of the plot, in Python and in the browser."""

import csv
import itertools
import json
import re
import struct
from collections.abc import Callable
from pathlib import Path

import pytest
from browsers import in_each_browser, open_tab, serve_app, shared
from hypothesis import given
from hypothesis import strategies as st
from playwright.async_api import Page as Tab
from playwright.async_api import expect
from pydantic import ValidationError
from sample import Sample, run
from test_light import choose

from dreamland import (
    Button,
    LocalApp,
    Page,
    Part,
    Plot,
    PlotLine,
    Section,
    Text,
    session,
)

EXAMPLES = Path(__file__).parents[1] / "examples"

# The resolution of a saved figure, which most journals want for line art.
DPI = 600

# The paths of a dashed line in a figure: the line and its sample in the legend.
DASHED_PATHS = 2

finite = st.floats(allow_nan=False, allow_infinity=False, width=32)


def loss() -> Plot:
    """Make a plot with two lines, one with a band and one below 0.

    Returns
    -------
    Plot
        The plot.
    """
    return Plot(
        "Loss",
        [1, 2, 3, 4],
        [
            PlotLine(
                "train",
                [4, 2, 1, 0.5],
                low=[3, 1, 0.5, 0.2],
                high=[5, 3, 2, 1],
                band="spread",
            ),
            PlotLine("change", [-1, -0.5, -0.25, -0.1], colour="ruby"),
        ],
        x_label="epoch",
        y_label="loss",
    )


def test_fields() -> None:
    """A plot keeps what the app gives it, in the order of the lines."""
    plot = loss()
    assert plot.x == (1.0, 2.0, 3.0, 4.0)
    assert [line.name for line in plot.lines] == ["train", "change"]
    train, change = plot.lines
    assert train.band == ((3.0, 1.0, 0.5, 0.2), (5.0, 3.0, 2.0, 1.0))
    assert change.band is None
    assert change.colour == "ruby"
    assert (plot.scale, plot.x_range, plot.y_range) == (
        "linear",
        (None, None),
        (None, None),
    )


@pytest.mark.parametrize(
    ("make", "message"),
    [
        (
            lambda: Plot("P", [1, 1], [PlotLine("a", [1, 2])]),
            "The x values of the plot 'P' must go up",
        ),
        (
            lambda: Plot("P", [1, 2], [PlotLine("a", [1])]),
            "The line 'a' of the plot 'P' needs one value for each x",
        ),
        (
            lambda: Plot(
                "P",
                [1, 2],
                [PlotLine("a", [1, 2], low=[1], high=[2, 3], band="b")],
            ),
            "The line 'a' of the plot 'P' needs one value for each x",
        ),
        (
            lambda: Plot(
                "P", [1, 2], [PlotLine("a", [1, 2]), PlotLine("a", [3, 4])]
            ),
            "The plot 'P' has two lines of the same name",
        ),
        (
            lambda: PlotLine("a", [1, 2], low=[0, 1], band="b"),
            "The line 'a' needs low, high and band",
        ),
        (
            lambda: PlotLine("a", [1, 2], low=[0, 1], high=[1, 2]),
            "The line 'a' needs low, high and band",
        ),
        (
            lambda: PlotLine("a", [1, 2], low=[0, 1], high=[1, 2], band=""),
            "The line 'a' needs low, high and band",
        ),
        (
            lambda: PlotLine("a", [1, 2], band="b"),
            "The line 'a' needs low, high and band",
        ),
    ],
)
def test_mistakes(make: object, message: str) -> None:
    """A plot that could not be drawn as given stops the app at once."""
    assert callable(make)
    with pytest.raises(ValueError, match=message):
        make()


@pytest.mark.parametrize(
    "make",
    [
        # As if the colour came from a file, where no type checker sees it.
        lambda: PlotLine("a", [1], colour=json.loads('"pink"')),
        lambda: Plot("P", [float("inf")], []),
        lambda: Plot("P", [1], [], y_range=(0, float("nan"))),
    ],
)
def test_wrong_types(make: object) -> None:
    """An unknown colour, or an x or bound that is not a number, stops it."""
    assert callable(make)
    with pytest.raises(ValidationError):
        make()


def test_missing() -> None:
    """NaN, inf and None are missing values."""
    nan, inf = float("nan"), float("inf")
    line = PlotLine(
        "a", [1, nan, inf, None], low=[0, nan, 0, 0], high=[2] * 4, band="b"
    )
    assert line.values == (1.0, None, None, None)
    assert line.band == ((0.0, None, 0.0, 0.0), (2.0, 2.0, 2.0, 2.0))
    plot = Plot("P", [1, 2], [PlotLine("a", [None, 2])], scale="log")
    assert plot.lines[0].values == (None, 2.0)


@given(
    values=st.lists(finite, min_size=1, max_size=20),
    start=finite,
    log=st.booleans(),
)
def test_any_values(values: list[float], start: float, *, log: bool) -> None:
    """Any finite values make a plot on any scale, if the x values go up."""
    x = [start + step for step in range(len(values))]
    if any(after <= before for before, after in itertools.pairwise(x)):
        # Too large for a step of 1 to show in a float.
        with pytest.raises(ValueError, match="must go up"):
            Plot("P", x, [PlotLine("a", values)], scale="linear")
        return
    plot = Plot(
        "P", x, [PlotLine("a", values)], scale="log" if log else "linear"
    )
    assert plot.lines[0].values == tuple(values)


def png_size(path: Path) -> tuple[int, int]:
    """Read the width and height from a PNG's header.

    Returns
    -------
    tuple[int, int]
        The width and the height, in pixels.
    """
    width, height = struct.unpack(">II", path.read_bytes()[16:24])
    return width, height


def build(_: Sample) -> list[Part | tuple[Part, ...]]:
    """Put the plot in a card.

    Returns
    -------
    list[Part | tuple[Part, ...]]
        The page's parts.
    """
    return [Section("Training", loss())]


@in_each_browser
def test_draws(browser: str, tmp_path: Path) -> None:
    """The plot shows its lines, and the values under the pointer."""

    async def check(tab: Tab, _: Sample) -> None:
        plot = tab.get_by_role("figure")
        await expect(plot.locator("figcaption > span")).to_have_text("Loss")
        legend = plot.locator(".u-legend")
        # The glow and the edges of the band have no row.
        await expect(legend).to_have_text(
            "epoch train change", use_inner_text=True
        )
        over = plot.locator(".u-over")
        box = await over.bounding_box()
        assert box is not None
        await tab.mouse.move(box["x"] + 2, box["y"] + box["height"] / 2)
        await expect(legend).to_have_text(
            "epoch 1 train 4 change -1", use_inner_text=True
        )
        await expect(plot.locator("footer > span")).to_have_text(
            "linear scale · shaded: spread (train)"
        )

    run(browser, tmp_path, build, check)


@in_each_browser
def test_page_width(browser: str, tmp_path: Path) -> None:
    """The rows of a plot's menus do not widen the page, as cards do."""

    def pages(_: Sample) -> dict[str, Page]:
        cards = (Section("Training", loss()), Section("Next"))
        return {
            "one": Page("One", *build(_)),
            "two": Page("Two", cards),
            "beside": Page("Beside", cards, side=Section("Side")),
        }

    async def check(tab: Tab, _: Sample) -> None:
        await tab.set_viewport_size({"width": 1800, "height": 900})
        for page, width in ("one", 860), ("two", 1280), ("beside", 1100):
            await tab.evaluate("page => { location.hash = page; }", page)
            await expect(tab.locator("h1")).to_have_text(page.capitalize())
            await expect(tab.get_by_role("figure")).to_be_visible()
            box = await tab.locator("main").bounding_box()
            assert box is not None
            assert box["width"] == width

    run(browser, tmp_path, build, check, pages)


@in_each_browser
def test_menu_kept(browser: str, tmp_path: Path) -> None:
    """What the user changes in the menu stays after a reload, until Reset."""

    async def check(tab: Tab, _: Sample) -> None:
        await tab.get_by_role("button", name="Settings of Loss").click()
        menu = tab.get_by_role("group", name="Settings of Loss")
        await menu.get_by_label("y from").fill("-2")
        await menu.get_by_role("button", name="gold").first.click()
        await expect(
            menu.get_by_role("button", name="gold").first
        ).to_have_attribute("aria-pressed", "true")
        await tab.reload()
        await tab.get_by_role("button", name="Settings of Loss").click()
        await expect(menu.get_by_label("y from")).to_have_value("-2")
        await expect(
            menu.get_by_role("button", name="gold").first
        ).to_have_attribute("aria-pressed", "true")
        # The line "change" is below 0, where a log scale has no place.
        await expect(
            menu.get_by_role("button", name="Log", exact=True)
        ).to_be_disabled()
        await expect(menu).to_contain_text("Log needs every value above 0")
        await menu.get_by_role("button", name="Symlog").click()
        await expect(
            tab.get_by_role("figure").locator("footer")
        ).to_contain_text("symlog scale")
        # A new scale starts with automatic bounds.
        await expect(menu.get_by_label("y from")).to_have_value("")
        await menu.get_by_role(
            "button", name="Reset to the app's settings"
        ).click()
        await expect(menu).to_be_hidden()
        await tab.reload()
        await tab.get_by_role("button", name="Settings of Loss").click()
        await expect(
            menu.get_by_role("button", name="Linear")
        ).to_have_attribute("aria-pressed", "true")
        await expect(
            menu.get_by_role("button", name="purple").first
        ).to_have_attribute("aria-pressed", "true")
        await expect(
            menu.get_by_role("button", name="ruby").last
        ).to_have_attribute("aria-pressed", "true")

    run(browser, tmp_path, build, check)


async def x_at_left(tab: Tab) -> str:
    """Point at the left edge of the plot, and read the x of the legend.

    Returns
    -------
    str
        The x value that the legend shows.
    """
    plot = tab.get_by_role("figure")
    box = await plot.locator(".u-over").bounding_box()
    assert box is not None
    await tab.mouse.move(box["x"] + 2, box["y"] + box["height"] / 2)
    return await plot.locator(".u-legend tr").first.inner_text()


@in_each_browser
def test_zoom(browser: str, tmp_path: Path) -> None:
    """A drag zooms in until a double click or a reload, and is not kept."""

    async def check(tab: Tab, _: Sample) -> None:
        over = tab.get_by_role("figure").locator(".u-over")
        box = await over.bounding_box()
        assert box is not None
        assert "1" in await x_at_left(tab)
        middle = box["y"] + box["height"] / 2
        await tab.mouse.move(box["x"] + box["width"] * 0.25, middle)
        await tab.mouse.down()
        await tab.mouse.move(box["x"] + box["width"] * 0.75, middle, steps=5)
        await tab.mouse.up()
        # From about 1.75, so the nearest x at the left edge is 2.
        assert "2" in await x_at_left(tab)
        settings = tab.get_by_role("button", name="Settings of Loss")
        await settings.click()
        menu = tab.get_by_role("group", name="Settings of Loss")
        await expect(menu.get_by_label("x from")).to_have_value("")
        # A typed bound ends the zoom, so that it shows.
        await menu.get_by_label("x from").fill("1")
        await tab.keyboard.press("Escape")
        assert "1" in await x_at_left(tab)
        await settings.click()
        await menu.get_by_label("x from").fill("")
        await tab.keyboard.press("Escape")
        await tab.mouse.move(box["x"] + box["width"] * 0.25, middle)
        await tab.mouse.down()
        await tab.mouse.move(box["x"] + box["width"] * 0.75, middle, steps=5)
        await tab.mouse.up()
        await over.dblclick()
        assert "1" in await x_at_left(tab)
        await tab.mouse.move(box["x"] + box["width"] * 0.25, middle)
        await tab.mouse.down()
        await tab.mouse.move(box["x"] + box["width"] * 0.75, middle, steps=5)
        await tab.mouse.up()
        await tab.reload()
        assert "1" in await x_at_left(tab)

    run(browser, tmp_path, build, check)


def ranged(_: Sample) -> list[Part | tuple[Part, ...]]:
    """Put a plot with a y range from the app in a card.

    Returns
    -------
    list[Part | tuple[Part, ...]]
        The page's parts.
    """
    line = PlotLine("a", [1, -2, 3])
    return [Section("S", Plot("Loss", [1, 2, 3], [line], y_range=(-3, None)))]


@in_each_browser
def test_scale_keeps_range(browser: str, tmp_path: Path) -> None:
    """A new scale clears the typed y bounds, and the app's range is back."""

    async def check(tab: Tab, _: Sample) -> None:
        await tab.get_by_role("button", name="Settings of Loss").click()
        menu = tab.get_by_role("group", name="Settings of Loss")
        start = menu.get_by_label("y from")
        await expect(start).to_have_value("-3")
        await start.fill("1")
        await menu.get_by_role("button", name="Symlog").click()
        await expect(start).to_have_value("-3")

    run(browser, tmp_path, ranged, check)


def positive_plot(_: Sample) -> list[Part | tuple[Part, ...]]:
    """Put a plot on a log scale in a card.

    Returns
    -------
    list[Part | tuple[Part, ...]]
        The page's parts.
    """
    line = PlotLine("a", [1, 10, 100])
    return [Section("S", Plot("Loss", [1, 2, 3], [line], scale="log"))]


@in_each_browser
def test_log_bound(browser: str, tmp_path: Path) -> None:
    """A y bound at or below 0 on a log scale is marked, with a note."""

    async def check(tab: Tab, _: Sample) -> None:
        await tab.get_by_role("button", name="Settings of Loss").click()
        menu = tab.get_by_role("group", name="Settings of Loss")
        start = menu.get_by_label("y from")
        note = menu.get_by_text("A log axis cannot reach 0 or below")
        await expect(note).to_be_hidden()
        await start.fill("-10")
        await expect(start).to_have_attribute("aria-invalid", "true")
        await expect(note).to_be_visible()
        await start.fill("0.5")
        await expect(start).to_have_attribute("aria-invalid", "false")
        await expect(note).to_be_hidden()
        await start.fill("0")
        await menu.get_by_role("button", name="Symlog").click()
        await start.fill("-10")
        await expect(start).to_have_attribute("aria-invalid", "false")
        await expect(note).to_be_hidden()

    run(browser, tmp_path, positive_plot, check)


def falling_plot(_: Sample) -> list[Part | tuple[Part, ...]]:
    """Put a plot on a log scale with a value below 0 in a card.

    Returns
    -------
    list[Part | tuple[Part, ...]]
        The page's parts.
    """
    line = PlotLine("a", [1, -1, 2])
    return [Section("S", Plot("Loss", [1, 2, 3], [line], scale="log"))]


@in_each_browser
def test_log_falls(browser: str, tmp_path: Path) -> None:
    """A log plot with a value below 0 shows linear, and Log is greyed out."""

    async def check(tab: Tab, _: Sample) -> None:
        plot = tab.get_by_role("figure")
        await expect(plot.locator("footer")).to_contain_text("linear scale")
        await tab.get_by_role("button", name="Settings of Loss").click()
        menu = tab.get_by_role("group", name="Settings of Loss")
        log = menu.get_by_role("button", name="Log", exact=True)
        await expect(log).to_be_disabled()

    run(browser, tmp_path, falling_plot, check)


@in_each_browser
def test_bound_fields(browser: str, tmp_path: Path) -> None:
    """A bound takes only a number, and Auto empties the bounds of an axis."""

    async def check(tab: Tab, _: Sample) -> None:
        await tab.get_by_role("button", name="Settings of Loss").click()
        menu = tab.get_by_role("group", name="Settings of Loss")
        start = menu.get_by_label("y from")
        end = menu.get_by_label("y to")
        await start.fill("")
        await start.press_sequentially("-1a.5")
        await expect(start).to_have_value("-1.5")
        await end.press_sequentially("words")
        await expect(end).to_have_value("")
        await end.press_sequentially("4")
        await end.press("ArrowUp")
        await expect(end).to_have_value("5")
        await menu.get_by_role("button", name="Automatic y bounds").click()
        await expect(start).to_have_value("")
        await expect(end).to_have_value("")
        auto = menu.get_by_role("button", name="Automatic y bounds")
        await expect(auto).to_be_disabled()
        await tab.reload()
        await tab.get_by_role("button", name="Settings of Loss").click()
        await expect(start).to_have_value("")

    run(browser, tmp_path, ranged, check)


def gapped(_: Sample) -> list[Part | tuple[Part, ...]]:
    """Put a plot whose line misses a value in a card.

    Returns
    -------
    list[Part | tuple[Part, ...]]
        The page's parts.
    """
    line = PlotLine("a", [1, 2, float("nan"), 4, 5])
    return [Section("S", Plot("Loss", [1, 2, 3, 4, 5], [line]))]


# Counts the pixels of the plot's canvas that have the look's ruby colour.
RUBY_PIXELS = (Path(__file__).parent / "ruby_pixels.js").read_text()

# An X of two strokes 8 pixels long has more than this.
X_PIXELS = 20

# The path of an X in a saved figure.
CROSS = r'd="M[^"]*m0 [^"]*" stroke="#222222"'


@in_each_browser
def test_gap(browser: str, tmp_path: Path) -> None:
    """A missing value leaves a gap, marked with a red X."""

    async def check(tab: Tab, _: Sample) -> None:
        await expect(
            tab.get_by_role("figure").locator("canvas")
        ).to_be_visible()
        assert await tab.evaluate(RUBY_PIXELS) > X_PIXELS

    run(browser, tmp_path, gapped, check)


@in_each_browser
def test_gap_on_paper(browser: str, tmp_path: Path) -> None:
    """On paper the X of a missing value is ink, a colour that no line has."""

    async def check(tab: Tab, _: Sample) -> None:
        await tab.get_by_role("button", name="Save Loss").click()
        svg = await preview(tab)
        assert re.search(CROSS, svg)
        assert "#D55E00" not in svg

    run(browser, tmp_path, gapped, check)


def filling(
    values: list[float | None], *, still: bool = True
) -> Callable[[Sample], list[Part | tuple[Part, ...]]]:
    """Make a page whose plot has one ruby line, the colour of the X.

    Returns
    -------
    Callable[[Sample], list[Part | tuple[Part, ...]]]
        What builds the page's parts.
    """
    line = PlotLine("a", values, colour="ruby")
    plot = Plot("Loss", [1, 2, 3, 4, 5], [line], filling=still)
    return lambda _: [Section("S", plot)]


@in_each_browser
@pytest.mark.parametrize(
    ("values", "seen"),
    [
        ([None, None, None, None, None], False),
        ([1, None, None, None, None], True),
        ([1, 2, None, None, None], True),
    ],
)
def test_filling(
    browser: str, tmp_path: Path, values: list[float | None], *, seen: bool
) -> None:
    """A filling plot has no X after its last value, and a lone value a dot.

    The line has the colour of the X, so the count is of the line, its dots
    and the X's together.
    """

    async def check(tab: Tab, _: Sample) -> None:
        await expect(
            tab.get_by_role("figure").locator("canvas")
        ).to_be_visible()
        pixels = await tab.evaluate(RUBY_PIXELS)
        assert (pixels > 0) is seen
        # Fewer than the four X's that a plot without `filling` draws.
        if values[1] is None:
            assert pixels < 4 * X_PIXELS

    run(browser, tmp_path, filling(values), check)


@in_each_browser
@pytest.mark.parametrize(
    ("values", "still", "crosses", "dots"),
    [
        ([1, None, 3, None, None], True, 1, 2),
        ([None, 2, 3, None, None], True, 1, 0),
        ([1, 2, None, None, None], True, 0, 0),
        ([1, 2, None, None, None], False, 3, 0),
    ],
)
def test_filling_on_paper(  # ruff: ignore[too-many-parameters]  # a table
    browser: str,
    tmp_path: Path,
    values: list[float | None],
    *,
    still: bool,
    crosses: int,
    dots: int,
) -> None:
    """On paper a filling plot keeps the X's before its last value only."""

    async def check(tab: Tab, _: Sample) -> None:
        await tab.get_by_role("button", name="Save Loss").click()
        svg = await preview(tab)
        assert len(re.findall(CROSS, svg)) == crosses
        assert svg.count("<circle") == dots

    run(browser, tmp_path, filling(values, still=still), check)


def arriving(sample: Sample) -> list[Part | tuple[Part, ...]]:
    """Make a plot that gets its missing values when a button is pressed.

    Returns
    -------
    list[Part | tuple[Part, ...]]
        The page's parts.
    """
    done = sample.text == "done"
    values = [1, 2, 3, 4, 5] if done else [1, None, None, None, None]
    line = PlotLine("a", values)
    return [
        Section(
            "S",
            Plot("Loss", [1, 2, 3, 4, 5], [line]),
            Button("Finish", lambda: sample.take("done")),
        )
    ]


@in_each_browser
def test_gap_filled(browser: str, tmp_path: Path) -> None:
    """The X of a missing value goes once the value arrives."""

    async def check(tab: Tab, _: Sample) -> None:
        await expect(
            tab.get_by_role("figure").locator("canvas")
        ).to_be_visible()
        assert await tab.evaluate(RUBY_PIXELS) > X_PIXELS
        await tab.get_by_role("button", name="Finish").click()
        await tab.wait_for_function(f"({RUBY_PIXELS})() === 0")

    run(browser, tmp_path, arriving, check)


@in_each_browser
@pytest.mark.parametrize(
    "kept", ["{broken", '{"x": 5}', "[]", '{"colours": {"a": "pink"}}']
)
def test_unreadable(browser: str, tmp_path: Path, kept: str) -> None:
    """Kept changes that cannot be read are deleted, with a message."""

    async def check(tab: Tab, _: Sample) -> None:
        app = await tab.evaluate("() => document.documentElement.dataset.app")
        key = f"dreamland-plot:{app}:Loss"
        await tab.evaluate(
            "([key, kept]) => localStorage.setItem(key, kept)", [key, kept]
        )
        await tab.reload()
        problem = tab.get_by_role("alert")
        await expect(problem).to_contain_text("could not be read")
        assert (
            await tab.evaluate(f"() => localStorage.getItem('{key}')") is None
        )
        await problem.get_by_role("button", name="Dismiss").click()
        await expect(problem).to_be_hidden()

    run(browser, tmp_path, build, check)


def png_dpi(path: Path) -> int:
    """Read the dpi from the pHYs chunk right after a PNG's header.

    Returns
    -------
    int
        The dots per inch, the same across and down.
    """
    data = path.read_bytes()
    assert data[37:41] == b"pHYs"
    across, down, unit = struct.unpack(">IIB", data[41:50])
    assert (down, unit) == (across, 1)
    per_metre: int = across
    return round(per_metre * 0.0254)


async def shows(tab: Tab, text: str) -> None:
    """Wait until the figure in the save menu has the text.

    The menu shows the figure before a change until the new one is drawn.
    """
    await tab.wait_for_function(
        """async (text) => {
            const image = document.querySelector(".plot-save-menu img");
            if (image === null) return false;
            try {
                return (await (await fetch(image.src)).text()).includes(text);
            } catch {
                return false;
            }
        }""",
        arg=text,
    )


async def preview(tab: Tab) -> str:
    """Read the SVG that the save menu of the plot Loss shows.

    Returns
    -------
    str
        The SVG.
    """
    menu = tab.get_by_role("group", name="Save Loss")
    image = menu.get_by_role("img")
    await expect(image).to_be_visible()
    address = await image.get_attribute("src")
    text = await tab.evaluate(
        "async (address) => await (await fetch(address)).text()", address
    )
    assert isinstance(text, str)
    return text


@in_each_browser
def test_png(browser: str, tmp_path: Path) -> None:
    """Save shows the figure, then downloads it 89 mm wide at 600 dpi."""

    async def check(tab: Tab, _: Sample) -> None:
        await tab.get_by_role("button", name="Save Loss").click()
        menu = tab.get_by_role("group", name="Save Loss")
        svg = await preview(tab)
        assert 'width="89mm" height="60mm"' in svg
        assert 'font-family="Helvetica, Arial, sans-serif"' in svg
        for text in ("epoch", "loss", "train (shaded: spread)", "change"):
            assert f">{text}</text>" in svg
        # Okabe and Ito's colours for the first accent and for ruby.
        assert 'stroke="#CC79A7"' in svg
        assert 'stroke="#D55E00"' in svg
        await expect(menu).to_contain_text("2102 by 1417 pixels, at 600 dpi")
        async with tab.expect_download() as waiting:
            await menu.get_by_role("button", name="Download PNG").click()
        saved = await waiting.value
        assert saved.suggested_filename == "Loss.png"
        path = tmp_path / "Loss.png"
        await saved.save_as(path)
        assert png_size(path) == (2102, 1417)
        assert png_dpi(path) == DPI

    run(browser, tmp_path, build, check)


@in_each_browser
def test_save_centred(browser: str, tmp_path: Path) -> None:
    """The save menu opens in the middle of the window, not by its button.

    All of it fits in the window, so that no option is hidden below.
    """

    async def check(tab: Tab, _: Sample) -> None:
        await tab.get_by_role("button", name="Save Loss").click()
        menu = tab.get_by_role("group", name="Save Loss")
        await expect(menu.get_by_role("img")).to_be_visible()
        box = await menu.bounding_box()
        size = tab.viewport_size
        assert box is not None
        assert size is not None
        middle = (box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        assert abs(middle[0] - size["width"] / 2) <= 1
        assert abs(middle[1] - size["height"] / 2) <= 1
        hidden = await menu.evaluate(
            "(box) => box.scrollHeight - box.clientHeight"
        )
        assert hidden == 0
        # A colour box that fills the row beside the swatches looks like a bar.
        widths = await menu.locator("input[type=color]").evaluate_all(
            "(boxes) => boxes.map((box) => box.getBoundingClientRect().width)"
        )
        assert widths == [30, 30]
        await tab.screenshot(path=tmp_path / "centred.png")

    run(browser, tmp_path, build, check)


@in_each_browser
def test_svg(browser: str, tmp_path: Path) -> None:
    """Save gives an SVG in millimetres, whose text is text, as previewed."""

    async def check(tab: Tab, _: Sample) -> None:
        await tab.get_by_role("button", name="Save Loss").click()
        menu = tab.get_by_role("group", name="Save Loss")
        await menu.get_by_role("button", name="SVG", exact=True).click()
        await expect(menu).to_contain_text("An SVG of 89 by 60 mm")
        shown = await preview(tab)
        async with tab.expect_download() as waiting:
            await menu.get_by_role("button", name="Download SVG").click()
        saved = await waiting.value
        assert saved.suggested_filename == "Loss.svg"
        path = tmp_path / "Loss.svg"
        await saved.save_as(path)
        svg = path.read_text()
        assert svg == shown
        assert 'width="89mm" height="60mm"' in svg
        assert ">epoch</text>" in svg

    run(browser, tmp_path, build, check)


LONG_BAND = (
    "5th to 95th percentile over 10 seeds, "
    "each run on its own machine for a day"
)


def long_band(_: Sample) -> list[Part | tuple[Part, ...]]:
    """Put a plot whose line's band says more than a column holds in a card.

    Returns
    -------
    list[Part | tuple[Part, ...]]
        The page's parts.
    """
    line = PlotLine(
        "validation accuracy",
        [1, 2, 3],
        low=[0, 1, 2],
        high=[2, 3, 4],
        band=LONG_BAND,
    )
    return [Section("S", Plot("Loss", [1, 2, 3], [line]))]


@in_each_browser
def test_long_legend(browser: str, tmp_path: Path) -> None:
    """A legend entry wider than the figure is cut short with an ellipsis."""

    async def check(tab: Tab, _: Sample) -> None:
        await tab.get_by_role("button", name="Save Loss").click()
        svg = await preview(tab)
        assert ">validation accuracy (shaded: 5th to 95th" in svg
        assert "\u2026</text>" in svg
        assert LONG_BAND not in svg

    run(browser, tmp_path, long_band, check)


def quoted(_: Sample) -> list[Part | tuple[Part, ...]]:
    """Put a plot with a line whose name has a comma and misses a value.

    The other line's name starts as a spreadsheet formula does.

    Returns
    -------
    list[Part | tuple[Part, ...]]
        The page's parts.
    """
    line = PlotLine(
        'rate, "fast"',
        [1, float("nan"), 0.5],
        low=[0, 0, 0],
        high=[2, 2, 1],
        band="range",
    )
    return [
        Section("S", Plot("Loss", [1, 2, 3], [line, PlotLine("=b", [3, 2, 1])]))
    ]


@in_each_browser
def test_csv(browser: str, tmp_path: Path) -> None:
    """Save gives the values as CSV, with a missing value as an empty cell.

    A name that a spreadsheet would run as a formula starts with a '.
    """

    async def check(tab: Tab, _: Sample) -> None:
        await tab.get_by_role("button", name="Save Loss").click()
        menu = tab.get_by_role("group", name="Save Loss")
        await menu.get_by_role("button", name="CSV", exact=True).click()
        await expect(menu).to_contain_text("A CSV of 3 rows")
        await expect(menu.get_by_label("Height in millimetres")).to_have_count(
            0
        )
        async with tab.expect_download() as waiting:
            await menu.get_by_role("button", name="Download CSV").click()
        saved = await waiting.value
        assert saved.suggested_filename == "Loss.csv"
        path = tmp_path / "Loss.csv"
        await saved.save_as(path)
        with path.open(newline="") as file:
            rows = list(csv.reader(file))
        assert rows == [
            [
                "x",
                'rate, "fast"',
                'rate, "fast" low',
                'rate, "fast" high',
                "'=b",
            ],
            ["1", "1", "0", "2", "3"],
            ["2", "", "0", "2", "2"],
            ["3", "0.5", "0", "1", "1"],
        ]

    run(browser, tmp_path, quoted, check)


@in_each_browser
def test_printed_colours(browser: str, tmp_path: Path) -> None:
    """An accent picked in the menu is printed, and a typed colour stays.

    The accent is printed also after a change of look.
    """

    async def check(tab: Tab, _: Sample) -> None:
        await tab.get_by_role("button", name="Settings of Loss").click()
        settings = tab.get_by_role("group", name="Settings of Loss")
        # The first row of swatches is that of train.
        await settings.get_by_role("button", name="blue").first.click()
        await settings.get_by_label("Any colour for change").fill("#123456")
        await tab.keyboard.press("Escape")
        await choose(tab, "Ivory")
        await tab.get_by_role("button", name="Save Loss").click()
        svg = await preview(tab)
        assert 'stroke="#0072B2"' in svg
        assert 'stroke="#123456"' in svg
        assert 'stroke="#CC79A7"' not in svg

    run(browser, tmp_path, build, check)


@in_each_browser
def test_save_settings(browser: str, tmp_path: Path) -> None:
    """The save menu has the plot's settings, which change page and figure."""

    async def check(tab: Tab, _: Sample) -> None:
        await tab.get_by_role("button", name="Save Loss").click()
        menu = tab.get_by_role("group", name="Save Loss")
        blue = menu.get_by_role("button", name="blue").first
        # On paper a swatch shows the printed colour: #0072B2.
        await expect(blue).to_have_css("background-color", "rgb(0, 114, 178)")
        await blue.click()
        await menu.get_by_role("button", name="Symlog").click()
        await expect(
            menu.get_by_role("button", name="Symlog")
        ).to_have_attribute("aria-pressed", "true")
        await menu.get_by_label("y from").fill("-2")
        await shows(tab, 'stroke="#0072B2"')
        plot = tab.get_by_role("figure")
        await expect(plot.locator("footer > span")).to_contain_text(
            "symlog scale"
        )
        await menu.get_by_role(
            "button", name="Reset to the app's settings"
        ).click()
        await expect(plot.locator("footer > span")).to_contain_text(
            "linear scale"
        )
        await shows(tab, 'stroke="#CC79A7"')
        await expect(menu.get_by_label("y from")).to_have_value("")

    run(browser, tmp_path, build, check)


@in_each_browser
def test_dashes(browser: str, tmp_path: Path) -> None:
    """The second line is dashed on the page, in its legend and on paper."""

    async def check(tab: Tab, _: Sample) -> None:
        markers = tab.locator(".u-legend tr:not(.unnamed) .u-marker")
        train = await markers.nth(1).evaluate("mark => mark.style.background")
        change = await markers.nth(2).evaluate("mark => mark.style.background")
        assert "gradient" not in train
        assert "repeating-linear-gradient" in change
        await tab.get_by_role("button", name="Save Loss").click()
        svg = await preview(tab)
        assert svg.count('stroke-dasharray="4 2"') == DASHED_PATHS

    run(browser, tmp_path, build, check)


@in_each_browser
def test_paper_kept(browser: str, tmp_path: Path) -> None:
    """The size of the saved figure stays after a reload, until Reset."""

    async def check(tab: Tab, _: Sample) -> None:
        await tab.get_by_role("button", name="Save Loss").click()
        menu = tab.get_by_role("group", name="Save Loss")
        await menu.get_by_role("button", name="SVG", exact=True).click()
        await menu.get_by_role("button", name="2 columns (183 mm)").click()
        await menu.get_by_label("Height in millimetres").fill("80")
        # Outside the range, which the figure leaves out.
        await menu.get_by_label("Text size in points").fill("3")
        await expect(menu).to_contain_text("The text runs from 5 to 10 points")
        await menu.get_by_role("button", name="PNG", exact=True).click()
        await expect(menu).to_contain_text("4323 by 1890 pixels")
        await shows(tab, 'width="183mm" height="80mm"')
        await tab.reload()
        await tab.get_by_role("button", name="Save Loss").click()
        await expect(menu).to_contain_text("4323 by 1890 pixels")
        assert 'font-size="7"' in await preview(tab)
        await menu.get_by_role("button", name="Close").click()
        await tab.get_by_role("button", name="Settings of Loss").click()
        settings = tab.get_by_role("group", name="Settings of Loss")
        await settings.get_by_role(
            "button", name="Reset to the app's settings"
        ).click()
        await tab.get_by_role("button", name="Save Loss").click()
        await expect(menu).to_contain_text("2102 by 1417 pixels")
        await expect(menu.get_by_label("Height in millimetres")).to_have_value(
            "60"
        )

    run(browser, tmp_path, build, check)


@in_each_browser
def test_experiment(
    browser: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The example's plots grow while its made-up run goes on."""
    monkeypatch.syspath_prepend(EXAMPLES)
    app = session.find("experiment")
    assert issubclass(app, LocalApp)

    async def check(tab: Tab) -> None:
        plots = tab.get_by_role("figure")
        await expect(plots).to_have_count(2)
        await expect(plots.first.locator("footer")).to_contain_text("log scale")
        epoch = tab.get_by_text(" of 300")
        first = await epoch.inner_text()
        # A new epoch every second.
        await expect(epoch).not_to_have_text(first)

    async def open_and_check() -> None:
        async with open_tab(browser, url) as tab:
            await check(tab)

    with serve_app(app(), tmp_path, EXAMPLES / "experiment.py") as url:
        shared.run(open_and_check())


def one_point(_: Sample) -> list[Part | tuple[Part, ...]]:
    """Put a plot with one point in a card, as at the start of a run.

    Returns
    -------
    list[Part | tuple[Part, ...]]
        The page's parts.
    """
    return [Section("Training", Plot("Loss", [1], [PlotLine("train", [4])]))]


@in_each_browser
def test_one_point(browser: str, tmp_path: Path) -> None:
    """A plot with one point shows that point under the pointer."""

    async def check(tab: Tab, _: Sample) -> None:
        plot = tab.get_by_role("figure")
        over = plot.locator(".u-over")
        box = await over.bounding_box()
        assert box is not None
        await tab.mouse.move(
            box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        )
        await expect(plot.locator(".u-legend")).to_have_text(
            "x 1 train 4", use_inner_text=True
        )

    run(browser, tmp_path, one_point, check)


def gaining(sample: Sample) -> list[Part | tuple[Part, ...]]:
    """Put a plot at the end of a long page, and give it a line on a press.

    Returns
    -------
    list[Part | tuple[Part, ...]]
        The page's parts.
    """
    lines = [PlotLine("a", [1, 2, 3])]
    if sample.text == "two":
        lines.append(PlotLine("b", [3, 2, 1]))
    return [
        *(
            Text(f"Line {number} of the text above the plot")
            for number in range(60)
        ),
        Section(
            "S",
            Plot("Loss", [1, 2, 3], lines),
            Button("Add a line", lambda: sample.take("two")),
        ),
    ]


@in_each_browser
def test_new_line_keeps_scroll(browser: str, tmp_path: Path) -> None:
    """A plot that gains a line does not move a page scrolled to its end."""

    async def check(tab: Tab, _: Sample) -> None:
        legend = tab.get_by_role("figure").locator(".u-legend")
        await expect(legend).to_have_text("x a", use_inner_text=True)
        await tab.evaluate("scrollTo(0, document.body.scrollHeight)")
        before = await tab.evaluate("scrollY")
        assert before > 0
        await tab.get_by_role("button", name="Add a line").click()
        await expect(legend).to_have_text("x a b", use_inner_text=True)
        assert await tab.evaluate("scrollY") == before

    run(browser, tmp_path, gaining, check)
