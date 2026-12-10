"""Tests of the plot, in Python and in the browser."""

import itertools
import json
import struct
from pathlib import Path

import pytest
from browsers import in_each_browser, open_tab, serve_app, shared
from hypothesis import given
from hypothesis import strategies as st
from playwright.async_api import Page as Tab
from playwright.async_api import expect
from pydantic import ValidationError
from sample import Sample, run

from dreamland import LocalApp, Part, Plot, PlotLine, Section, session

EXAMPLES = Path(__file__).parents[1] / "examples"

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
                "train", [4, 2, 1, 0.5], low=[3, 1, 0.5, 0.2], high=[5, 3, 2, 1]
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
    assert (plot.log, plot.x_range, plot.y_range) == (
        False,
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
                "P", [1, 2], [PlotLine("a", [1, 2], low=[1], high=[2, 3])]
            ),
            "The line 'a' of the plot 'P' needs one value for each x",
        ),
        (
            lambda: Plot("P", [1, 2], [PlotLine("a", [1, 0])], log=True),
            (
                "The plot 'P' has a log scale, so the line 'a' needs values"
                " above 0"
            ),
        ),
        (
            lambda: Plot(
                "P",
                [1, 2],
                [PlotLine("a", [1, 2], low=[-1, 1], high=[2, 3])],
                log=True,
            ),
            (
                "The plot 'P' has a log scale, so the line 'a' needs values"
                " above 0"
            ),
        ),
        (
            lambda: Plot(
                "P", [1, 2], [PlotLine("a", [1, 2]), PlotLine("a", [3, 4])]
            ),
            "The plot 'P' has two lines of the same name",
        ),
        (
            lambda: PlotLine("a", [1, 2], low=[0, 1]),
            "The line 'a' needs both low and high, or neither",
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
        lambda: PlotLine("a", [float("nan")]),
        # As if the colour came from a file, where no type checker sees it.
        lambda: PlotLine("a", [1], colour=json.loads('"pink"')),
        lambda: Plot("P", [float("inf")], []),
        lambda: Plot("P", [1], [], y_range=(0, float("nan"))),
    ],
)
def test_wrong_types(make: object) -> None:
    """A value that is not a finite number, or an unknown colour, stops it."""
    assert callable(make)
    with pytest.raises(ValidationError):
        make()


@given(
    values=st.lists(finite, min_size=1, max_size=20),
    start=finite,
    log=st.booleans(),
)
def test_any_values(values: list[float], start: float, *, log: bool) -> None:
    """Any finite values make a plot, or the error that names the reason."""
    x = [start + step for step in range(len(values))]
    if any(after <= before for before, after in itertools.pairwise(x)):
        # Too large for a step of 1 to show in a float.
        with pytest.raises(ValueError, match="must go up"):
            Plot("P", x, [PlotLine("a", values)], log=log)
        return
    if log and min(values) <= 0:
        with pytest.raises(ValueError, match="log scale"):
            Plot("P", x, [PlotLine("a", values)], log=log)
        return
    plot = Plot("P", x, [PlotLine("a", values)], log=log)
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
        await expect(plot.locator("footer")).to_contain_text(
            "linear scale · shaded: the band of each line"
        )

    run(browser, tmp_path, build, check)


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
        await menu.get_by_role("button", name="Log").click()
        await expect(
            tab.get_by_role("figure").locator("footer")
        ).to_contain_text("log scale")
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


@in_each_browser
def test_zoom(browser: str, tmp_path: Path) -> None:
    """A drag across the plot zooms in, and a double click zooms out."""

    async def check(tab: Tab, _: Sample) -> None:
        over = tab.get_by_role("figure").locator(".u-over")
        box = await over.bounding_box()
        assert box is not None
        middle = box["y"] + box["height"] / 2
        await tab.mouse.move(box["x"] + box["width"] * 0.25, middle)
        await tab.mouse.down()
        await tab.mouse.move(box["x"] + box["width"] * 0.75, middle, steps=5)
        await tab.mouse.up()
        settings = tab.get_by_role("button", name="Settings of Loss")
        await settings.click()
        menu = tab.get_by_role("group", name="Settings of Loss")
        low = float(await menu.get_by_label("x from").input_value())
        high = float(await menu.get_by_label("x to").input_value())
        # A quarter and three quarters of the way from 1 to 4.
        assert low == pytest.approx(1.75, abs=0.1)
        assert high == pytest.approx(3.25, abs=0.1)
        await tab.keyboard.press("Escape")
        await over.dblclick()
        await settings.click()
        await expect(menu.get_by_label("x from")).to_have_value("")

    run(browser, tmp_path, build, check)


@in_each_browser
def test_png(browser: str, tmp_path: Path) -> None:
    """Save PNG gives a picture of 1920 by 1140 pixels, named for the plot."""

    async def check(tab: Tab, _: Sample) -> None:
        async with tab.expect_download() as waiting:
            await tab.get_by_role("button", name="Save PNG").click()
        saved = await waiting.value
        assert saved.suggested_filename == "Loss.png"
        path = tmp_path / "Loss.png"
        await saved.save_as(path)
        assert png_size(path) == (1920, 1140)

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
