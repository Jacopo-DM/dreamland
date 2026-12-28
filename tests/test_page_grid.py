"""Tests of the page's 12 columns, which every card covers whole."""

import re
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import override

import pytest
from browsers import in_each_browser, open_tab, serve_app, shared
from framed import serve_framed
from playwright.async_api import Page as Tab
from playwright.async_api import ViewportSize, expect

from dreamland import (
    Frame,
    LocalApp,
    Number,
    Page,
    Part,
    Section,
    Table,
    Text,
    session,
)

# The widest that a page with a side panel gets, and more.
DESK: ViewportSize = {"width": 1400, "height": 900}
# Too narrow for two cards side by side beside a side panel.
NARROW: ViewportSize = {"width": 900, "height": 900}
PHONE: ViewportSize = {"width": 390, "height": 800}
LONG = "A line that wraps more than once in a narrow card. " * 8
# The space between two cards on a computer, in 1-page.css.
BETWEEN = 24
EXAMPLES = Path(__file__).parents[1] / "examples"


class Gridded(LocalApp):
    side: bool = True
    long: bool = True
    wide: bool = False

    @override
    def page(self) -> Page:
        return Page(
            "Gridded",
            *self.cards(),
            side=Section("Panel", Text(LONG * 2)) if self.side else None,
        )

    def cards(self) -> list[Part | tuple[Part, ...]]:
        numbers = tuple(Number(f"N{index}", str(index)) for index in range(3))
        pair = (Section("Short", wide=self.wide), Section("Tall", Text(LONG)))
        if not self.long:
            return [pair]
        five = tuple(Number(f"F{index}", str(index)) for index in range(5))
        return [Section("Alone", Text("one")), numbers, pair, five]


class Tabled(LocalApp):
    asked: bool = True
    side: bool = False

    @override
    def page(self) -> Page:
        cells = tuple(f"A long text {index}" for index in range(9))
        return Page(
            "Tabled",
            Table("Many", cells, [cells]),
            side=Section("Panel", Text("one")) if self.side else None,
            wide=self.asked,
        )


class Filled(LocalApp):
    @override
    def page(self) -> Page:
        frame = Frame("Inner", "index.html", text="", on_message=print)
        return Page("Filled", fill=frame, wide=True)


def run(
    browser: str,
    folder: Path,
    app: LocalApp,
    size: ViewportSize,
    check: Callable[[Tab], Awaitable[None]],
) -> None:
    async def open_and_check() -> None:
        async with open_tab(browser, url) as tab:
            await tab.set_viewport_size(size)
            await check(tab)

    with serve_app(app, folder) as url:
        shared.run(open_and_check())


async def box(tab: Tab, selector: str) -> tuple[float, float, float, float]:
    """Find the left, top, right and bottom of a part.

    Returns
    -------
    tuple[float, float, float, float]
        The left, top, right and bottom, in pixels.
    """
    found = await tab.locator(selector).bounding_box()
    assert found is not None
    x, y = found["x"], found["y"]
    return x, y, x + found["width"], y + found["height"]


def card(label: str) -> str:
    """Find a card by its title or its label.

    Returns
    -------
    str
        The selector of the card.
    """
    titled = f"section:has(> h2:text-is('{label}'))"
    return f".cards :is([aria-label='{label}'], {titled})"


async def spans(tab: Tab, labels: list[str], columns: int) -> list[float]:
    """Count the columns that each card covers, from its width.

    Returns
    -------
    list[float]
        The columns of each card, which are whole numbers if it covers whole
        columns.
    """
    left, _, right, _ = await box(tab, ".cards")
    style = "cards => parseFloat(getComputedStyle(cards).rowGap)"
    gap: float = await tab.locator(".cards").evaluate(style)
    column = (right - left - (columns - 1) * gap) / columns
    found = []
    for label in labels:
        start, _, end, _ = await box(tab, card(label))
        found.append(round((end - start + gap) / (column + gap), 2))
        # The card starts on a column line.
        offset = (start - left) / (column + gap)
        assert offset == pytest.approx(round(offset), abs=0.02)
    return found


