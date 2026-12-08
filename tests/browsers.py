"""Helpers for tests that run the app in real browsers.

The tests need Pyodide's files, which the first `dreamland run` downloads, and
Playwright's browsers. They use Playwright's async API, because coverage loses
count of the lines after a call to the sync one.

Starting a browser takes about a second, so all tests share one of each kind.
A browser belongs to the event loop that started it, so the tests share the
loop too. Each test gets a context of its own, which keeps its data apart.
"""

import asyncio
import sys
from collections.abc import AsyncGenerator, Coroutine, Generator
from contextlib import AsyncExitStack, asynccontextmanager, contextmanager
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

import pytest
from playwright.async_api import (
    Browser,
    Page,
    async_playwright,
    expect,
)

from dreamland import LocalApp, bundle, local, pyodide, server

FILES = Path.home() / ".cache" / "dreamland" / f"pyodide-{pyodide.VERSION}"
TIMEOUT = 20_000
# How often a server looks whether it must stop, in seconds. The default of 0.5
# would add that much to most tests.
POLL = 0.01
# Without this, Chromium draws 3D slowly, without the Mac's graphics chip.
METAL = ["--use-angle=metal"] if sys.platform == "darwin" else []
ARGS: dict[str, list[str]] = {"chromium": METAL, "webkit": []}
# The files of a LocalApp's page depend on the app only for a frame.
ANY_APP = Path(__file__).parents[1] / "examples" / "downloads.py"

in_each_browser = pytest.mark.parametrize("browser", ["chromium", "webkit"])


@contextmanager
def serve(app: Path, port: int = 0) -> Generator[int]:
    with TemporaryDirectory() as name:
        folder = Path(name)
        bundle.build(app, FILES, folder)
        with server.for_files(folder, port) as web:
            Thread(target=web.serve_forever, args=(POLL,)).start()
            try:
                yield web.server_port
            finally:
                web.shutdown()


class Shared:
    """The event loop and the browsers that all tests share."""

    def __init__(self) -> None:
        self._runner = asyncio.Runner()
        self._open = AsyncExitStack()
        self._browsers: dict[str, Browser] = {}

    def run(self, check: Coroutine[object, object, None]) -> None:
        self._runner.run(check)

    async def browser(self, name: str) -> Browser:
        if name not in self._browsers:
            enter = self._open.enter_async_context
            playwright = await enter(async_playwright())
            kinds = {
                "chromium": playwright.chromium,
                "webkit": playwright.webkit,
            }
            launch = kinds[name].launch(args=ARGS[name])
            self._browsers[name] = await enter(await launch)
        return self._browsers[name]

    def close(self) -> None:
        self._runner.run(self._open.aclose())
        self._runner.close()


shared = Shared()


@asynccontextmanager
async def blank_page(name: str) -> AsyncGenerator[Page]:
    browser = await shared.browser(name)
    # Playwright's own default is light.
    async with await browser.new_context(color_scheme="dark") as context:
        yield await context.new_page()


@contextmanager
def serve_app(
    app: LocalApp, folder: Path, file: Path = ANY_APP
) -> Generator[str]:
    (folder / "page").mkdir()
    bundle.build(file, None, folder / "page")
    begin = partial(local.LocalSession, app, folder / "data.json")
    with server.for_app(begin, folder / "page", 0) as web:
        thread = Thread(target=web.serve_forever, args=(POLL,))
        thread.start()
        try:
            yield f"http://localhost:{web.server_port}"
        finally:
            web.shutdown()
            thread.join()


@asynccontextmanager
async def open_tab(browser: str, url: str) -> AsyncGenerator[Page]:
    async with blank_page(browser) as tab:
        await tab.goto(url)
        await expect(tab.get_by_role("heading", level=1)).to_be_visible()
        yield tab
