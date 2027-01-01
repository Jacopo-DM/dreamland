"""Tests of the light looks."""

from itertools import pairwise
from keyword import kwlist
from math import ceil
from pathlib import Path
from typing import Literal, override

import pytest
from browsers import blank_page, in_each_browser, open_tab, serve_app, shared
from contrast import contrast, measure, measure_border
from framed import Framed, serve_framed
from kinds import Kinds
from parts_page import GALLERY
from playwright.async_api import FloatRect, Locator, Route, ViewportSize, expect
from playwright.async_api import Page as Tab
from sample import Sample, run

from dreamland import (
    Button,
    Checkbox,
    Code,
    DateBox,
    LineChart,
    Link,
    LocalApp,
    Number,
    NumberBox,
    Page,
    Panel,
    Part,
    Section,
    Sidebar,
    Table,
    Text,
    TextBox,
    session,
)
from dreamland.model import Model
from dreamland.theme import Ivory, Silver, Theme

DARK = "#21242b"
SILVER = "#e8ebf3"
IVORY = "#f3ede3"
WHITE_TEXT = "rgb(255, 255, 255)"
SILVER_TEXT = "rgb(23, 27, 42)"
IVORY_TEXT = "rgb(34, 26, 18)"


SIZES: list[ViewportSize] = [
    {"width": 1280, "height": 900},
    {"width": 390, "height": 700},
]
# Where the text of the title ends.
RIGHT_OF_TITLE = """() => {
    const range = document.createRange();
    range.selectNodeContents(document.querySelector("h1"));
    return range.getBoundingClientRect().right;
}"""

DAMAGE_SIZE = """size => {
    const { app } = document.documentElement.dataset;
    localStorage.setItem(`dreamland-size:${app}`, size);
}"""
DAMAGE_WIDTH = """width => {
    const { app } = document.documentElement.dataset;
    localStorage.setItem(`dreamland-width:${app}`, width);
}"""
DAMAGE_SPACING = """spacing => {
    const { app } = document.documentElement.dataset;
    localStorage.setItem(`dreamland-spacing:${app}`, spacing);
}"""


class Wide(Framed):
    """An app whose header has more than one line."""

    title: str = "A long title that needs more than one line on a phone"

    @override
    def page(self) -> Page:
        buttons = tuple(Button(f"Button {n}", self.press) for n in range(9))
        return super().page().model_copy(update={"top": buttons})


async def box(found: Locator) -> FloatRect:
    place = await found.bounding_box()
    assert place is not None
    return place


def build(_: Sample) -> list[Part | tuple[Part, ...]]:
    return [Text("Some text")]


async def expect_look(tab: Tab, page: str, text: str) -> None:
    await expect(tab.get_by_text("Some text")).to_have_css("color", text)
    await expect(tab.locator("html")).to_have_css("--page", page)


@in_each_browser
def test_device_changes(browser: str, tmp_path: Path) -> None:
    """An open page follows the device from dark to light and back."""

    async def check(tab: Tab, _: Sample) -> None:
        await expect_look(tab, DARK, WHITE_TEXT)
        await tab.emulate_media(color_scheme="light")
        await expect_look(tab, SILVER, SILVER_TEXT)
        await tab.reload()
        await expect_look(tab, SILVER, SILVER_TEXT)
        await tab.emulate_media(color_scheme="dark")
        await expect_look(tab, DARK, WHITE_TEXT)

    run(browser, tmp_path, build, check)


async def choose(tab: Tab, look: str) -> None:
    await tab.get_by_role("button", name="Light or dark").click()
    menu = tab.get_by_role("group", name="Light or dark")
    await menu.get_by_role("button", name=look).click()
    await expect(menu).to_be_hidden()


async def expect_chosen(tab: Tab, look: str) -> None:
    """Expect one line of the menu to be marked, and leave the menu closed."""
    opener = tab.get_by_role("button", name="Light or dark")
    await opener.click()
    menu = tab.get_by_role("group", name="Light or dark")
    # The second one is the spacing.
    pressed = menu.get_by_role("button", pressed=True)
    await expect(pressed).to_have_text([f"{look}✓", "Compact"])
    # Four looks, three spacings, two for the size of the text and two for
    # the width.
    await expect(menu.get_by_role("button")).to_have_count(11)
    await opener.click()
    await expect(menu).to_be_hidden()


