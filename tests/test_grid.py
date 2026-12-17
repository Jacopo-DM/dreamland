"""Tests of the parts that stand in a grid."""

from pathlib import Path

import pytest
from browsers import in_each_browser
from playwright.async_api import Page as Tab
from playwright.async_api import ViewportSize, expect
from sample import Sample, run

from dreamland import (
    Button,
    Grid,
    Number,
    Panel,
    Part,
    Section,
    Text,
    TextBox,
)

DESK: ViewportSize = {"width": 1400, "height": 1000}
# One more than fills a row of two or three.
MANY = 7
# The largest iPhone.
PHONE: ViewportSize = {"width": 440, "height": 956}


# Every part of the grid starts at the same left edge.
ONE_COLUMN = """() => new Set([...document.querySelectorAll(".grid > *")]
    .map(part => part.getBoundingClientRect().left)).size === 1"""


async def rows(tab: Tab, parts: str) -> list[list[tuple[float, float]]]:
    """Find the left edge and the width of each part, row by row.

    Returns
    -------
    list[list[tuple[float, float]]]
        The rounded edge and width of each part, in a list for each row.
    """
    boxes: list[list[float]] = await tab.locator(parts).evaluate_all(
        "all => all.map(part => part.getBoundingClientRect())"
        ".map(box => [box.top, box.left, box.width].map(Math.round))"
    )
    found: dict[float, list[tuple[float, float]]] = {}
    for top, left, width in boxes:
        found.setdefault(top, []).append((left, width))
    return list(found.values())


@in_each_browser
@pytest.mark.parametrize("kind", ["panels", "numbers", "sections"])
def test_grid(browser: str, kind: str, tmp_path: Path) -> None:
    """Equally wide columns line up, and a phone has one."""

    def part(number: int) -> Part:
        if kind == "panels":
            # A long word or a large height changes no width.
            return Panel(f"Panel {number}", Text("long" * 50 * (number % 2)))
        if kind == "numbers":
            return Number(f"Number {number}", str(number))
        return Section(f"Section {number}", wide=number == 1)

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        grid = Grid(*map(part, range(MANY)))
        return [Section("Panels", grid) if kind == "panels" else grid]

    async def check(tab: Tab, _: Sample) -> None:
        await tab.set_viewport_size(DESK)
        await expect(tab.locator(".grid > *")).to_have_count(MANY)
        first, *others = await rows(tab, ".grid > *")
        assert len(first) > 1
        assert others
        assert len({width for _, width in first}) == 1
        # Also in the last row, which is not full.
        assert len(others[-1]) < len(first)
        assert all(row == first[: len(row)] for row in others)

        await tab.set_viewport_size(PHONE)
        # The page picks the columns of cards only once a ResizeObserver has
        # reported the new width, which Playwright does not wait for.
        await tab.wait_for_function(ONE_COLUMN)
        edges = await rows(tab, ".grid > *")
        assert len(edges) == MANY
        assert all(row == edges[0] for row in edges)
        wide = await tab.evaluate("document.documentElement.scrollWidth")
        assert wide == PHONE["width"]

    run(browser, tmp_path, build, check)


@in_each_browser
def test_tuple(browser: str, tmp_path: Path) -> None:
    """The parts of a tuple still fill its width."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [Section("Two", (Panel("A"), Panel("B")), Grid(Panel("C")))]

    async def check(tab: Tab, _: Sample) -> None:
        await tab.set_viewport_size(DESK)
        [[_first, (left, width)]] = await rows(tab, ".line > .panel")
        [[(start, whole)]] = await rows(tab, ".grid")
        assert left + width == pytest.approx(start + whole, abs=1)
        [[(_left, narrow)]] = await rows(tab, ".grid > .panel")
        assert narrow < width

    run(browser, tmp_path, build, check)


@in_each_browser
def test_new_card_in_a_grid(browser: str, tmp_path: Path) -> None:
    """What the user typed stays when a card comes, and none is no card."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        box = TextBox("Name", on_enter=app.hear, button="Go")
        add = Button("Add", lambda: app.hear("new"))
        new = map(Section, app.heard)
        return [Grid(), Grid(*new, Section("Box", box)), Section("Use", add)]

    async def check(tab: Tab, _: Sample) -> None:
        await expect(tab.locator(".card")).to_have_count(2)
        box = tab.get_by_role("textbox", name="Name")
        await box.fill("typed")
        await tab.get_by_role("button", name="Add").click()
        await expect(tab.get_by_role("heading", name="new")).to_have_count(1)
        await expect(box).to_have_value("typed")

    run(browser, tmp_path, build, check)
