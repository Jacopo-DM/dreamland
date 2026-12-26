"""Tests that long names stay inside their cards on a phone."""

from pathlib import Path

import pytest
from browsers import in_each_browser
from playwright.async_api import FloatRect, Locator, ViewportSize, expect
from playwright.async_api import Page as Tab
from sample import Sample, run

from dreamland import (
    Button,
    Code,
    Empty,
    Field,
    Fold,
    LineChart,
    Link,
    Outline,
    Page,
    Part,
    Section,
    Sidebar,
    Status,
    Text,
    Twig,
)

FILE = "IMG_20250914_183022_HDR_portrait_edited_edited.HEIC"
MAIL = "bartholomew.fitzgerald@northwind-industries-holdings.example.com"
WORD = "Benachrichtigungseinstellungen"
# The first is a window of 320 pixels less the folded sidebar.
WIDTHS = (253, 390)
FITS = "document.documentElement.scrollWidth <= innerWidth"
# Whether a text is wider than its box.
CUT = "text => text.scrollWidth > text.clientWidth"
# Whether such a text ends in three dots, which a grid does not draw.
DOTS = """text => {
    const { display, textOverflow } = getComputedStyle(text);
    return display === "block" && textOverflow === "ellipsis";
}"""
# How far the texts of a card reach over its left and right edge.
SPILL = """card => {
    const edge = card.getBoundingClientRect();
    const walk = document.createTreeWalker(card, NodeFilter.SHOW_TEXT);
    const over = [0];
    while (walk.nextNode()) {
        const range = document.createRange();
        range.selectNodeContents(walk.currentNode);
        for (const text of range.getClientRects()) {
            over.push(edge.left - text.left, text.right - edge.right);
        }
    }
    return Math.max(...over);
}"""

# Where the first line of a name in a legend is.
FIRST_LINE = """name => {
    const range = document.createRange();
    range.selectNodeContents(name.lastChild);
    return range.getClientRects()[0].toJSON();
}"""


def size(width: int) -> ViewportSize:
    return {"width": width, "height": 844}


async def box(found: Locator) -> FloatRect:
    place = await found.bounding_box()
    assert place is not None
    return place


def expect_inside(browser: str, folder: Path, part: Part, around: str) -> None:
    """Check that the texts in ``around`` do not reach over its edge."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [Section("Card", part)]

    async def check(tab: Tab, _: Sample) -> None:
        for width in WIDTHS:
            await tab.set_viewport_size(size(width))
            found = tab.locator(around)
            await expect(found).to_be_visible()
            assert await found.evaluate(SPILL) <= 1
            assert await tab.evaluate(FITS)

    run(browser, folder, build, check)


def press() -> None:
    """Do nothing, because no test presses the button."""


@in_each_browser
@pytest.mark.parametrize(
    ("part", "around"),
    [
        (Fold(FILE, Text("inside"), count=1_000_000), ".card"),
        (Empty(f"No files in {FILE}"), ".card"),
        (Empty(FILE, Button(f"Open {WORD}", press)), ".card"),
        (Button(WORD, press, kind="main"), ".card button"),
        (Status(FILE), ".card .status"),
        (Link(FILE, note=MAIL), ".card"),
        (Field(FILE, Text("inside")), ".card"),
        (
            LineChart("Pages", {MAIL: (1, 2), FILE: (3, 4)}, marks=("A", "B")),
            ".card",
        ),
    ],
    ids=[
        "fold",
        "empty",
        "empty-button",
        "button",
        "status",
        "link",
        "field",
        "line-chart",
    ],
)
def test_inside(browser: str, tmp_path: Path, part: Part, around: str) -> None:
    """A long name goes on in the next line, and not out of its card."""
    expect_inside(browser, tmp_path, part, around)


@in_each_browser
def test_outline(browser: str, tmp_path: Path) -> None:
    """A long badge goes below a long text, and stays beside a short one."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        late = Status("Invitation expired 12 days ago")
        twigs = (Twig(MAIL, status=late), Twig("Dune", status=Status("Read")))
        return [Section("Card", Outline("People", Twig("All", *twigs)))]

    async def check(tab: Tab, _: Sample) -> None:
        for width in WIDTHS:
            await tab.set_viewport_size(size(width))
            assert await tab.locator(".card").evaluate(SPILL) <= 1
            assert await tab.evaluate(FITS)
            __, long, short = await tab.locator(".twig").all()
            text = await box(long.locator("span").first)
            badge = await box(long.locator(".status"))
            assert badge["y"] >= text["y"] + text["height"]
            assert text["width"] > (await box(long))["width"] / 2
            text = await box(short.locator("span").first)
            badge = await box(short.locator(".status"))
            assert badge["x"] >= text["x"] + text["width"]

    run(browser, tmp_path, build, check)


@in_each_browser
def test_count_in_the_folded_sidebar(browser: str, tmp_path: Path) -> None:
    """A long count is below the letter of its link, and a short one above."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [Link("Open", "counts")]

    def pages(_: Sample) -> dict[str, Page]:
        links = (
            Link("Few", note="12"),
            Link("Many", note="1,000,000"),
            Link("Most", note="100,000,000"),
        )
        return {"counts": Page("Counts", sidebar=Sidebar("Sample", *links))}

    async def check(tab: Tab, _: Sample) -> None:
        await tab.set_viewport_size(size(390))
        await tab.get_by_role("link", name="Open").click()
        await expect(tab.locator("nav a")).to_have_count(3)
        few, many, most = await tab.locator("nav a").all()
        for link in (many, most):
            letter = await box(link.locator(".letter"))
            count = await box(link.locator(".count"))
            assert count["y"] >= letter["y"] + letter["height"]
            # One line, because half a number reads as another number.
            assert count["height"] < letter["height"]
        assert not await many.locator(".count").evaluate(CUT)
        assert await most.locator(".count").evaluate(CUT)
        assert await most.locator(".count").evaluate(DOTS)
        assert (await box(few.locator(".count")))["y"] == (await box(few))["y"]

    run(browser, tmp_path, build, check, pages)


@in_each_browser
def test_legend(browser: str, tmp_path: Path) -> None:
    """The stroke of a line stays beside the first line of its long name."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        lines = {MAIL: (1, 2), FILE: (3, 4)}
        return [LineChart("Pages", lines, marks=("A", "B"))]

    async def check(tab: Tab, _: Sample) -> None:
        for width in WIDTHS:
            await tab.set_viewport_size(size(width))
            names = tab.locator(".lines figcaption span")
            await expect(names).to_have_count(2)
            for name in await names.all():
                first: FloatRect = await name.evaluate(FIRST_LINE)
                stroke = await box(name.locator("i"))
                assert stroke["x"] + stroke["width"] <= first["x"]
                assert first["y"] < stroke["y"] < first["y"] + first["height"]

    run(browser, tmp_path, build, check)


@in_each_browser
def test_line_of_code(browser: str, tmp_path: Path) -> None:
    """A long line that the user can choose is as wide as its text."""

    def choose(_: int) -> None:
        """Do nothing, because the test chooses no line."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [Code(MAIL * 3, on_line=choose)]

    async def check(tab: Tab, _: Sample) -> None:
        await tab.set_viewport_size(size(390))
        assert await tab.locator("button.line").evaluate(SPILL) <= 1

    run(browser, tmp_path, build, check)
