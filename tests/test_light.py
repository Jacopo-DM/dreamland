"""Tests of the light looks."""

from pathlib import Path
from typing import override

import pytest
from browsers import in_each_browser, open_tab, shared
from framed import Framed, serve_framed
from playwright.async_api import FloatRect, Locator, Route, ViewportSize, expect
from playwright.async_api import Page as Tab
from sample import Sample, run

from dreamland import Button, Page, Part, Text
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
    await expect(menu.get_by_role("button", pressed=True)).to_have_text(
        f"{look}✓"
    )
    await expect(menu.get_by_role("button")).to_have_count(4)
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


@pytest.mark.parametrize("look", [Silver(), Ivory()])
def test_colours(look: Theme) -> None:
    """A light look changes only colours, and adds no new ones."""
    assert set(type(look).model_fields) == set(Theme.model_fields)
    for name, value in Theme():
        assert value.startswith("#") or getattr(look, name) == value