@in_each_browser
def test_columns(browser: str, tmp_path: Path) -> None:
    """Cards cover whole columns of the first 8, the side panel the last 4."""

    async def check(tab: Tab) -> None:
        await expect(tab.get_by_role("heading", name="Tall")).to_be_visible()
        assert await spans(tab, ["Alone"], 8) == [8]
        assert await spans(tab, ["Short", "Tall"], 8) == [4, 4]
        assert await spans(tab, ["N0", "N1", "N2"], 8) == [4, 4, 8]
        five = ["F0", "F1", "F2", "F3", "F4"]
        assert await spans(tab, five, 8) == [4, 4, 4, 4, 8]
        left, _, right, _ = await box(tab, "main > header")
        side_left, _, side_right, _ = await box(tab, "aside > section")
        assert side_right == pytest.approx(right, abs=1)
        column = (right - left - 11 * BETWEEN) / 12
        assert side_left - left == pytest.approx(8 * (column + BETWEEN), abs=1)

    run(browser, tmp_path, Gridded(), DESK, check)


@in_each_browser
def test_wider_page(browser: str, tmp_path: Path) -> None:
    """A page widened to 200% has room for three cards in one row."""

    async def check(tab: Tab) -> None:
        await tab.get_by_role("button", name="Light or dark").click()
        await tab.get_by_label("Page width, %").fill("200")
        await tab.keyboard.press("Escape")
        await expect(tab.locator("main")).to_have_css("max-width", "2200px")
        # The app draws the new columns one frame after the new width.
        first = tab.locator(card("N0"))
        await expect(first).to_have_attribute("style", re.compile(r"span 3"))
        assert await spans(tab, ["N0", "N1", "N2"], 8) == [3, 3, 2]
        assert await spans(tab, ["Short", "Tall"], 8) == [4, 4]

    run(browser, tmp_path, Gridded(), {"width": 2400, "height": 900}, check)


@in_each_browser
def test_wide(browser: str, tmp_path: Path) -> None:
    """A wide card gets 7 of 12 columns, and its own row beside a side panel."""

    async def check(tab: Tab) -> None:
        await expect(tab.get_by_role("heading", name="Tall")).to_be_visible()
        assert await spans(tab, ["Short", "Tall"], 12) == [7, 5]

    async def beside(tab: Tab) -> None:
        await expect(tab.get_by_role("heading", name="Tall")).to_be_visible()
        assert await spans(tab, ["Short", "Tall"], 8) == [8, 8]

    run(browser, tmp_path, Gridded(side=False, wide=True), DESK, check)
    run(browser, tmp_path, Gridded(wide=True), DESK, beside)


@in_each_browser
def test_asked_for_wide(browser: str, tmp_path: Path) -> None:
    """A page with `wide` has room for a table that else scrolls sideways."""
    hidden = "box => box.scrollWidth - box.clientWidth"

    async def check(tab: Tab) -> None:
        page = tab.locator("main")
        table = tab.get_by_role("group", name="Many")
        await expect(page).to_have_css("max-width", "1280px")
        assert await table.evaluate(hidden) == 0
        # The page is never wider than the window.
        await tab.set_viewport_size(NARROW)
        await expect(page).to_have_css("width", f"{NARROW['width']}px")
        # The user's own page width still counts.
        await tab.get_by_role("button", name="Light or dark").click()
        await tab.get_by_label("Page width, %").fill("50")
        await expect(page).to_have_css("max-width", "640px")
        # A phone's page is as wide as the phone, and the table scrolls.
        await tab.set_viewport_size(PHONE)
        await expect(page).to_have_css("width", f"{PHONE['width']}px")
        assert await table.evaluate(hidden) > 0
        width = await tab.evaluate("document.documentElement.scrollWidth")
        assert width == PHONE["width"]

    async def beside(tab: Tab) -> None:
        await expect(tab.locator("main")).to_have_css("max-width", "1280px")

    async def not_asked(tab: Tab) -> None:
        await expect(tab.locator("main")).to_have_css("max-width", "640px")
        table = tab.get_by_role("group", name="Many")
        assert await table.evaluate(hidden) > 0

    run(browser, tmp_path, Tabled(), DESK, check)
    run(browser, tmp_path, Tabled(side=True), DESK, beside)
    run(browser, tmp_path, Tabled(asked=False), DESK, not_asked)


@in_each_browser
def test_asked_for_wide_and_filled(browser: str, tmp_path: Path) -> None:
    """A page whose frame fills the window does so with `wide` too."""

    async def check() -> None:
        async with open_tab(browser, url) as tab:
            size: ViewportSize = {"width": 1600, "height": 900}
            await tab.set_viewport_size(size)
            await expect(tab.locator("main")).to_have_css("width", "1600px")

    with serve_framed(Filled(), tmp_path) as url:
        shared.run(check())


