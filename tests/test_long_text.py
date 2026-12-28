"""Tests that long names stay inside their cards on a phone."""

from functools import partial
from pathlib import Path

import pytest
from browsers import in_each_browser, shared
from playwright.async_api import FloatRect, Locator, ViewportSize, expect
from playwright.async_api import Page as Tab
from sample import Sample, run

from dreamland import (
    BarChart,
    Button,
    Code,
    Empty,
    Field,
    Fold,
    LineChart,
    Link,
    Number,
    Outline,
    Page,
    Part,
    Section,
    Sidebar,
    Status,
    Text,
    TextBox,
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

# How many lines a text has.
LINES = """text => {
    const range = document.createRange();
    range.selectNodeContents(text);
    return new Set([...range.getClientRects()].map(each => each.top)).size;
}"""

# Whether each mark below a line chart ends before the next one starts.
APART = """chart => {
    const { bottom } = chart.querySelector("path").getBoundingClientRect();
    const marks = [...chart.querySelectorAll("text")]
        .map(mark => mark.getBoundingClientRect())
        .filter(mark => mark.top > bottom);
    return marks.length > 1 && marks.every(
        (mark, index) => index === 0 || marks[index - 1].right < mark.left
    );
}"""

# Doubles the size of the text, as a user does.
LARGE = """() => {
    const { app } = document.documentElement.dataset;
    localStorage.setItem(`dreamland-size:${app}`, 28);
}"""
# The page counts its columns after the callbacks of the first frame, so the
# second frame has the new ones. WebKit on Linux can take 250 ms to draw one.
DRAWN = """() => new Promise(drawn => {
    requestAnimationFrame(() => requestAnimationFrame(drawn));
})"""


def size(width: int) -> ViewportSize:
    return {"width": width, "height": 844}


async def resize(tab: Tab, width: int) -> None:
    """Resize the window, and wait until the page shows its new columns."""
    await tab.set_viewport_size(size(width))
    await tab.evaluate(DRAWN)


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
            await resize(tab, width)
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
            await resize(tab, width)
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
        await resize(tab, 390)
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
            await resize(tab, width)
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
        await resize(tab, 390)
        assert await tab.locator("button.line").evaluate(SPILL) <= 1

    run(browser, tmp_path, build, check)


@in_each_browser
def test_number(browser: str, tmp_path: Path) -> None:
    """A long number is in smaller letters, because half of one is wrong."""
    texts = ("100,000", "1,000,000", "€12,345.90", "12,345,678.90")

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        a, b, c, d = (Number("Paid", text, icon="chat") for text in texts)
        inside = tuple(Number("Paid", text) for text in texts)
        # The spaces of this one do not break a line.
        spaces = Number("Paid", "12\u00a0345\u00a0678,90", icon="chat")
        return [
            (a, b),
            (c, d),
            Section("Card", inside, (spaces, Button("Pay", print))),
            Section("Alone", Number("Paid", texts[-1], icon="chat")),
        ]

    async def check(tab: Tab, _: Sample) -> None:
        for width in (*WIDTHS, 320, 430, 720):
            await resize(tab, width)
            for number in await tab.locator(".number").all():
                value = number.locator(".value")
                assert await value.evaluate(LINES) == 1
                assert await number.evaluate(SPILL) <= 0
        await resize(tab, 390)
        short = tab.locator(".value", has_text="100,000").first
        await expect(short).to_have_css("font-size", "28px")
        # With room, a long number keeps its size too.
        await resize(tab, 720)
        long = tab.locator(".value", has_text=texts[-1]).first
        await expect(long).to_have_css("font-size", "28px")
        # Large text, as the user can choose it.
        await resize(tab, 320)
        await tab.evaluate(LARGE)
        await tab.reload()
        await expect(tab.locator(".number")).to_have_count(10)
        for value in await tab.locator(".number .value").all():
            assert await value.evaluate(LINES) == 1
        for card in await tab.locator(".card").all():
            assert await card.evaluate(SPILL) <= 0

    run(browser, tmp_path, build, check)


@in_each_browser
def test_new_bar(browser: str, tmp_path: Path) -> None:
    """A chart scrolled to its end shows that a new bar waits there."""

    def build(sample: Sample) -> list[Part | tuple[Part, ...]]:
        count = 12 + len(sample.heard)
        days = {f"{day} December": 5.0 for day in range(1, count + 1)}
        return [
            BarChart("Days", days),
            BarChart("Few", {"Mon": 1}),
            Button("More", partial(sample.hear, "more")),
        ]

    async def check(tab: Tab, _: Sample) -> None:
        await resize(tab, 390)
        chart = tab.get_by_role("img", name="Days")
        # The keyboard can scroll it, and does not stop at one that fits.
        await expect(chart).to_have_attribute("tabindex", "0")
        few = tab.get_by_role("img", name="Few")
        await expect(few).not_to_have_attribute("tabindex", "0")
        await chart.evaluate("chart => chart.scrollLeft = chart.scrollWidth")
        await expect(chart).not_to_have_attribute("data-after", "")
        await tab.get_by_role("button", name="More").click()
        await expect(chart).to_have_attribute("data-after", "")

    run(browser, tmp_path, build, check)


@in_each_browser
def test_button_of_a_text_box(browser: str, tmp_path: Path) -> None:
    """A long button goes below its text box, and a short one stays beside."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [
            TextBox("Long", text="Summer", button=WORD, on_enter=print),
            TextBox("Short", text="Summer", button="Add", on_enter=print),
        ]

    async def check(tab: Tab, _: Sample) -> None:
        await resize(tab, 390)
        text = await box(tab.get_by_label("Long"))
        button = await box(tab.get_by_role("button", name=WORD))
        assert button["y"] >= text["y"] + text["height"]
        assert text["width"] > button["width"]
        text = await box(tab.get_by_label("Short"))
        button = await box(tab.get_by_role("button", name="Add"))
        assert button["y"] == text["y"]

    run(browser, tmp_path, build, check)


@pytest.mark.parametrize("browser", ["chromium", "webkit"])
def test_tabs_of_a_phone(browser: str, tmp_path: Path) -> None:
    """The end of a long name is cut, so no name is over another tab."""

    def pages(_: Sample) -> dict[str, Page]:
        links = (Link("Inbox", "one", note="1,284"), Link(MAIL, "one"))
        bar = Sidebar("Sample", *links, Link("Sent", "one"))
        return {"one": Page("One", sidebar=bar)}

    async def check(tab: Tab, _: Sample) -> None:
        phone = await (await shared.browser(browser)).new_context(
            viewport=size(390), is_mobile=True, has_touch=True
        )
        async with phone:
            page = await phone.new_page()
            await page.goto(f"{tab.url}#one")
            links = page.locator("nav a")
            await expect(links).to_have_count(3)
            for link in await links.all():
                name = await box(link.locator(".words"))
                around = await box(link)
                assert name["x"] >= around["x"]
                assert name["width"] <= around["width"]
            words = links.locator(".words")
            assert await words.nth(1).evaluate(DOTS)
            assert not await words.nth(2).evaluate(CUT)

    run(browser, tmp_path, lambda _: [], check, pages)


@in_each_browser
def test_bars(browser: str, tmp_path: Path) -> None:
    """Many bars scroll, with whole numbers, and all start at one height."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        many = {f"{day} December": 1284.0 for day in range(1, 12)}
        week = dict.fromkeys(["Mon", "Tue", "Wed", "Thu", "Fri"], 5.0)
        return [
            BarChart("Many", {**many, FILE: 1284}),
            BarChart("Week", week),
        ]

    async def check(tab: Tab, _: Sample) -> None:
        await resize(tab, 390)
        chart = tab.get_by_role("img", name="Many")
        await expect(chart).to_have_attribute("data-after", "")
        assert await tab.evaluate(FITS)
        for number in await chart.get_by_text("1.28K").all():
            assert await number.evaluate(LINES) == 1
        # Only the space breaks the line.
        name = await box(chart.get_by_text("3 December"))
        assert name["width"] > (await box(chart.locator("i").first))["width"]
        ends = [
            (await box(bar))["y"] + (await box(bar))["height"]
            for bar in await chart.locator("i").all()
        ]
        assert max(ends) - min(ends) < 1
        week = tab.get_by_role("img", name="Week")
        assert not await week.evaluate(CUT)

    run(browser, tmp_path, build, check)


@in_each_browser
def test_wide_marks(browser: str, tmp_path: Path) -> None:
    """Chinese letters are wider, so fewer marks fit below a line chart."""
    marks = [f"星期{day}上午" for day in "一二三四五六日"]

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [LineChart("Pages", {"A": range(1, 8)}, marks=marks)]

    async def check(tab: Tab, _: Sample) -> None:
        for width in (320, 390, 720):
            await resize(tab, width)
            assert await tab.locator(".lines svg").evaluate(APART)

    run(browser, tmp_path, build, check)