@in_each_browser
def test_switch(browser: str, tmp_path: Path) -> None:
    """A look that the user chose wins over the device, also later."""

    async def check(tab: Tab, _: Sample) -> None:
        await expect_chosen(tab, "Same as the device")
        for look, page, text in (
            ("Silver", SILVER, SILVER_TEXT),
            ("Ivory", IVORY, IVORY_TEXT),
        ):
            await choose(tab, look)
            await expect_look(tab, page, text)
            await tab.reload()
            await expect_look(tab, page, text)
            await expect_chosen(tab, look)
        await tab.emulate_media(color_scheme="light")
        await choose(tab, "Dark")
        await expect_look(tab, DARK, WHITE_TEXT)
        await tab.reload()
        await expect_look(tab, DARK, WHITE_TEXT)
        await expect_chosen(tab, "Dark")

    run(browser, tmp_path, build, check)


# Opens the menu, and says how far it then is from its place below the button.
# The browser may draw the page before it tells the page that the menu is open,
# so the menu must be there at once.
OPENS = """button => {
    button.click();
    const { left, top, width } = document.querySelector(":popover-open")
        .getBoundingClientRect();
    const place = button.getBoundingClientRect();
    const last = document.documentElement.clientWidth - 8 - width;
    return [left - Math.min(place.left, last), top - place.bottom - 4];
}"""


@in_each_browser
@pytest.mark.parametrize("size", SIZES, ids=["wide", "phone"])
def test_switch_opens_in_place(
    browser: str, size: ViewportSize, tmp_path: Path
) -> None:
    """The menu does not flash elsewhere, also when the window has changed."""

    async def check(tab: Tab, _: Sample) -> None:
        await tab.set_viewport_size(size)
        button = tab.get_by_role("button", name="Light or dark")
        assert await button.evaluate(OPENS) == pytest.approx([0, 0], abs=0.1)
        await tab.keyboard.press("Escape")
        await tab.set_viewport_size({"width": 600, "height": 800})
        assert await button.evaluate(OPENS) == pytest.approx([0, 0], abs=0.1)

    run(browser, tmp_path, build, check)


@in_each_browser
def test_switch_light(browser: str, tmp_path: Path) -> None:
    """A light device shows the light look that the user chose last."""

    async def check(tab: Tab, _: Sample) -> None:
        await choose(tab, "Silver")
        await choose(tab, "Ivory")
        await choose(tab, "Dark")
        await choose(tab, "Same as the device")
        await expect_look(tab, DARK, WHITE_TEXT)
        await tab.emulate_media(color_scheme="light")
        await expect_look(tab, IVORY, IVORY_TEXT)
        await tab.reload()
        await expect_look(tab, IVORY, IVORY_TEXT)
        await expect_chosen(tab, "Same as the device")

    run(browser, tmp_path, build, check)


@in_each_browser
def test_text_size(browser: str, tmp_path: Path) -> None:
    """The user can change the size of the text, and the app remembers it."""

    async def check(tab: Tab, _: Sample) -> None:
        text = tab.get_by_text("Some text")
        opener = tab.get_by_role("button", name="Light or dark")
        size = tab.get_by_label("Text size")
        smaller = tab.get_by_role("button", name="Smaller text")
        larger = tab.get_by_role("button", name="Larger text")
        await expect(text).to_have_css("font-size", "14px")
        await opener.click()
        await expect(size).to_have_value("14")
        place = await box(larger)
        await larger.click()
        await expect(text).to_have_css("font-size", "15px")
        for _press in range(3):
            await smaller.click()
        await expect(text).to_have_css("font-size", "12px")
        await size.fill("40")
        await expect(text).to_have_css("font-size", "40px")
        await expect(larger).to_be_disabled()
        # The buttons do not move away from the pointer.
        assert await box(larger) == place
        await size.fill("5")
        await expect(text).to_have_css("font-size", "5px")
        await expect(smaller).to_be_disabled()
        for typed, kept in (
            ("99", "40"),
            ("", "40"),
            ("1", "5"),
            ("20.4", "20"),
        ):
            await size.fill(typed)
            await size.press("Enter")
            await expect(size).to_have_value(kept)
            await expect(text).to_have_css("font-size", f"{kept}px")
        await tab.reload()
        await expect(text).to_have_css("font-size", "20px")
        await opener.click()
        await expect(size).to_have_value("20")
        # The menu cannot have saved these.
        for damaged in ("abc", "", "0", "41", "14.5"):
            await tab.evaluate(DAMAGE_SIZE, damaged)
            await tab.reload()
            await expect(text).to_have_css("font-size", "14px")
            await opener.click()
            await expect(size).to_have_value("14")

    run(browser, tmp_path, build, check)


