"""Tests of the side panel, the search box and the question over the page."""

from collections.abc import Awaitable, Callable, Iterator
from pathlib import Path
from typing import override

import pytest
from browsers import in_each_browser, open_tab, serve_app, shared
from framed import serve_framed
from playwright.async_api import Page as Tab
from playwright.async_api import ViewportSize, expect
from pydantic import Field

from dreamland import (
    Button,
    Frame,
    Link,
    LocalApp,
    Page,
    Question,
    Search,
    Section,
    Sidebar,
    Text,
    TextBox,
    UserError,
    session,
)

WIDE: ViewportSize = {"width": 1200, "height": 800}
PHONE: ViewportSize = {"width": 390, "height": 700}
# The messages reach below the side panel.
LOW: ViewportSize = {"width": 1000, "height": 260}
# The most space between the header and what is below it.
GAP = 40
OPTIONS = {"a": "Red apple", "b": "Green apple", "c": "Pear <b>"}
OUTLINE = Path(__file__).parents[1] / "examples" / "outline.py"


class Paneled(LocalApp):
    fill: bool = False
    side: bool = True
    rows: int = 60
    sidebar: bool = False
    over: str = ""
    heard: list[str] = Field(default_factory=list)

    @override
    def page(self) -> Page:
        frame = Frame("Inner", "index.html", text="one", on_message=self.hear)
        lines = TextBox("Lines", text="", on_enter=self.hear, kind="lines")
        return Page(
            "Paneled",
            Button("Press", lambda: self.hear("press")),
            TextBox("Plain", on_enter=self.hear),
            *(() if self.fill else (Text("row\n" * self.rows),)),
            fill=frame if self.fill else None,
            side=Section("Panel", lines) if self.side else None,
            sidebar=Sidebar("Menu", Link("Home")) if self.sidebar else None,
            over=self.build_over(),
        )

    def build_over(self) -> Question | Search | None:
        if self.over == "search":
            return Search(
                "Find", OPTIONS, on_choose=self.answer, on_cancel=self.cancel
            )
        if self.over == "question":
            return Question(
                "Sure?",
                Text("It may hurt."),
                TextBox("Why", button="Yes", on_enter=self.answer),
                Button("No", self.cancel),
                on_cancel=self.cancel,
            )
        if self.over == "must":
            return Question("Must", Button("Yes", self.cancel))
        return None

    def hear(self, text: str) -> None:
        self.heard.append(text)

    def answer(self, text: str) -> None:
        if text == "bad":
            message = "Not this one."
            raise UserError(message)
        self.hear(text)
        self.over = ""

    def cancel(self) -> None:
        self.hear("cancel")
        self.over = ""


def run(
    browser: str,
    folder: Path,
    app: Paneled,
    check: Callable[[Tab], Awaitable[None]],
) -> None:
    async def open_and_check() -> None:
        async with open_tab(browser, url) as tab:
            await tab.set_viewport_size(WIDE)
            await check(tab)

    with serve_framed(app, folder) as url:
        shared.run(open_and_check())


async def place(tab: Tab, selector: str) -> tuple[float, float, float, float]:
    box = await tab.locator(selector).bounding_box()
    assert box is not None
    return box["x"], box["y"], box["width"], box["height"]


@in_each_browser
def test_side(browser: str, tmp_path: Path) -> None:
    """The panel is beside the page and stays in sight, or below on a phone."""

    async def check(tab: Tab) -> None:
        main = await place(tab, "main > div")
        side = await place(tab, "aside")
        assert main[0] + main[2] < side[0]
        assert side[0] + side[2] < WIDE["width"]
        await tab.evaluate("scrollTo(0, 500)")
        await expect(tab.get_by_label("Lines")).to_be_in_viewport()
        await tab.set_viewport_size(PHONE)
        await tab.evaluate("scrollTo(0, 0)")
        main = await place(tab, "main > div")
        side = await place(tab, "aside")
        assert main[1] + main[3] < side[1]
        width = await tab.evaluate("document.documentElement.scrollWidth")
        assert width == PHONE["width"]

    run(browser, tmp_path, Paneled(), check)


@in_each_browser
def test_short_page_beside(browser: str, tmp_path: Path) -> None:
    """A short page beside the panel starts right below its header."""

    async def check(tab: Tab) -> None:
        header = await place(tab, "main > header")
        main = await place(tab, "main > div")
        side = await place(tab, "aside")
        assert main[1] - (header[1] + header[3]) < GAP
        assert side[1] - (header[1] + header[3]) < GAP

    run(browser, tmp_path, Paneled(rows=1, sidebar=True), check)


