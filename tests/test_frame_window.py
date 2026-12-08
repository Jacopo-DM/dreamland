"""Tests of a frame that fills the window, and of the theme that it gets."""

from pathlib import Path

import pytest
from browsers import in_each_browser, open_tab, shared
from framed import Framed, serve_framed
from playwright.async_api import ViewportSize, expect

from dreamland.theme import Theme

SIZES: list[ViewportSize] = [
    {"width": 1280, "height": 900},
    {"width": 390, "height": 700},
]


@in_each_browser
@pytest.mark.parametrize("size", SIZES, ids=["wide", "phone"])
def test_fill(browser: str, size: ViewportSize, tmp_path: Path) -> None:
    """The frame has the whole window below the bar, and nothing scrolls."""

    async def check() -> None:
        async with open_tab(browser, url) as tab:
            await tab.set_viewport_size(size)
            frame = await tab.locator("iframe").bounding_box()
            bar = await tab.locator("header").bounding_box()
            assert frame is not None
            assert bar is not None
            assert (bar["x"], bar["y"], bar["width"]) == (0, 0, size["width"])
            assert (frame["x"], frame["width"]) == (0, size["width"])
            assert frame["y"] == bar["height"]
            assert frame["y"] + frame["height"] == size["height"]
            assert bar["height"] < size["height"] / 4
            await expect(tab.get_by_role("main")).to_have_count(1)
            scroll = "[scrollX, scrollY].join()"
            await tab.evaluate("scrollTo(999, 999)")
            assert await tab.evaluate(scroll) == "0,0"
            # The parts in the bar work, and the frame keeps what it shows.
            await tab.get_by_role("button", name="Press").click()
            heading = tab.get_by_role("heading", name="Pressed")
            await expect(heading).to_be_visible()
            out = tab.frame_locator("iframe").locator("#out")
            await expect(out).to_have_text("one")

    with serve_framed(Framed(fill=True), tmp_path) as url:
        shared.run(check())


@in_each_browser
@pytest.mark.parametrize("fill", [True, False])
def test_theme(browser: str, *, fill: bool, tmp_path: Path) -> None:
    """The page in a frame has each value of the theme as a CSS variable."""

    async def check() -> None:
        async with open_tab(browser, url) as tab:
            out = tab.frame_locator("iframe").locator("#out")
            await expect(out).to_have_text("one")
            for name, value in Theme():
                found = await out.evaluate(
                    "(p, name) => getComputedStyle(p).getPropertyValue(name)",
                    f"--dreamland-{name.replace('_', '-')}",
                )
                assert found == value

    with serve_framed(Framed(fill=fill), tmp_path) as url:
        shared.run(check())
