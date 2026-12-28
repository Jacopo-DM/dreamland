"""Tests of the box for a date."""

import contextlib
from datetime import date
from pathlib import Path
from threading import Event
from typing import override

import pytest
from browsers import in_each_browser, open_tab, serve_app, shared
from hypothesis import example, given
from hypothesis import strategies as st
from playwright.async_api import Page as Tab
from playwright.async_api import expect
from pydantic import Field as PydanticField
from sample import Sample, run

from dreamland import (
    DateBox,
    Field,
    LocalApp,
    Page,
    Part,
    Text,
    UserError,
    session,
)

FIRST = date(2026, 1, 1)
LAST = date(2026, 12, 31)
MAY = date(2026, 5, 3)
# With `dispatch_event`, Playwright's Firefox crashes here.
TELL = """(box) => {
    box.dispatchEvent(new Event("input", { bubbles: true }));
}"""
LIMITS = "Choose a day from 1 January 2026 to 31 December 2026."


class Trip(LocalApp):
    """An app with the first and the last day of a trip."""

    first: date = MAY
    last: date = MAY
    heard: list[str] = PydanticField(default_factory=list)
    changes: int = 0

    @override
    def page(self) -> Page:
        return Page(
            f"Heard {len(self.heard)} changed {self.changes}",
            (
                Field(
                    "First day",
                    DateBox(
                        "First day",
                        self.first,
                        earliest=FIRST,
                        latest=LAST,
                        on_change=self.set_first,
                    ),
                ),
                Field(
                    "Last day",
                    DateBox(
                        "Last day",
                        self.last,
                        earliest=self.first,
                        latest=LAST,
                        on_change=self.set_last,
                    ),
                ),
            ),
        )

    def set_first(self, day: date) -> None:
        self.heard.append(f"first {day}")
        self.first = day
        self.last = max(day, self.last)

    def set_last(self, day: date) -> None:
        self.heard.append(f"last {day}")
        self.last = day


async def type_day(tab: Tab) -> None:
    """Type 1 January 2027, which reads the same with the month first."""
    for digits in ("1", "1", "2027"):
        await tab.keyboard.type(digits)
        await tab.keyboard.press("ArrowRight")


@in_each_browser
def test_two_days(browser: str, tmp_path: Path) -> None:
    """A picked day goes to the app at once, and another box can move."""
    app = Trip()

    async def check() -> None:
        async with open_tab(browser, url) as tab:
            first = tab.get_by_label("First day").locator("input")
            last = tab.get_by_label("Last day").locator("input")
            await expect(first).to_have_value("2026-05-03")
            await expect(first).to_have_attribute("min", "2026-01-01")
            await expect(first).to_have_attribute("max", "2026-12-31")
            await first.fill("2026-06-10")
            await expect(last).to_have_value("2026-06-10")
            await expect(last).to_have_attribute("min", "2026-06-10")
            await last.fill("2026-06-12")
            title = tab.get_by_role("heading", level=1)
            await expect(title).to_have_text("Heard 2 changed 0")
            # A drawing leaves the day that a browser has not told of yet.
            await first.evaluate(
                """(box) => Object.getOwnPropertyDescriptor(
                    HTMLInputElement.prototype, "value",
                ).set.call(box, "2026-07-01")"""
            )
            with app.change():
                app.changes += 1
            await expect(title).to_have_text("Heard 2 changed 1")
            await expect(first).to_have_value("2026-07-01")
            await first.evaluate(TELL)
            await expect(title).to_have_text("Heard 3 changed 1")
        assert app.heard == [
            "first 2026-06-10",
            "last 2026-06-12",
            "first 2026-07-01",
        ]
        assert (app.first, app.last) == (date(2026, 7, 1), date(2026, 7, 1))

    with serve_app(app, tmp_path) as url:
        shared.run(check())


@in_each_browser
def test_beyond_a_limit(browser: str, tmp_path: Path) -> None:
    """The box keeps a wrong day and says what is wrong; the app never hears."""
    app = Trip()

    async def check() -> None:
        async with open_tab(browser, url) as tab:
            first = tab.get_by_label("First day").locator("input")
            wrong = tab.get_by_role("alert")
            for day, problem in (
                ("2027-05-03", LIMITS),
                ("2025-12-31", LIMITS),
                ("0026-05-03", "Type all four digits of the year."),
            ):
                await first.fill(day)
                await expect(wrong).to_contain_text(problem)
                await expect(first).to_have_attribute("aria-invalid", "true")
                await expect(first).to_have_value(day)
                await wrong.get_by_role("button", name="Dismiss").click()
                await expect(wrong).to_have_count(0)
                await expect(first).to_have_value("2026-05-03")
                await expect(first).not_to_have_attribute(
                    "aria-invalid", "true"
                )
            # A good day after a wrong one takes the message away.
            await first.fill("2027-05-03")
            await expect(wrong).to_be_visible()
            await first.fill("2026-01-01")
            await expect(wrong).to_have_count(0)
            title = tab.get_by_role("heading", level=1)
            await expect(title).to_have_text("Heard 1 changed 0")
            # An empty box goes back to the app's day.
            await first.fill("")
            await expect(first).to_have_value("2026-01-01")
            await expect(wrong).to_have_count(0)
        assert app.heard == ["first 2026-01-01"]

    with serve_app(app, tmp_path) as url:
        shared.run(check())