def build_spaced(sample: Sample) -> list[Part | tuple[Part, ...]]:
    return [
        Section(
            "Prices",
            Button("Buy", lambda: None),
            TextBox("Item to buy", on_enter=sample.hear),
            Table("Prices", ["Item", "Price"], [("Milk", "22")]),
        ),
        Section("Notes", Text("Some text")),
    ]


class Spaces(Model):
    """The sizes that a spacing sets, in pixels."""

    button: int
    padding: int
    gap: int
    between: int
    row: float


COMPACT = Spaces(button=34, padding=16, gap=8, between=24, row=4.5)
NORMAL = Spaces(button=40, padding=20, gap=12, between=32, row=8)
ROOMY = Spaces(button=44, padding=26, gap=16, between=40, row=10.5)
# On a phone, a button keeps the height that a finger needs.
PHONE_COMPACT = Spaces(button=44, padding=16, gap=8, between=16, row=4.5)
PHONE_NORMAL = Spaces(button=44, padding=20, gap=12, between=24, row=8)
PHONE_ROOMY = Spaces(button=44, padding=26, gap=16, between=32, row=10.5)


async def expect_spaces(tab: Tab, spaces: Spaces) -> None:
    """Expect the sizes of the page that `build_spaced` makes."""
    card = tab.locator(".card").first
    await expect(card).to_have_css("padding-top", f"{spaces.padding}px")
    await expect(card).to_have_css("row-gap", f"{spaces.gap}px")
    await expect(tab.locator(".cards")).to_have_css(
        "row-gap", f"{spaces.between}px"
    )
    # A text box is as high as the button that may stand beside it.
    for place in (
        tab.get_by_role("button", name="Buy"),
        tab.get_by_role("textbox"),
    ):
        await expect(place).to_have_css("height", f"{spaces.button}px")
    for cell in ("th", "td"):
        await expect(tab.locator(cell).first).to_have_css(
            "padding-top", f"{spaces.row:g}px"
        )


async def space(tab: Tab, spacing: str) -> None:
    """Choose a spacing, and leave the menu closed."""
    opener = tab.get_by_role("button", name="Light or dark")
    await opener.click()
    chosen = tab.get_by_role("group", name="Spacing").get_by_role(
        "button", name=spacing
    )
    await chosen.click()
    await expect(chosen).to_have_attribute("aria-pressed", "true")
    await opener.click()
    await expect(chosen).to_be_hidden()


@in_each_browser
def test_spacing(browser: str, tmp_path: Path) -> None:
    """An app starts compact, and remembers the spacing that the user chose."""

    async def check(tab: Tab, _: Sample) -> None:
        await expect_spaces(tab, COMPACT)
        opener = tab.get_by_role("button", name="Light or dark")
        place = await box(opener)
        # The menu's button is 40 pixels wide with each spacing, and the header
        # keeps 12 more free beside it.
        header = tab.locator("main > header")
        await expect(header).to_have_css("padding-right", "52px")
        await space(tab, "Normal")
        await expect_spaces(tab, NORMAL)
        await tab.reload()
        await expect_spaces(tab, NORMAL)
        await space(tab, "Roomy")
        await expect_spaces(tab, ROOMY)
        # The button of the menu stays in its place.
        assert await box(opener) == place
        await space(tab, "Compact")
        await expect_spaces(tab, COMPACT)
        # The menu cannot have saved these.
        for damaged in ("abc", "", "constructor"):
            await tab.evaluate(DAMAGE_SPACING, damaged)
            await tab.reload()
            await expect_spaces(tab, COMPACT)
            await expect_chosen(tab, "Same as the device")

    run(browser, tmp_path, build_spaced, check)


