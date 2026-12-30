"""Tests of a page whose browser blocks its storage."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import override

import pytest
from browsers import blank_page, in_each_browser, serve, serve_app, shared
from playwright.async_api import Page as Tab
from playwright.async_api import expect
from test_light import choose

from dreamland import LocalApp, Page, Plot, PlotLine, Section

EXAMPLES = Path(__file__).parents[1] / "examples"

# What browsers do when their user blocks the storage of a page. Firefox can
# also give null.
BLOCK = """Object.defineProperty(window, "localStorage", {
    get() { throw new DOMException("Blocked.", "SecurityError"); },
});"""
NULL = 'Object.defineProperty(window, "localStorage", { value: null });'


class Plotted(LocalApp):
    """An app with a plot."""

    @override
    def page(self) -> Page:
        plot = Plot("Loss", [1, 2, 3], [PlotLine("train", [3, 2, 1])])
        return Page("Plotted", Section("Training", plot))


@asynccontextmanager
async def blocked_tab(
    browser: str, url: str, block: str = BLOCK
) -> AsyncGenerator[Tab]:
    async with blank_page(browser) as tab:
        await tab.add_init_script(block)
        await tab.goto(url)
        yield tab


@in_each_browser
@pytest.mark.parametrize("block", [BLOCK, NULL], ids=["refused", "null"])
def test_forgets(browser: str, tmp_path: Path, block: str) -> None:
    """The page works, says that it forgets, and does so at a reload."""

    async def check() -> None:
        async with blocked_tab(browser, url, block) as tab:
            note = tab.get_by_text("This browser blocks storage")
            await expect(note).to_be_visible()
            await tab.get_by_role("button", name="Dismiss").click()
            await expect(note).to_be_hidden()
            root = tab.locator("html")
            await choose(tab, "Silver")
            await expect(root).to_have_attribute("data-look", "silver")
            await tab.get_by_role("button", name="Settings of Loss").click()
            menu = tab.get_by_role("group", name="Settings of Loss")
            await menu.get_by_label("x from").fill("2")
            await expect(menu.get_by_label("x from")).to_have_value("2")
            await tab.reload()
            await expect(note).to_be_visible()
            await expect(root).not_to_have_attribute("data-look", "silver")

    with serve_app(Plotted(), tmp_path) as url:
        shared.run(check())


@in_each_browser
def test_no_data(browser: str) -> None:
    """An app that would lose its data says so, and does not start."""

    async def check() -> None:
        url = f"http://localhost:{port}"
        async with blocked_tab(browser, url) as tab:
            await expect(
                tab.get_by_text("so the app cannot keep your data")
            ).to_be_visible()

    with serve(EXAMPLES / "todo.py") as port:
        shared.run(check())