@in_each_browser
@pytest.mark.parametrize("fill", [True, False], ids=["fill", "beside"])
def test_message_over_the_panel(
    browser: str, *, fill: bool, tmp_path: Path
) -> None:
    """A message does not cover the panel's text box while the user types."""
    app = Paneled(fill=fill)

    async def check(tab: Tab) -> None:
        await tab.set_viewport_size(PHONE if fill else LOW)
        lines = tab.get_by_label("Lines")
        await lines.focus()
        with app.change():
            app.show("Not this one. " * (5 if fill else 15), kind="error")
        await expect(tab.get_by_role("alert")).to_be_visible()
        # A browser may scroll by whole pixels only.
        await tab.wait_for_function(
            """() => document.activeElement.getBoundingClientRect().bottom
                <= document.querySelector(".message")
                    .getBoundingClientRect().top + 1""",
            timeout=5000,
        )
        await expect(lines).to_be_focused()

    run(browser, tmp_path, app, check)


@in_each_browser
def test_side_of_frame(browser: str, tmp_path: Path) -> None:
    """A panel next to a frame that fills the window can come and go."""
    app = Paneled(fill=True)

    async def check(tab: Tab) -> None:
        out = tab.frame_locator("iframe").locator("#out")
        await expect(out).to_have_text("one")
        frame = await place(tab, "iframe")
        side = await place(tab, "aside")
        assert frame[0] + frame[2] == side[0]
        assert side[0] + side[2] == WIDE["width"]
        assert frame[1] + frame[3] == side[1] + side[3] == WIDE["height"]
        await tab.set_viewport_size(PHONE)
        frame = await place(tab, "iframe")
        side = await place(tab, "aside")
        assert frame[1] + frame[3] == side[1]
        assert side[1] + side[3] == PHONE["height"]
        await out.evaluate("(out) => out.append(' still here')")
        with app.change():
            app.side = False
        await expect(tab.locator("aside")).to_have_count(0)
        assert (await place(tab, "iframe"))[3] > frame[3]
        # The page in the frame has not loaded again.
        await expect(out).to_have_text("one still here")

    run(browser, tmp_path, app, check)


@in_each_browser
def test_search(browser: str, tmp_path: Path) -> None:
    """The search box finds by words, and the keyboard or mouse picks."""
    app = Paneled(fill=True)

    async def open_search(tab: Tab) -> None:
        with app.change():
            app.over = "search"
        await expect(tab.get_by_role("combobox", name="Find")).to_be_focused()

    async def check(tab: Tab) -> None:
        box = tab.get_by_role("combobox", name="Find")
        found = tab.get_by_role("option")
        selected = tab.get_by_role("option", selected=True)
        await open_search(tab)
        await expect(found).to_have_text(list(OPTIONS.values()))
        await tab.keyboard.type("APPLE re")
        await expect(found).to_have_text(["Red apple", "Green apple"])
        await expect(selected).to_have_text("Red apple")
        await tab.keyboard.press("ArrowUp")
        await expect(selected).to_have_text("Red apple")
        await tab.keyboard.press("ArrowDown")
        await tab.keyboard.press("ArrowDown")
        await expect(selected).to_have_text("Green apple")
        await tab.keyboard.press("Enter")
        await expect(box).to_have_count(0)
        assert app.heard == ["b"]

        await open_search(tab)
        await tab.keyboard.type("plum")
        await expect(tab.get_by_text("Nothing found")).to_be_visible()
        await tab.keyboard.press("ArrowDown")
        await tab.keyboard.press("Enter")
        await tab.keyboard.press("Escape")
        await expect(box).to_have_count(0)
        assert app.heard == ["b", "cancel"]

        await open_search(tab)
        await found.nth(2).click()
        await expect(box).to_have_count(0)
        await open_search(tab)
        await tab.mouse.click(5, 400)
        await expect(box).to_have_count(0)
        assert app.heard == ["b", "cancel", "c", "cancel"]

    run(browser, tmp_path, app, check)


