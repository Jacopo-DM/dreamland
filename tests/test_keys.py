"""Tests of an app's keyboard shortcuts."""

import re
from collections.abc import Awaitable, Callable
from functools import partial
from pathlib import Path
from typing import override

import pytest
from browsers import in_each_browser, open_tab, shared
from framed import INNER, serve_framed
from playwright.async_api import Page as Tab
from playwright.async_api import expect
from pydantic import Field, ValidationError

from dreamland import (
    Button,
    Checkbox,
    Frame,
    LocalApp,
    Menu,
    Page,
    Question,
    Section,
    Text,
    TextBox,
)
from dreamland.parts import Drawing

KEYS = (
    "Delete",
    "Mod+k",
    "Shift+Mod+z",
    "Mod+z",
    "q",
    "?",
    "Space",
    "Enter",
    "Alt+b",
    "Alt+e",
    "Alt+1",
)
BOXES = (
    "<input id='box'><textarea id='lines'></textarea>"
    "<select id='menu'><option>a</option></select>"
    "<p id='free' contenteditable>free</p>"
    "<p id='spot' tabindex='0'>spot</p>"
    "<script>addEventListener('keydown', ({key}) => parent.heard?.(key))"
    "</script>"
)


class Keyed(LocalApp):
    pressed: list[str] = Field(default_factory=list)
    asking: bool = False

    @override
    def page(self) -> Page:
        question = Question("Sure?", Button("Yes", self.answer))
        return Page(
            "Keyed",
            Text(f"Pressed: {' '.join(self.pressed)}."),
            Button("Press", partial(self.press, "button")),
            Checkbox(
                "Tick", checked=False, on_change=lambda _: self.press("tick")
            ),
            TextBox("Plain", on_enter=self.press),
            TextBox("Jump", text="old", on_enter=self.press, key="j"),
            Frame("Inner", "index.html", text="one", on_message=self.press),
            keys={
                **{key: partial(self.press, key) for key in KEYS},
                "a": self.ask,
            },
            over=question if self.asking else None,
        )

    def press(self, key: str) -> None:
        self.pressed.append(key)

    def ask(self) -> None:
        self.asking = True

    def answer(self) -> None:
        self.asking = False


def run(
    browser: str, folder: Path, check: Callable[[Tab, Keyed], Awaitable[None]]
) -> None:
    app = Keyed()

    async def open_and_check() -> None:
        async with open_tab(browser, url) as tab:
            out = tab.frame_locator("iframe").locator("#out")
            await expect(out).to_have_text("one")
            await check(tab, app)

    with serve_framed(app, folder, INNER + BOXES) as url:
        shared.run(open_and_check())


async def pressed(tab: Tab, *keys: str) -> None:
    """Wait until the app has heard these keys, and no others."""
    text = f"Pressed: {' '.join(keys)}."
    # One more may come by mistake.
    await tab.wait_for_timeout(200)
    await expect(tab.get_by_text("Pressed: ")).to_have_text(text)


@in_each_browser
def test_page(browser: str, tmp_path: Path) -> None:
    """Keys work on the page, with exactly their modifiers."""

    async def check(tab: Tab, _: Keyed) -> None:
        for key in (
            *("Delete", "ControlOrMeta+k", "ControlOrMeta+Shift+z"),
            *("ControlOrMeta+z", "q", "Q", "Shift+Slash", "Space", "Enter"),
            # These are no shortcuts of the app.
            *("k", "Shift+q", "Alt+Delete", "ControlOrMeta+q"),
            *("Control+Meta+k", "Escape", "x"),
        ):
            await tab.keyboard.press(key)
        await pressed(
            tab,
            *("Delete", "Mod+k", "Shift+Mod+z", "Mod+z", "q", "q"),
            *("?", "Space", "Enter"),
        )

    run(browser, tmp_path, check)


@in_each_browser
def test_option(browser: str, tmp_path: Path) -> None:
    """Keys work with Option on a Mac, which changes their letter."""

    async def check(tab: Tab, _: Keyed) -> None:
        for key, code in (
            *(("\u222b", "KeyB"), ("Dead", "KeyE"), ("\u00a1", "Digit1")),
            # A keyboard may have the letter B in another place.
            *(("b", "KeyN"), ("n", "KeyB")),
        ):
            await tab.evaluate(
                "([key, code]) => document.body.dispatchEvent("
                "new KeyboardEvent('keydown', "
                "{ key, code, altKey: true, bubbles: true }))",
                [key, code],
            )
        await pressed(tab, "Alt+b", "Alt+e", "Alt+1", "Alt+b")

    run(browser, tmp_path, check)


@in_each_browser
def test_frame(browser: str, tmp_path: Path) -> None:
    """Keys work while the page in a frame has the focus, which misses them."""

    async def check(tab: Tab, _: Keyed) -> None:
        await tab.evaluate(
            "() => { window.keys = []; window.heard = (k) => keys.push(k); }"
        )
        frame = tab.frame_locator("iframe")
        await frame.locator("#spot").click()
        await tab.keyboard.press("Delete")
        await tab.keyboard.press("ControlOrMeta+k")
        await tab.keyboard.press("x")
        await pressed(tab, "Delete", "Mod+k")
        # Only what is no shortcut goes to the page in the frame.
        assert await tab.evaluate("keys.join()") in {"Control,x", "Meta,x"}

    run(browser, tmp_path, check)


