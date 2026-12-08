"""Tests of the light looks."""

from pathlib import Path

import pytest
from browsers import in_each_browser
from playwright.async_api import Page as Tab
from playwright.async_api import expect
from sample import Sample, run

from dreamland import Part, Text
from dreamland.theme import Ivory, Silver, Theme

DARK = "#21242b"
SILVER = "#e8ebf3"
IVORY = "#f3ede3"
WHITE_TEXT = "rgb(255, 255, 255)"
SILVER_TEXT = "rgb(23, 27, 42)"
IVORY_TEXT = "rgb(34, 26, 18)"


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


@in_each_browser
def test_ivory(browser: str, tmp_path: Path) -> None:
    """The page has the colours of Ivory, which the device never chooses."""

    async def check(tab: Tab, _: Sample) -> None:
        await tab.evaluate("document.documentElement.dataset.look = 'ivory'")
        await expect_look(tab, IVORY, IVORY_TEXT)

    run(browser, tmp_path, build, check)


@pytest.mark.parametrize("look", [Silver(), Ivory()])
def test_colours(look: Theme) -> None:
    """A light look changes only colours, and adds no new ones."""
    assert set(type(look).model_fields) == set(Theme.model_fields)
    for name, value in Theme():
        assert value.startswith("#") or getattr(look, name) == value