@in_each_browser
def test_spacing_phone(browser: str, tmp_path: Path) -> None:
    """On a phone, a button keeps the height that a finger needs."""

    async def check(tab: Tab, _: Sample) -> None:
        await tab.set_viewport_size({"width": 390, "height": 700})
        await expect_spaces(tab, PHONE_COMPACT)
        await space(tab, "Normal")
        await expect_spaces(tab, PHONE_NORMAL)
        await space(tab, "Roomy")
        await expect_spaces(tab, PHONE_ROOMY)
        # The narrowest phone shows the three spacings whole.
        await tab.set_viewport_size({"width": 320, "height": 700})
        await tab.get_by_role("button", name="Light or dark").click()
        spacings = tab.get_by_role("group", name="Spacing").locator("div")
        # Playwright's to_have_js_property crashes Firefox here.
        whole, shown = await spacings.evaluate(
            "strip => [strip.scrollWidth, strip.clientWidth]"
        )
        assert whole == shown

    run(browser, tmp_path, build_spaced, check)


@in_each_browser
def test_spacing_headers(browser: str, tmp_path: Path) -> None:
    """The top of the page and that of the sidebar stay in line."""

    def pages(_: Sample) -> dict[str, Page]:
        sidebar = Sidebar("Sample", Link("One", "one"))
        top = (Button("New", lambda: None),)
        return {"one": Page("One", top=top, sidebar=sidebar)}

    async def check(tab: Tab, _: Sample) -> None:
        await tab.set_viewport_size({"width": 1280, "height": 700})
        await tab.evaluate("location.hash = 'one'")
        for spacing in ("Compact", "Normal", "Roomy"):
            await space(tab, spacing)
            line, name = [
                await box(tab.locator(place))
                for place in ("main > header", ".sidebar header")
            ]
            assert line["y"] + line["height"] == name["y"] + name["height"]
            menu, fold, new = [
                await box(place)
                for place in (
                    tab.locator(".look > button"),
                    tab.locator(".sidebar header button"),
                    tab.get_by_role("button", name="New"),
                )
            ]
            assert menu["y"] == fold["y"] == new["y"], spacing
            assert menu["height"] == fold["height"] == new["height"], spacing

    run(browser, tmp_path, lambda _: [], check, pages)


@in_each_browser
def test_spacing_links_phone(browser: str, tmp_path: Path) -> None:
    """On a phone, a finger does not press the link of the row above."""

    def build_links(_: Sample) -> list[Part | tuple[Part, ...]]:
        rows = [(Link("Milk", "one"),), (Link("Bread", "one"),)]
        return [Table("Items", ["Item"], rows)]

    async def check(tab: Tab, _: Sample) -> None:
        await tab.set_viewport_size({"width": 390, "height": 700})
        first, second = [
            await box(row) for row in await tab.locator("td").all()
        ]
        assert second["y"] - first["y"] >= PHONE_COMPACT.button

    run(browser, tmp_path, build_links, check)


@in_each_browser
def test_spacing_other_tab(browser: str, tmp_path: Path) -> None:
    """A second tab of the app changes its spacing at once."""

    async def check(tab: Tab, _: Sample) -> None:
        other = await tab.context.new_page()
        await other.goto(tab.url)
        await space(tab, "Roomy")
        await expect_spaces(other, ROOMY)

    run(browser, tmp_path, build_spaced, check)


