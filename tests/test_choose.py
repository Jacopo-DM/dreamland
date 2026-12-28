"""Tests of code and tables in which the user chooses something."""

from collections.abc import Awaitable, Callable
from pathlib import Path

import pytest
from browsers import in_each_browser, open_tab, serve_app, shared
from playwright.async_api import Page as Tab
from playwright.async_api import expect
from sample import Sample, run

from dreamland import Button, Code, LocalApp, Part, Section, Table, session

EXAMPLES = Path(__file__).parents[1] / "examples"
LONG = "\n".join(["x = '''", "one", "'''", *(f"y = {n}" for n in range(200))])
SHOWN = 150


@in_each_browser
def test_lines(browser: str, tmp_path: Path) -> None:
    """A click on a line of code tells the app its number."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        if not app.heard:
            return [Code(LONG, on_line=lambda line: app.hear(str(line)))]
        return [Code(LONG, marks={2: "error", SHOWN: "good"}, show=SHOWN)]

    async def check(tab: Tab, app: Sample) -> None:
        lines = tab.locator("button.line")
        await expect(lines).to_have_count(203)
        # A string that goes on is coloured in each of its lines.
        await expect(lines.nth(1).locator(".string")).to_have_text("one")
        await lines.nth(1).click()
        await expect(lines).to_have_count(0)
        assert app.heard == ["2"]
        await expect(tab.locator(".line.error .at")).to_have_text("2")
        good = tab.locator(".line.good")
        await expect(good.locator(".at")).to_have_text(str(SHOWN))
        await expect(good).to_be_in_viewport()
        assert await tab.evaluate("scrollY") == 0

    run(browser, tmp_path, build, check)


@in_each_browser
def test_rows(browser: str, tmp_path: Path) -> None:
    """The mouse and the arrow keys choose a row, which stays in sight."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        press = Button("Press", lambda: app.hear("pressed"))
        rows = {f"r{n}": (f"Row {n}", press) for n in range(60)}
        picked = [each for each in app.heard if each in rows]
        chosen = picked[-1] if picked else None
        table = Table("Rows", "ab", rows, chosen=chosen, on_choose=app.hear)
        jump = Button("Jump", lambda: app.hear("r59"), key="ArrowDown")
        return [jump, Section("Table", table)]

    async def check(tab: Tab, app: Sample) -> None:
        # All of the table's box is in sight.
        await tab.set_viewport_size({"width": 1000, "height": 1200})
        chosen = tab.get_by_role("row", selected=True)
        await expect(chosen).to_have_count(0)
        await tab.get_by_text("Row 1", exact=True).click()
        await expect(chosen).to_contain_text("Row 1")
        # In the table, the arrow keys are not the page's.
        await chosen.focus()
        await tab.keyboard.press("ArrowDown")
        await expect(chosen).to_contain_text("Row 2")
        await expect(chosen).to_be_focused()
        await tab.keyboard.press("ArrowUp")
        await expect(chosen).to_contain_text("Row 1")
        await tab.keyboard.press("ArrowUp")
        await expect(chosen).to_contain_text("Row 0")
        # There is none above the first one.
        await tab.keyboard.press("ArrowUp")
        # A button in a row is only a button.
        await tab.get_by_role("button", name="Press").nth(5).click()
        await tab.get_by_role("button", name="Jump").click()
        await expect(chosen).to_contain_text("Row 59")
        await expect(chosen).to_be_in_viewport()
        assert app.heard == ["r1", "r2", "r1", "r0", "pressed", "r59"]

    run(browser, tmp_path, build, check)


def test_mistakes() -> None:
    """Code and a table name what they do not have."""
    with pytest.raises(ValueError, match="no line 2"):
        Code("one", show=2)
    with pytest.raises(ValueError, match="no line 0"):
        Code("one", marks={0: "good"})
    with pytest.raises(ValueError, match="needs an id for each row"):
        Table("A", "a", [("x",)], on_choose=print)
    with pytest.raises(ValueError, match="no row 'z'"):
        Table("A", "a", {"x": ("x",)}, chosen="z")


def run_example(
    name: str,
    browser: str,
    folder: Path,
    monkeypatch: pytest.MonkeyPatch,
    check: Callable[[Tab], Awaitable[None]],
) -> None:
    monkeypatch.syspath_prepend(EXAMPLES)
    app = session.find(name)
    assert issubclass(app, LocalApp)

    async def open_and_check() -> None:
        async with open_tab(browser, url) as tab:
            await check(tab)

    with serve_app(app(), folder, EXAMPLES / f"{name}.py") as url:
        shared.run(open_and_check())