@in_each_browser
def test_columns_without_side(browser: str, tmp_path: Path) -> None:
    """Without a side panel, the cards share all 12 columns."""

    async def check(tab: Tab) -> None:
        await expect(tab.get_by_role("heading", name="Tall")).to_be_visible()
        assert await spans(tab, ["Alone"], 12) == [12]
        assert await spans(tab, ["Short", "Tall"], 12) == [6, 6]
        assert await spans(tab, ["N0", "N1", "N2"], 12) == [4, 4, 4]
        five = ["F0", "F1", "F2", "F3", "F4"]
        assert await spans(tab, five, 12) == [6, 6, 6, 6, 12]

    run(browser, tmp_path, Gridded(side=False), DESK, check)


@in_each_browser
def test_narrow(browser: str, tmp_path: Path) -> None:
    """Too narrow a window puts two cards to a row, then one, then a phone's."""

    async def check(tab: Tab) -> None:
        await expect(tab.get_by_role("heading", name="Tall")).to_be_visible()
        assert await spans(tab, ["N0", "N1", "N2"], 8) == [4, 4, 8]
        assert await spans(tab, ["Short", "Tall"], 8) == [8, 8]
        await tab.set_viewport_size(PHONE)
        short = await box(tab, card("Short"))
        tall = await box(tab, card("Tall"))
        assert short[0] == tall[0]
        assert short[2] == tall[2]
        assert short[3] < tall[1]
        width = await tab.evaluate("document.documentElement.scrollWidth")
        assert width == PHONE["width"]

    run(browser, tmp_path, Gridded(), NARROW, check)


@in_each_browser
def test_row_ends_level(browser: str, tmp_path: Path) -> None:
    """Cards side by side get the height of the tallest."""

    async def check(tab: Tab) -> None:
        await expect(tab.get_by_role("heading", name="Tall")).to_be_visible()
        _, short_top, _, short_bottom = await box(tab, card("Short"))
        _, tall_top, _, tall_bottom = await box(tab, card("Tall"))
        assert short_top == pytest.approx(tall_top, abs=1)
        assert short_bottom == pytest.approx(tall_bottom, abs=1)
        assert tall_bottom - tall_top > 2 * BETWEEN

    run(browser, tmp_path, Gridded(), DESK, check)


@in_each_browser
def test_short_page_ends_level(browser: str, tmp_path: Path) -> None:
    """The last card of a short page ends where the side panel ends."""

    async def check(tab: Tab) -> None:
        await expect(tab.get_by_role("heading", name="Tall")).to_be_visible()
        _, _, _, side = await box(tab, "aside > section")
        _, _, _, short = await box(tab, card("Short"))
        _, _, _, tall = await box(tab, card("Tall"))
        assert short == pytest.approx(side, abs=1)
        assert tall == pytest.approx(side, abs=1)
        # Its own text alone would end higher.
        text = await box(tab, f"{card('Tall')} > :last-child")
        assert text[3] < side - BETWEEN

    run(browser, tmp_path, Gridded(long=False), DESK, check)


@in_each_browser
def test_example(
    browser: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The example in examples/grid.py shows what the grid does."""
    monkeypatch.syspath_prepend(EXAMPLES)
    app = session.find("grid")
    assert issubclass(app, LocalApp)

    async def check(tab: Tab) -> None:
        await expect(tab.get_by_role("heading", name="Notes")).to_be_visible()
        assert await spans(tab, ["Air", "Soil", "Light"], 8) == [4, 4, 8]
        assert await spans(tab, ["Today", "This Week"], 8) == [4, 4]
        _, _, _, today = await box(tab, card("Today"))
        _, _, _, week = await box(tab, card("This Week"))
        assert today == pytest.approx(week, abs=1)
        # Its one line alone would end higher than the three of This Week.
        line = await box(tab, f"{card('Today')} > :last-child")
        assert line[3] < week - BETWEEN
        left, _, right, _ = await box(tab, "main > header")
        side_left, _, _, side = await box(tab, "aside > section")
        column = (right - left - 11 * BETWEEN) / 12
        assert side_left - left == pytest.approx(8 * (column + BETWEEN), abs=1)
        _, _, _, notes = await box(tab, card("Notes"))
        assert notes == pytest.approx(side, abs=1)
        text = await box(tab, f"{card('Notes')} > :last-child")
        assert text[3] < side - BETWEEN

    async def open_and_check() -> None:
        async with open_tab(browser, url) as tab:
            await tab.set_viewport_size(DESK)
            await check(tab)

    with serve_app(app(), tmp_path, EXAMPLES / "grid.py") as url:
        shared.run(open_and_check())