@in_each_browser
def test_page_width(browser: str, tmp_path: Path) -> None:
    """The user can widen the page in percent, and the app remembers it."""

    async def check(tab: Tab, _: Sample) -> None:
        page = tab.locator("main")
        opener = tab.get_by_role("button", name="Light or dark")
        width = tab.get_by_label("Page width, %")
        narrower = tab.get_by_role("button", name="Narrower page")
        wider = tab.get_by_role("button", name="Wider page")
        # A page of text is at most 640 px wide.
        await expect(page).to_have_css("max-width", "640px")
        await opener.click()
        await expect(width).to_have_value("100")
        await wider.click()
        await expect(page).to_have_css("max-width", "704px")
        await narrower.click()
        await narrower.click()
        await expect(page).to_have_css("max-width", "576px")
        await width.fill("200")
        await expect(page).to_have_css("max-width", "1280px")
        await expect(wider).to_be_disabled()
        await width.fill("50")
        await expect(page).to_have_css("max-width", "320px")
        await expect(narrower).to_be_disabled()
        for typed, kept in (
            ("999", "200"),
            ("", "200"),
            ("1", "50"),
            ("125", "130"),
        ):
            await width.fill(typed)
            await width.press("Enter")
            await expect(width).to_have_value(kept)
        await expect(page).to_have_css("max-width", "832px")
        await tab.reload()
        await expect(page).to_have_css("max-width", "832px")
        # The menu cannot have saved these.
        for damaged in ("abc", "", "49", "201", "120.5"):
            await tab.evaluate(DAMAGE_WIDTH, damaged)
            await tab.reload()
            await expect(page).to_have_css("max-width", "640px")
            await opener.click()
            await expect(width).to_have_value("100")
        # A phone keeps its width.
        await tab.evaluate(DAMAGE_WIDTH, "50")
        await tab.set_viewport_size({"width": 390, "height": 700})
        await tab.reload()
        await expect(page).to_have_css("max-width", "640px")

    run(browser, tmp_path, build, check)


@in_each_browser
def test_text_size_chart(browser: str, tmp_path: Path) -> None:
    """The space around a chart's lines grows with its letters."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [LineChart("Two", {"A": [0, 5]}, marks=["x", "y"])]

    async def check(tab: Tab, _: Sample) -> None:
        line = tab.locator("polyline")
        letters = tab.locator("svg text").first
        drawing = tab.locator("svg[role=img]")
        width = (await box(drawing))["width"]
        # The lines are three eighths as high as the chart is wide.
        high = width * 3 / 8
        right = f"{width - 10:g}"
        await expect(line).to_have_attribute(
            "points", f"34,{12 + high:g} {right},{12 + high / 6:g}"
        )
        await expect(letters).to_have_css("font-size", "12px")
        await tab.get_by_role("button", name="Light or dark").click()
        await tab.get_by_label("Text size").fill("28")
        await expect(line).to_have_attribute(
            "points", f"68,{24 + high:g} {right},{24 + high / 6:g}"
        )
        await expect(letters).to_have_css("font-size", "24px")
        # A wider drawing would stretch the letters too.
        assert (await box(drawing))["width"] == width

    run(browser, tmp_path, build, check)


@in_each_browser
def test_chart_letters(browser: str, tmp_path: Path) -> None:
    """A line chart's letters keep their size, and its marks never touch."""
    months = ("Jan", "Feb", "March", "April", "May", "June", "July", "Aug")

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [LineChart("Year", {"A": range(8)}, marks=months)]

    async def check(tab: Tab, _: Sample) -> None:
        marks = tab.locator("svg > text")
        for width, count in ((1280, 8), (375, 6)):
            await tab.set_viewport_size({"width": width, "height": 800})
            await expect(marks).to_have_count(count)
            size = await tab.locator("svg[role=img]").evaluate(
                "svg => 12 * svg.getScreenCTM().a"
            )
            assert size == pytest.approx(12, abs=0.05)
            places = [await box(mark) for mark in await marks.all()]
            assert all(
                left["x"] + left["width"] < right["x"]
                for left, right in pairwise(places)
            )

    run(browser, tmp_path, build, check)


@in_each_browser
def test_switch_per_app(browser: str, tmp_path: Path) -> None:
    """The look of one app leaves another app at the same address alone."""

    async def check(tab: Tab, _: Sample) -> None:
        await choose(tab, "Ivory")
        await tab.route("**/", rename)
        await tab.reload()
        await expect_look(tab, DARK, WHITE_TEXT)
        await expect_chosen(tab, "Same as the device")

    async def rename(route: Route) -> None:
        answer = await route.fetch()
        page = await answer.text()
        body = page.replace('data-app="downloads"', 'data-app="other"')
        assert body != page
        await route.fulfill(response=answer, body=body)

    run(browser, tmp_path, build, check)