@in_each_browser
def test_quiz(
    browser: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The quiz says whether the line was right, and counts."""

    async def check(tab: Tab) -> None:
        for line, verdict in (
            ("41", "Right"),
            ("1", "Not that line"),
            ("26", "Right"),
            ("7", "Right"),
        ):
            at = tab.locator(".at").get_by_text(line, exact=True)
            await at.click()
            await expect(tab.get_by_text(verdict, exact=True)).to_be_visible()
            # The second press comes too late to skip a question.
            await tab.evaluate(
                "() => { for (const _ of [1, 2]) document.body.dispatchEvent("
                "new KeyboardEvent('keydown', {key: 'Enter', bubbles: true}))}"
            )
            await expect(tab.get_by_text(verdict, exact=True)).to_be_hidden()
        await expect(tab.get_by_text("3 of 4 right.")).to_be_visible()
        await tab.get_by_role("button", name="Start again").click()
        await expect(tab.get_by_text("Question 1 of 4")).to_be_visible()

    run_example("quiz", browser, tmp_path, monkeypatch, check)


@in_each_browser
def test_bibliography(
    browser: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The keys settle each entry."""

    async def check(tab: Tab) -> None:
        chosen = tab.get_by_role("row", selected=True)
        use = tab.get_by_role("button", name="Use this record")
        left = tab.locator("header")
        press = tab.keyboard.press
        await expect(use).to_be_enabled()
        for key, place in (("c", 1), ("c", 0), ("2", 1), ("1", 0), ("5", 0)):
            await press(key)
            await expect(tab.get_by_role("radio").nth(place)).to_be_checked()
        await press("v")
        await expect(tab.locator(".message.warning")).to_be_visible()
        await press("u")
        await expect(left).to_contain_text("3 of 4 left")
        await expect(chosen).to_contain_text("holm2021")
        await press("t")
        box = tab.get_by_role("textbox", name="title")
        await box.fill("A new title")
        await box.press("Enter")
        await expect(chosen).to_contain_text("A new title")
        await press("d")
        await expect(tab.get_by_role("dialog")).to_be_visible()
        await press("Escape")
        await expect(tab.get_by_role("dialog")).to_have_count(0)
        await press("a")
        await expect(chosen).to_contain_text("ek2016")
        await press("v")
        await expect(chosen).to_contain_text("notes2012")
        await expect(tab.get_by_text("No records found.")).to_be_visible()
        await press("a")
        await expect(left).to_contain_text("0 of 4 left")
        await press("n")
        resolved = tab.get_by_text("Everything is resolved.")
        await expect(resolved).to_be_visible()

    run_example("bibliography", browser, tmp_path, monkeypatch, check)


@in_each_browser
def test_undo_approval(
    browser: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Undo opens an approved entry again, also the last one."""

    async def check(tab: Tab) -> None:
        chosen = tab.get_by_role("row", selected=True)
        left = tab.locator("header")
        undo = tab.get_by_role("button", name="Undo")
        press = tab.keyboard.press
        first = await chosen.inner_text()
        await press("a")
        await expect(left).to_contain_text("3 of 4 left")
        await undo.click()
        await expect(left).to_contain_text("4 of 4 left")
        await expect(chosen).to_have_text(first, use_inner_text=True)
        await expect(undo).to_have_count(0)
        for count in (3, 2, 1, 0):
            await press("a")
            await expect(left).to_contain_text(f"{count} of 4 left")
        resolved = tab.get_by_text("Everything is resolved.")
        await expect(resolved).to_be_visible()
        await undo.click()
        await expect(left).to_contain_text("1 of 4 left")
        await expect(chosen).to_contain_text("notes2012")
        await press("a")
        await expect(resolved).to_be_visible()
        # A second press by accident does not take the button away.
        await press("a")
        await expect(left).to_contain_text("0 of 4 left")
        await undo.click()
        await expect(left).to_contain_text("1 of 4 left")

    run_example("bibliography", browser, tmp_path, monkeypatch, check)


@in_each_browser
def test_undo_approval_keeps_edit(
    browser: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Undo keeps a title that the user changed after the approval."""

    async def check(tab: Tab) -> None:
        chosen = tab.get_by_role("row", selected=True)
        left = tab.locator("header")
        first = tab.get_by_role("row").nth(1)
        await tab.keyboard.press("a")
        await expect(left).to_contain_text("3 of 4 left")
        await first.click()
        await tab.keyboard.press("t")
        box = tab.get_by_role("textbox", name="title")
        await box.fill("A new title")
        await box.press("Enter")
        await expect(chosen).to_contain_text("A new title")
        undo = tab.get_by_role("button", name="Undo")
        await undo.click()
        # The click takes the message away, so the page is up to date.
        await expect(undo).to_have_count(0)
        await expect(left).to_contain_text("4 of 4 left")
        await expect(chosen).to_contain_text("A new title")

    run_example("bibliography", browser, tmp_path, monkeypatch, check)
