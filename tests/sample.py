"""An app for browser tests, whose page each test gives."""

from collections.abc import Awaitable, Callable, Mapping
from pathlib import Path
from typing import override

from browsers import open_tab, serve_app, shared
from playwright.async_api import Page as Tab
from pydantic import Field

from dreamland import LocalApp, Page, Part, UserError

type Build = Callable[[Sample], list[Part | tuple[Part, ...]]]


type BuildPages = Callable[[Sample], dict[str, Page]]


class Sample(LocalApp):
    """An app whose page a test gives."""

    text: str = "old"
    heard: list[str] = Field(default_factory=list)

    _build: Build
    _build_pages: BuildPages

    @override
    def page(self) -> Page:
        return Page("Sample", *self._build(self))

    @override
    def pages(self) -> Mapping[str, Page]:
        return self._build_pages(self)

    def hear(self, text: str) -> None:
        self.heard.append(text)

    def take(self, text: str) -> None:
        # Keep it without the spaces around it.
        self.hear(text)
        if text == "bad":
            message = "Not this one."
            raise UserError(message)
        self.text = text.strip()


def run(
    browser: str,
    folder: Path,
    build: Build,
    check: Callable[[Tab, Sample], Awaitable[None]],
    pages: BuildPages = lambda _: {},
) -> None:
    app = Sample()
    app._build = build  # ruff: ignore[private-member-access]  # no field
    app._build_pages = pages  # ruff: ignore[private-member-access]  # no field

    async def open_and_check() -> None:
        async with open_tab(browser, url) as tab:
            await check(tab, app)

    with serve_app(app, folder) as url:
        shared.run(open_and_check())
