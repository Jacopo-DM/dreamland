"""Tests of what is kept when an installed app shows the page."""

import json
from pathlib import Path

from browsers import (
    TIMEOUT,
    blank_page,
    in_each_browser,
    serve,
    serve_app,
    shared,
)
from playwright.async_api import Page, expect
from sample import Sample
from test_light import choose, expect_chosen
from test_todo import APP, add, rows

from dreamland.model import Model

# Stands in for the Swift program: `ask` is a function of the test.
STAND_IN = """
Object.defineProperty(window, "webkit", { value: { messageHandlers: {
    dreamland: { postMessage: request => ask(JSON.stringify(request)) },
} } });
"""


class Request(Model):
    op: str
    data: str | None = None
    milliseconds: float | None = None


class Shell:
    """What the Swift program does, without a file."""

    def __init__(self) -> None:
        self.data: str | None = None
        self.full = False
        self.starts: list[float | None] = []

    def ask(self, text: str) -> str | None:
        request = Request.model_validate_json(text)
        if request.op == "load":
            return self.data
        if request.op == "started":
            self.starts.append(request.milliseconds)
        elif self.full:
            message = "The disk is full"
            raise OSError(message)
        else:
            self.data = request.data
        return None


@in_each_browser
def test_installed(browser: str) -> None:
    """An installed app keeps the data, not the browser."""
    shell = Shell()

    async def check(page: Page, url: str) -> None:
        await page.expose_function("ask", shell.ask)
        await page.add_init_script(STAND_IN)
        await page.goto(url)
        await page.get_by_role("textbox").wait_for(timeout=TIMEOUT)
        await add(page, "Buy milk")
        await expect(rows(page)).to_have_text(["Buy milk"])
        await page.reload()
        await expect(rows(page)).to_have_text(["Buy milk"], timeout=TIMEOUT)
        assert await page.evaluate("localStorage.length") == 0
        assert shell.data is not None
        assert "Buy milk" in shell.data

        shell.full = True
        await add(page, "Read a book")
        alert = page.get_by_role("alert")
        await expect(alert).to_contain_text("The disk is full")
        assert "Read a book" not in shell.data
        first, second = shell.starts
        assert first
        assert second

    async def run() -> None:
        with serve(APP) as port:
            async with blank_page(browser) as page:
                await check(page, f"http://localhost:{port}")

    shared.run(run())


# Stands in for the Swift program, which keeps the look outside the page.
LOOK_STAND_IN = """
window.dreamlandLook = JSON.parse(sessionStorage.shell ?? "{}");
Object.defineProperty(window, "webkit", { value: { messageHandlers: {
    dreamlandLook: {
        async postMessage(look) {
            sessionStorage.shell = JSON.stringify(look);
        },
    },
} } });
"""


@in_each_browser
def test_installed_look(browser: str, tmp_path: Path) -> None:
    """An installed app keeps the look, not the browser."""

    async def check(url: str) -> None:
        async with blank_page(browser) as page:
            root = page.locator("html")
            await page.add_init_script(LOOK_STAND_IN)
            await page.goto(url)
            await choose(page, "Ivory")
            await expect(root).to_have_attribute("data-look", "ivory")
            await page.reload()
            await expect(root).to_have_attribute("data-look", "ivory")
            await expect_chosen(page, "Ivory")
            await choose(page, "Same as the device")
            await expect(root).not_to_have_attribute("data-look", "ivory")
            await page.emulate_media(color_scheme="light")
            await expect(root).to_have_attribute("data-look", "ivory")
            await page.reload()
            await expect(root).to_have_attribute("data-look", "ivory")
            await expect_chosen(page, "Same as the device")
            await page.get_by_role("button", name="Light or dark").click()
            await page.get_by_role("button", name="Larger text").click()
            await page.get_by_role("button", name="Roomy").click()
            await page.reload()
            await expect(page.locator("body")).to_have_css("font-size", "15px")
            await expect(root).to_have_attribute("data-spacing", "roomy")
            kept = await page.evaluate("sessionStorage.shell")
            assert json.loads(kept) == {
                "look": "device",
                "light": "ivory",
                "size": 15,
                "spacing": "roomy",
            }
            assert await page.evaluate("localStorage.length") == 0

    with serve_app(Sample(), tmp_path) as url:
        shared.run(check(url))


@in_each_browser
def test_unreadable(browser: str) -> None:
    """Data that cannot be loaded gives an error."""

    def ask(_text: str) -> str:
        message = "No permission"
        raise OSError(message)

    async def run() -> None:
        with serve(APP) as port:
            async with blank_page(browser) as page:
                await page.expose_function("ask", ask)
                await page.add_init_script(STAND_IN)
                await page.goto(f"http://localhost:{port}")
                alert = page.get_by_role("alert")
                await expect(alert).to_contain_text(
                    "No permission", timeout=TIMEOUT
                )

    shared.run(run())