@in_each_browser
def test_switch_other_tab(browser: str, tmp_path: Path) -> None:
    """A second tab of the app changes at once."""

    async def check(tab: Tab, _: Sample) -> None:
        other = await tab.context.new_page()
        await other.goto(tab.url)
        await expect_look(other, DARK, WHITE_TEXT)
        await choose(tab, "Ivory")
        await expect_look(other, IVORY, IVORY_TEXT)
        await expect_chosen(other, "Ivory")

    run(browser, tmp_path, build, check)


@in_each_browser
def test_text_size_other_tab(browser: str, tmp_path: Path) -> None:
    """A number half typed in one tab gives way to a size from another."""

    async def check(tab: Tab, _: Sample) -> None:
        other = await tab.context.new_page()
        await other.goto(tab.url)
        size = tab.get_by_label("Text size")
        await tab.get_by_role("button", name="Light or dark").click()
        await size.fill("1")
        await other.get_by_role("button", name="Light or dark").click()
        await other.get_by_label("Text size").fill("20")
        await expect(size).to_have_value("20")
        await expect(tab.get_by_text("Some text")).to_have_css(
            "font-size", "20px"
        )

    run(browser, tmp_path, build, check)


@in_each_browser
@pytest.mark.parametrize("size", SIZES, ids=["wide", "phone"])
@pytest.mark.parametrize("fill", [True, False], ids=["window", "cards"])
def test_switch_place(
    browser: str, size: ViewportSize, *, fill: bool, tmp_path: Path
) -> None:
    """The switch is at the top right, and covers nothing in the header."""

    async def check() -> None:
        async with open_tab(browser, url) as tab:
            await tab.set_viewport_size(size)
            switch = await box(tab.locator("header > .look"))
            header = await box(tab.locator("header"))
            right = header["x"] + header["width"]
            margin = 16 if fill else 0
            assert switch["x"] + switch["width"] == right - margin
            buttons = tab.locator("header > button")
            assert await buttons.count() > 0
            for button in await buttons.all():
                other = await box(button)
                assert (
                    other["x"] + other["width"] <= switch["x"]
                    or other["y"] >= switch["y"] + switch["height"]
                )
            text = await tab.evaluate(RIGHT_OF_TITLE)
            assert text <= switch["x"]

    app = Wide(fill=fill)
    with serve_framed(app, tmp_path) as url:
        shared.run(check())


COLOURED = """<!doctype html>
<body style="color: var(--dreamland-text)"><p>Inside</p><p id="heard"></p>
<script>
    const texts = [];
    addEventListener("message", (event) => {
        texts.push(event.data);
        heard.textContent = texts.join("|");
    });
</script>
"""


@in_each_browser
@pytest.mark.parametrize("fill", [True, False], ids=["window", "cards"])
def test_frame(browser: str, *, fill: bool, tmp_path: Path) -> None:
    """The page in a frame changes its colours without loading again."""

    async def check() -> None:
        async with open_tab(browser, url) as tab:
            inside = tab.frame_locator("iframe")
            text = inside.get_by_text("Inside")
            await expect(text).to_have_css("color", WHITE_TEXT)
            await text.evaluate("p => { p.textContent = 'Inside, changed'; }")
            for look, colour in (
                ("Silver", SILVER_TEXT),
                ("Ivory", IVORY_TEXT),
                ("Dark", WHITE_TEXT),
            ):
                await choose(tab, look)
                await expect(text).to_have_css("color", colour)
            await tab.emulate_media(color_scheme="light")
            await choose(tab, "Same as the device")
            await expect(text).to_have_css("color", IVORY_TEXT)
            await expect(text).to_have_text("Inside, changed")
            await expect(inside.locator("#heard")).to_have_text("one")
            # A page that is light from the start.
            await tab.reload()
            await expect(text).to_have_text("Inside")
            await expect(text).to_have_css("color", IVORY_TEXT)

    with serve_framed(Framed(fill=fill), tmp_path, COLOURED) as url:
        shared.run(check())


