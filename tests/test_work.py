"""Tests that a button shows that its function still runs."""

from pathlib import Path
from threading import Event

from browsers import blank_page, in_each_browser, serve, shared
from playwright.async_api import Page as Tab
from playwright.async_api import expect
from sample import Sample, run

from dreamland import Button, Part

# An app whose Python runs in the page.
COUNTER = '''
"""An app with two buttons."""

from dreamland import App, Button, Page


class Counter(App):
    added: int = 0
    counted: int = 0

    def page(self) -> Page:
        return Page(
            f"{self.added} added, {self.counted} counted",
            Button("Add", self.add),
            Button("Count", self.count),
        )

    def add(self) -> None:
        self.added += 1

    def count(self) -> None:
        self.counted += 1
'''

# Notes each change of the mark that says that a function runs, and the title
# of the page at that time.
WATCH = """() => {
    const title = document.querySelector("h1");
    window.marks = [];
    new MutationObserver((changes) => {
        for (const { target } of changes) {
            const { textContent: name, ariaBusy: busy } = target;
            window.marks.push(`${name} ${busy}: ${title.textContent}`);
        }
    }).observe(document.body, {
        attributeFilter: ["aria-busy"], subtree: true,
    });
}"""

# Presses both buttons with nothing in between, then does something else, and
# gives the title at that moment.
HURRY = """() => {
    document.querySelector("button[aria-label=Add]").click();
    document.querySelector("button[aria-label=Count]").click();
    dispatchEvent(new Event("pointerdown"));
    return document.querySelector("h1").textContent;
}"""


@in_each_browser
def test_on_the_computer(browser: str, tmp_path: Path) -> None:
    """The button that was pressed has a line until its function ends."""
    go = Event()

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        def work() -> None:
            app.hear("start")
            assert go.wait(20)

        return [Button("Work", work), Button("Rest", app.heard.clear)]

    async def check(tab: Tab, app: Sample) -> None:
        work = tab.get_by_role("button", name="Work")
        await work.click()
        try:
            await expect(work).to_have_attribute("aria-busy", "true")
            await expect(work).to_have_css("opacity", "1", pseudo="after")
            rest = tab.get_by_role("button", name="Rest")
            await expect(rest).not_to_have_attribute("aria-busy", "true")
        finally:
            go.set()
        await expect(work).not_to_have_attribute("aria-busy", "true")
        assert app.heard == ["start"]

    run(browser, tmp_path, build, check)


@in_each_browser
def test_in_the_page(browser: str, tmp_path: Path) -> None:
    """The button is marked before its function runs, and no press is lost."""
    app = tmp_path / "counter.py"
    app.write_text(COUNTER)

    async def check(port: int) -> None:
        async with blank_page(browser) as tab:
            await tab.goto(f"http://localhost:{port}")
            title = tab.get_by_role("heading", level=1)
            await expect(title).to_have_text("0 added, 0 counted")
            await tab.evaluate(WATCH)
            await tab.get_by_role("button", name="Add").click()
            await expect(title).to_have_text("1 added, 0 counted")
            await tab.wait_for_function("window.marks.length === 2")
            assert await tab.evaluate("window.marks") == [
                "Add true: 0 added, 0 counted",
                "Add null: 1 added, 0 counted",
            ]
            assert await tab.evaluate(HURRY) == "2 added, 1 counted"

    with serve(app) as port:
        shared.run(check(port))
