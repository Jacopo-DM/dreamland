"""Tests of an app with several pages."""

import re
from functools import partial
from pathlib import Path

import pytest
from browsers import in_each_browser
from playwright.async_api import Page as Tab
from playwright.async_api import expect
from pydantic import ValidationError
from sample import Sample, run

from dreamland import App, Button, Choice, Link, Page, Part, Text, session

NAME = "a b/é?#1"


@in_each_browser
def test_links(browser: str, tmp_path: Path) -> None:
    """A link leads to another page, and Back leads back."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        return [
            Link("Nowhere", "gone"),
            Text("x\n" * 100),
            Link("Below", NAME),
            Text(f"heard {len(app.heard)}"),
        ]

    def pages(app: Sample) -> dict[str, Page]:
        # The name of a page can be anything.
        title = "Changed" if "more" in app.heard else "Second"
        return {NAME: Page(title, Button("Press", partial(app.hear, "press")))}

    async def check(tab: Tab, app: Sample) -> None:
        title = tab.get_by_role("heading", level=1)
        await tab.get_by_role("link", name="Below").click()
        await expect(title).to_have_text("Second")
        await expect(tab).to_have_title("Second")
        # From the top, not from where the link was.
        await expect(title).to_be_in_viewport()
        # Another tab, or a new start, opens the same page.
        await tab.reload()
        await expect(title).to_have_text("Second")
        # The app changes its pages, and this tab stays on its own.
        await tab.get_by_role("button", name="Press").click()
        await expect(title).to_have_text("Second")
        with app.change():
            app.hear("more")
        await expect(title).to_have_text("Changed")
        await tab.go_back()
        await expect(title).to_have_text("Sample")
        await expect(tab.get_by_text("heard 2")).to_be_attached()
        await tab.get_by_role("link", name="Nowhere").click()
        await expect(title).to_have_text("This page does not exist")
        await tab.get_by_role("link", name="To the first page").click()
        await expect(title).to_have_text("Sample")

    run(browser, tmp_path, build, check, pages)


@in_each_browser
def test_choice(browser: str, tmp_path: Path) -> None:
    """A choice without a function opens a page, and Back leads back."""

    def choice(chosen: str) -> Choice:
        options = {"one": "First", NAME: "Second"}
        return Choice("Page", options, chosen=chosen, kind="boxes")

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [choice("one")]

    def pages(_: Sample) -> dict[str, Page]:
        return {name: Page("Other", choice(name)) for name in ("one", NAME)}

    async def check(tab: Tab, _: Sample) -> None:
        title = tab.get_by_role("heading", level=1)
        second = tab.get_by_role("radio", name="Second")
        await expect(second).not_to_be_checked()
        await tab.get_by_text("Second").click()
        await expect(title).to_have_text("Other")
        await expect(second).to_be_checked()
        await tab.reload()
        await expect(second).to_be_checked()
        await tab.go_back()
        await expect(title).to_have_text("Sample")
        await expect(second).not_to_be_checked()

    run(browser, tmp_path, build, check, pages)


@in_each_browser
def test_choice_with_the_keyboard(browser: str, tmp_path: Path) -> None:
    """The new page keeps the focus, so that each key opens the next page."""
    names = ["one", NAME, "three"]

    def choice(chosen: str) -> Choice:
        return Choice('The "page"', names, chosen=chosen, kind="boxes")

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [choice("one")]

    def pages(_: Sample) -> dict[str, Page]:
        return {name: Page(f"Page {name}", choice(name)) for name in names}

    async def check(tab: Tab, _: Sample) -> None:
        await tab.get_by_role("radio", name="one").focus()
        for name in names[1:]:
            await tab.keyboard.press("ArrowRight")
            title = tab.get_by_role("heading", level=1)
            await expect(title).to_have_text(f"Page {name}")
            await expect(tab.get_by_role("radio", name=name)).to_be_focused()

    run(browser, tmp_path, build, check, pages)


@in_each_browser
def test_no_other_pages(browser: str, tmp_path: Path) -> None:
    """Until an app has other pages, its first one shows at every address."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [Link("Later", "later")]

    def pages(app: Sample) -> dict[str, Page]:
        return {"later": Page("Later")} if app.heard else {}

    async def check(tab: Tab, app: Sample) -> None:
        title = tab.get_by_role("heading", level=1)
        await tab.get_by_role("link", name="Later").click()
        await expect(tab).to_have_url(re.compile(r"#later$"))
        await tab.reload()
        await expect(title).to_have_text("Sample")
        with app.change():
            app.hear("ready")
        await expect(title).to_have_text("Later")

    run(browser, tmp_path, build, check, pages)


class Two(App):
    """An app whose Python runs in the page, with two pages."""

    name: str = "two"

    def page(self) -> Page:
        return Page("One", Link("Two", self.name))

    def pages(self) -> dict[str, Page]:
        return {self.name: Page("Two", Button("Rename", self.rename))}

    def rename(self) -> None:
        self.name = ""


def test_session() -> None:
    """A press on another page works, and a page without a name is refused."""
    running = session.Session(Two())
    reply = running.reply()
    assert '"pages":{"two":{"title":"Two"' in reply
    with pytest.raises(ValidationError, match="at least 1 character"):
        running.send('{"call": 0, "text": ""}')