@in_each_browser
def test_question(browser: str, tmp_path: Path) -> None:
    """Nothing else works before the answer, and then the focus goes back."""
    app = Paneled()

    async def ask(tab: Tab, what: str = "question") -> None:
        await tab.get_by_label("Plain").focus()
        with app.change():
            app.over = what
        await expect(tab.get_by_role("dialog")).to_be_visible()

    async def check(tab: Tab) -> None:
        await ask(tab)
        await expect(tab.get_by_label("Why")).to_be_focused()
        await expect(tab.get_by_text("It may hurt.")).to_be_visible()
        # The page is out of reach of the mouse and of the Tab key.
        await tab.locator(".cards button").click(force=True)
        for _ in range(6):
            await tab.keyboard.press("Tab")
            assert not await tab.evaluate(
                "document.querySelector('main').contains("
                "document.activeElement)"
            )
        # An error shows on top, and can be dismissed.
        await tab.get_by_label("Why").fill("bad")
        await tab.keyboard.press("Enter")
        await tab.get_by_role("button", name="Dismiss").click()
        await expect(tab.get_by_role("alert")).to_have_count(0)
        await expect(tab.get_by_label("Why")).to_have_value("bad")
        assert not app.heard

        # A press of another button does not send the text.
        await tab.get_by_role("button", name="No").click()
        await expect(tab.get_by_role("dialog")).to_have_count(0)
        assert app.heard == ["cancel"]
        await ask(tab)
        await tab.get_by_label("Why").fill("half")
        await tab.keyboard.press("Escape")
        await expect(tab.get_by_role("dialog")).to_have_count(0)
        await expect(tab.get_by_label("Plain")).to_be_focused()
        assert app.heard == ["cancel", "cancel"]
        await ask(tab)
        await tab.keyboard.type("because")
        await tab.keyboard.press("Enter")
        await expect(tab.get_by_role("dialog")).to_have_count(0)
        assert app.heard == ["cancel", "cancel", "because"]

        await ask(tab, "must")
        await tab.keyboard.press("Escape")
        await tab.mouse.click(5, 400)
        await tab.wait_for_timeout(200)
        await expect(tab.get_by_role("dialog")).to_be_visible()
        await tab.get_by_role("button", name="Yes").click()
        await expect(tab.get_by_role("dialog")).to_have_count(0)

    run(browser, tmp_path, app, check)


@pytest.fixture
def outline(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    monkeypatch.syspath_prepend(OUTLINE.parent)
    app = session.find("outline")
    assert issubclass(app, LocalApp)
    with serve_app(app(), tmp_path, OUTLINE) as url:
        yield url


@in_each_browser
def test_example(browser: str, outline: str) -> None:
    """The keyboard selects, renames, finds and deletes a node, and undoes."""

    async def check() -> None:
        async with open_tab(browser, outline) as tab:
            canvas = tab.frame_locator("iframe")
            chosen = canvas.get_by_role("button", pressed=True)
            press = tab.keyboard.press
            await canvas.get_by_role("button", name="Garden").click()
            await expect(tab.locator("aside h2")).to_have_text("Garden")
            for key, title in (
                ("ArrowUp", "Oven"),
                ("ArrowLeft", "Kitchen"),
                ("ArrowRight", "Sink"),
                ("ArrowDown", "Oven"),
            ):
                await press(key)
                await expect(chosen).to_have_text(title)

            # A name that stays the same is no step for undo.
            for old in ("Oven", "Stove"):
                await press("F2")
                name = tab.get_by_label("New name")
                await expect(name).to_have_value(old)
                await tab.keyboard.type("Stove")
                await press("Enter")
                await expect(name).not_to_be_visible()
                await expect(chosen).to_have_text("Stove")

            await press("ControlOrMeta+k")
            await expect(tab.get_by_role("combobox")).to_be_focused()
            await tab.keyboard.type("sin")
            await press("Enter")
            await expect(chosen).to_have_text("Sink")

            await press("e")
            box = tab.get_by_label("Text of sink")
            await expect(box).to_be_focused()
            await tab.keyboard.type("Fixed")
            await press("Escape")
            await press("ArrowDown")
            await expect(chosen).to_have_text("Stove")
            await press("ArrowUp")
            await expect(box).to_have_value("Fixed")

            await press("ArrowLeft")
            await expect(chosen).to_have_text("Kitchen")
            await press("Delete")
            await expect(tab.get_by_text("Nodes that go: 3.")).to_be_visible()
            await press("Enter")
            cards = canvas.get_by_role("button")
            await expect(cards).to_have_text(["House", "Garden", "Pond"])
            await expect(chosen).to_have_text("House")

            await press("ControlOrMeta+z")
            await expect(cards).to_have_count(6)
            await expect(chosen).to_have_text("Kitchen")
            await press("ControlOrMeta+z")
            await press("ArrowRight")
            await expect(box).to_have_value("It drips.")
            await press("ControlOrMeta+z")
            await expect(cards.nth(3)).to_have_text("Oven")
            await press("ControlOrMeta+z")
            await expect(tab.get_by_role("alert")).to_contain_text(
                "There is nothing to undo."
            )

    shared.run(check())