def test_moved_limit(tmp_path: Path) -> None:
    """A refused day goes to the app once the app allows it."""
    app = Trip(last=date(2026, 6, 12))

    async def check() -> None:
        async with open_tab("chromium", url) as tab:
            first = tab.get_by_label("First day").locator("input")
            last = tab.get_by_label("Last day").locator("input")
            wrong = tab.get_by_role("alert")
            await last.fill("2026-05-01")
            await expect(wrong).to_contain_text("from 3 May 2026 to")
            await first.fill("2026-05-02")
            await expect(wrong).to_contain_text("from 2 May 2026 to")
            assert app.last == date(2026, 6, 12)
            await first.fill("2026-04-30")
            await expect(wrong).to_have_count(0)
            title = tab.get_by_role("heading", level=1)
            await expect(title).to_have_text("Heard 3 changed 0")
            await expect(last).to_have_value("2026-05-01")
        assert app.heard[-1] == "last 2026-05-01"

    with serve_app(app, tmp_path) as url:
        shared.run(check())


@in_each_browser
def test_typed_day(browser: str, tmp_path: Path) -> None:
    """A typed day waits for Enter, and half a day never leaves the box."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        day = date.fromisoformat(app.heard[-1]) if app.heard else None
        return [
            Text(f"heard {len(app.heard)}"),
            DateBox("Day", day, on_change=lambda new: app.hear(str(new))),
        ]

    async def check(tab: Tab, app: Sample) -> None:
        day = tab.get_by_label("Day")
        wrong = tab.get_by_role("alert")
        await expect(day).to_have_value("")
        # An untouched empty box is fine.
        await day.focus()
        await day.blur()
        await expect(wrong).to_have_count(0)
        await day.focus()
        await tab.keyboard.type("1")
        await tab.keyboard.press("Enter")
        # Firefox does not say that half a date is in the box.
        if browser != "firefox":
            await expect(wrong).to_contain_text("not complete")
            await wrong.get_by_role("button", name="Dismiss").click()
        await expect(wrong).to_have_count(0)
        assert not await day.evaluate("(box) => box.validity.badInput")
        await day.focus()
        await type_day(tab)
        await expect(day).to_have_value("2027-01-01")
        assert app.heard == []
        # Enter, and then leaving the box, says it once.
        await tab.keyboard.press("Enter")
        await expect(tab.get_by_text("heard 1")).to_be_visible()
        await day.blur()
        await expect(day).to_have_value("2027-01-01")
        assert app.heard == ["2027-01-01"]

    run(browser, tmp_path, build, check)


def test_one_limit(tmp_path: Path) -> None:
    """With one limit, the message names only that one."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        def hear(day: date) -> None:
            app.hear(str(day))

        return [
            Text(f"heard {len(app.heard)}"),
            DateBox("From", None, earliest=MAY, on_change=hear),
            DateBox("Until", None, latest=MAY, on_change=hear),
        ]

    async def check(tab: Tab, app: Sample) -> None:
        wrong = tab.get_by_role("alert")
        await tab.get_by_label("From").fill("2026-05-02")
        await expect(wrong).to_contain_text("Choose 3 May 2026 or a later day.")
        await wrong.get_by_role("button", name="Dismiss").click()
        await tab.get_by_label("Until").fill("2026-05-04")
        await expect(wrong).to_contain_text(
            "Choose 3 May 2026 or an earlier day."
        )
        assert app.heard == []
        # The limit itself is allowed.
        await tab.get_by_label("Until").fill("2026-05-03")
        await expect(tab.get_by_text("heard 1")).to_be_visible()
        await expect(wrong).to_have_count(0)
        assert app.heard == ["2026-05-03"]

    run("chromium", tmp_path, build, check)


def test_slow_app(tmp_path: Path) -> None:
    """The app gets each day in turn, and a refused one leaves the box."""
    free = Event()

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        def change(day: date) -> None:
            assert free.wait(60)
            app.hear(str(day))
            if day == LAST:
                message = "The office is closed."
                raise UserError(message)

        good = [each for each in app.heard if each != str(LAST)]
        value = date.fromisoformat(good[-1]) if good else MAY
        return [
            Text(f"heard {len(app.heard)}"),
            DateBox("Day", value, on_change=change),
        ]

    async def check(tab: Tab, app: Sample) -> None:
        day = tab.get_by_label("Day")
        # The app is busy with the 4th, so going back to the 3rd is a change.
        await day.fill("2026-05-04")
        await day.fill("2026-05-03")
        await day.blur()
        free.set()
        await expect(tab.get_by_text("heard 2")).to_be_visible()
        await expect(day).to_have_value("2026-05-03")
        await day.fill("2026-12-31")
        await expect(tab.get_by_role("alert")).to_contain_text("closed")
        await expect(day).to_have_value("2026-05-03")
        assert app.heard == ["2026-05-04", "2026-05-03", "2026-12-31"]

    run("chromium", tmp_path, build, check)


def test_impossible_date_box() -> None:
    """A date box that cannot show its date is refused at once."""
    with pytest.raises(ValueError, match="'A' cannot show 2025-12-31"):
        DateBox("A", date(2025, 12, 31), earliest=FIRST, on_change=print)
    with pytest.raises(ValueError, match="'A' cannot show 2027-01-01"):
        DateBox("A", date(2027, 1, 1), latest=LAST, on_change=print)
    with pytest.raises(ValueError, match="'A' cannot show None"):
        DateBox("A", None, earliest=LAST, latest=FIRST, on_change=print)


@given(
    st.text() | st.dates().map(str) | st.dates(min_value=FIRST).map(str),
)
@example("2026-05-03")
@example("2027-01-01")
def test_day_boundary(text: str) -> None:
    """Whatever the page sends, the app hears only days within the limits."""
    app = Trip()
    running = session.Session(app)
    running.reply()
    event = session.Event(call=0, text=text).model_dump_json()
    with contextlib.suppress(ValueError):
        running.send(event)
    assert FIRST <= app.first <= LAST
    assert app.heard in ([], [f"first {app.first}"])