@pytest.mark.parametrize("look", [Silver(), Ivory()])
def test_colours(look: Theme) -> None:
    """A light look changes only colours, and adds no new ones."""
    assert set(type(look).model_fields) == set(Theme.model_fields)
    for name, value in Theme():
        assert value.startswith("#") or getattr(look, name) == value


# What WCAG asks of text that is not large.
READABLE = 4.5
# What WCAG asks of the border of a box that the user types in.
VISIBLE = 3
LOADED = """() => [...document.images].every((each) => each.complete)
    && ![...document.querySelectorAll("button:disabled")]
        .some((each) => each.textContent === "Save the PDF")"""
# High enough to show a whole page, without scrolling.
TALL = 2600


async def expect_readable(tab: Tab, place: str, *texts: str) -> None:
    found = await measure(tab, place)
    assert found.keys() >= set(texts)
    assert {
        text: value for text, value in found.items() if value < READABLE
    } == {}


in_each_look = pytest.mark.parametrize("look", ["Dark", "Silver", "Ivory"])


@in_each_look
@pytest.mark.parametrize("size", SIZES, ids=["wide", "phone"])
def test_contrast_gallery(
    look: str,
    size: ViewportSize,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """All text of every part stands out from what is behind it."""
    monkeypatch.syspath_prepend(GALLERY.parent)
    app = session.find(GALLERY.stem)()
    assert isinstance(app, LocalApp)

    async def check() -> None:
        async with open_tab("chromium", url) as tab:
            await tab.set_viewport_size({
                "width": size["width"],
                "height": TALL,
            })
            await choose(tab, look)
            for name in app.pages():
                await tab.goto(f"{url}#{name}")
                title = tab.get_by_role("heading", level=1)
                await expect(title).to_have_text(name)
                # A picture moves what is below it when it arrives, and the
                # button of a PDF is faint until the PDF is there.
                await tab.wait_for_function(LOADED)
                await expect_readable(tab, "body", name)
            await tab.goto(f"{url}#Buttons")
            await tab.get_by_role("button", name="More").click()
            for name in ("Save", "Delete"):
                menu = tab.locator(":popover-open")
                await menu.get_by_role("button", name=name).hover()
                await expect_readable(tab, ":popover-open", "Save", "Delete")
            await tab.keyboard.press("Escape")
            await tab.goto(f"{url}#Pages")
            for index, text in enumerate(("Delete Dune?", "Emma")):
                await (
                    tab.get_by_role("button", name="Show it").nth(index).click()
                )
                await expect(
                    tab.locator(".over").get_by_text(text)
                ).to_be_visible()
                await expect_readable(tab, ".over", text)
                await tab.keyboard.press("Escape")
                await expect(tab.locator(".over")).to_have_count(0)

    with serve_app(app, tmp_path, GALLERY) as url:
        shared.run(check())


@in_each_look
def test_contrast_kinds(look: str, tmp_path: Path) -> None:
    """So does every kind of text, in a card of each colour."""

    async def check() -> None:
        async with open_tab("chromium", url) as tab:
            main = await box(tab.locator("main"))
            height = ceil(main["height"])
            await tab.set_viewport_size({"width": 1280, "height": height})
            await choose(tab, look)
            await expect_readable(tab, "body", "quiet text", "error status")
            await tab.set_viewport_size({"width": 1280, "height": 900})
            for kind in ("normal", "good", "warning", "error"):
                await tab.get_by_role("button", name=f"Show {kind}").click()
                message = tab.locator(".message").get_by_text(kind)
                await expect(message).to_be_visible()
                await expect_readable(tab, ".message", kind)

    with serve_app(Kinds(), tmp_path) as url:
        shared.run(check())


def scroll_code(
    look: str, folder: Path, marks: dict[int, Literal["good", "error"]]
) -> None:
    # No text comes twice, because measure keeps one contrast for each text.
    lines = [
        (word, f"'{word}'", f"{at}.5", f"# {word} {'-' * 160}")
        for at, word in enumerate(kwlist, 1)
    ]
    code = "\n".join(" ".join(line) for line in lines)

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        shown = Code(code, marks=marks)
        return [Section("To read", shown, kind="read")]

    async def check(tab: Tab, _: Sample) -> None:
        await tab.set_viewport_size({"width": 800, "height": 500})
        await choose(tab, look)
        box = tab.locator(".lines-of-code")
        await box.scroll_into_view_if_needed()
        seen: set[str] = set()
        faint: dict[str, float] = {}
        # A line is 24 pixels high.
        for step in range(0, 24, 3):
            await box.evaluate(
                "(box, step) => box.scrollTo(12 * step, 240 + step)", step
            )
            found = await measure(tab, ".lines-of-code")
            # A text that is out of sight gives 1.
            visible = {text: at for text, at in found.items() if at > 1}
            seen |= visible.keys()
            faint |= {text: at for text, at in visible.items() if at < READABLE}
        assert seen >= {"12", *lines[11]}
        assert faint == {}

    run("chromium", folder, build, check)


@in_each_look
def test_contrast_code(look: str, tmp_path: Path) -> None:
    """So does code that scrolls through the shadow at the edge of its box."""
    # The mark, which is out of sight, gives the lines their numbers.
    scroll_code(look, tmp_path, {1: "good"})


@in_each_look
@pytest.mark.parametrize("mark", ["good", "error"])
def test_contrast_marked_code(
    mark: Literal["good", "error"], look: str, tmp_path: Path
) -> None:
    """So does a marked line there, which is green or red."""
    scroll_code(look, tmp_path, dict.fromkeys(range(1, len(kwlist) + 1), mark))


@in_each_browser
@in_each_look
def test_contrast_borders(look: str, browser: str, tmp_path: Path) -> None:
    """A box that the user types in has the clear border of a checkbox."""
    names = (
        "Name",
        "Text",
        "Count",
        "Day",
        "In a panel",
        "In a warning",
        "In a number",
        "Hollow",
        "In both",
    )

    def build(sample: Sample) -> list[Part | tuple[Part, ...]]:
        return [
            TextBox("Name", on_enter=sample.hear),
            TextBox("Text", on_enter=sample.hear, kind="lines"),
            NumberBox("Count", 3, on_change=lambda _: None),
            DateBox("Day", None, on_change=lambda _: None),
            Checkbox("Done", checked=False, on_change=lambda _: None),
            Panel("Panel", TextBox("In a panel", on_enter=sample.hear)),
            Panel(
                "Warning",
                TextBox("In a warning", on_enter=sample.hear),
                kind="warning",
            ),
            Number("Days", "3", TextBox("In a number", on_enter=sample.hear)),
            Section(
                "To read",
                TextBox("Hollow", on_enter=sample.hear),
                # The darkest ground that a box can easily stand on.
                Panel("Panel", TextBox("In both", on_enter=sample.hear)),
                kind="read",
            ),
        ]

    async def check(tab: Tab, _: Sample) -> None:
        await choose(tab, look)
        # The edge of a box under the mouse lights up.
        await tab.mouse.move(2, 2)
        grey = await tab.get_by_label("Done").evaluate(
            "box => getComputedStyle(box).borderTopColor"
        )
        for name in names:
            await expect(tab.get_by_label(name, exact=True)).to_have_css(
                "border-color", grey
            )
        found = {
            name: await measure_border(tab, tab.get_by_label(name, exact=True))
            for name in names
        }
        assert {
            name: value for name, value in found.items() if value < VISIBLE
        } == {}

    run(browser, tmp_path, build, check)


def test_contrast_measure() -> None:
    """The measure finds text that is hard or impossible to see."""
    assert contrast((0, 0, 0), (255, 255, 255)) == pytest.approx(21)
    html = """<body style="background: #fff">
        <p style="color: #000">clear</p>
        <p style="color: #000; opacity: .5">faint</p>
        <p style="color: #fff">invisible</p>
        <p style="color: #fff; background: linear-gradient(#000, #000)">
            on black
        </p>"""

    async def check() -> None:
        async with blank_page("chromium") as tab:
            await tab.set_content(html)
            found = {
                text.strip(): round(value, 1)
                for text, value in (await measure(tab)).items()
            }
            assert found == {
                "clear": 21,
                "faint": 3.9,
                "invisible": 1,
                "on black": 21,
            }

    shared.run(check())