@in_each_browser
def test_typing(browser: str, tmp_path: Path) -> None:
    """Keys do nothing while the user types, on the page or in a frame."""

    async def check(tab: Tab, app: Keyed) -> None:
        frame = tab.frame_locator("iframe")
        for place in (
            tab.get_by_label("Plain"),
            *(frame.locator(f"#{n}") for n in ("box", "lines", "free")),
        ):
            await place.click()
            for key in ("q", "Space", "Delete", "ControlOrMeta+k"):
                await tab.keyboard.press(key)
        await expect(frame.locator("#box")).to_have_value("q ")
        await frame.locator("#menu").focus()
        await tab.keyboard.press("q")
        # The app hears only what is left in the box on the page.
        await pressed(tab, "q ")
        # Keys work again after the user left the box.
        await frame.locator("#spot").click()
        await tab.keyboard.press("q")
        await pressed(tab, "q ", "q")
        assert app.pressed == ["q ", "q"]

    run(browser, tmp_path, check)


@in_each_browser
def test_controls(browser: str, tmp_path: Path) -> None:
    """Enter and Space press what has the focus, and other keys still work."""

    async def check(tab: Tab, _: Keyed) -> None:
        await tab.get_by_role("button", name="Press").focus()
        await tab.keyboard.press("Enter")
        await pressed(tab, "button")
        await tab.keyboard.press("Space")
        await pressed(tab, "button", "button")
        await tab.get_by_role("checkbox").focus()
        await tab.keyboard.press("Space")
        await pressed(tab, "button", "button", "tick")
        await tab.keyboard.press("q")
        await pressed(tab, "button", "button", "tick", "q")

    run(browser, tmp_path, check)


@in_each_browser
def test_box(browser: str, tmp_path: Path) -> None:
    """A key puts the cursor in a text box, also from a frame."""

    async def check(tab: Tab, _: Keyed) -> None:
        await tab.frame_locator("iframe").locator("#spot").click()
        await tab.keyboard.press("j")
        box = tab.get_by_label("Jump")
        await expect(box).to_be_focused()
        await tab.keyboard.type("jq")
        await expect(box).to_have_value("jq")
        await tab.keyboard.press("Escape")
        await expect(box).not_to_be_focused()
        await pressed(tab, "jq")
        await tab.keyboard.press("q")
        await pressed(tab, "jq", "q")

    run(browser, tmp_path, check)


@in_each_browser
def test_question(browser: str, tmp_path: Path) -> None:
    """Keys do nothing while a question waits for its answer."""

    async def check(tab: Tab, _: Keyed) -> None:
        await tab.frame_locator("iframe").locator("#spot").click()
        await tab.keyboard.press("a")
        yes = tab.get_by_role("button", name="Yes")
        await expect(yes).to_be_focused()
        for key in ("q", "j", "Delete", "Escape"):
            await tab.keyboard.press(key)
        await expect(yes).to_be_focused()
        await tab.keyboard.press("Enter")
        await expect(yes).not_to_be_visible()
        # The page in the frame has the focus again.
        assert await tab.evaluate("document.activeElement.tagName") == "IFRAME"
        await tab.keyboard.press("q")
        await pressed(tab, "q")

    run(browser, tmp_path, check)


@pytest.mark.parametrize("key", ["", "Ctrl+k", "Mod+", "Mod k", "mod+k"])
def test_mistakes(key: str) -> None:
    """An app cannot ask for a key that cannot be pressed."""
    with pytest.raises(ValidationError):
        Page("Title", keys={key: lambda: None})
    with pytest.raises(ValidationError):
        TextBox("Box", on_enter=lambda _: None, key=key)


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("e", "e"),
        ("e", "E"),
        ("Shift+Mod+z", "Mod+Shift+z"),
        ("?", "Shift+?"),
        ("Mod++", "Mod+Shift++"),
    ],
)
def test_twice(first: str, second: str) -> None:
    """A page refuses a key that has two uses, and names it."""
    press = list[str]().clear
    error = "Two things on the page use the key " + re.escape(second)
    box = TextBox("Box", on_enter=lambda _: None, key=first)
    button = Button("Button", press, key=second)
    with pytest.raises(ValueError, match=error):
        Page("Title", keys={first: press}, side=Section("Side", button))
    with pytest.raises(ValueError, match=error):
        Page("Title", (box, Menu("More", button)))
    with pytest.raises(ValueError, match=error):
        Page("Title", Section("Part", box), top=(button,))
    if first != second:
        with pytest.raises(ValueError, match=error):
            Page("Title", keys={first: press, second: press})


def test_not_twice() -> None:
    """Keys that differ in a modifier are different keys."""
    keys = ("z", "Mod+z", "Shift+Mod+z", "Alt+z", "+", "Mod++", "Alt", "F2")
    page = Page("Title", keys=dict.fromkeys(keys, lambda: None))
    assert tuple(key for key, _ in page.keys) == keys


def test_json() -> None:
    """The web page gets the keys under their names, with their calls."""
    drawing = Drawing()
    heard: list[str] = []
    page = Page("Title", keys={"Mod++": lambda: heard.append("plus")})
    dumped = page.model_dump(context=drawing)
    assert dumped["keys"] == (("Mod++", 0),)
    drawing.calls[0]("", b"")
    assert heard == ["plus"]
