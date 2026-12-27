"""Tests that a button shows that its function still runs."""

from pathlib import Path
from threading import Event

from browsers import TIMEOUT, blank_page, in_each_browser, serve, shared
from playwright.async_api import Page as Tab
from playwright.async_api import expect
from sample import Sample, run

from dreamland import Button, Part

# An app whose Python runs in the page.
COUNTER = '''
"""An app with two buttons."""

from dreamland import App, Button, OpenButton, Page


class Counter(App):
    added: int = 0
    counted: int = 0
    text: str = ""

    def page(self) -> Page:
        return Page(
            f"{self.added} added, {self.counted} counted",
            *([Button("Clear", self.clear)] if self.text else []),
            OpenButton("Open", self.open),
            Button("Add", self.add),
            Button("Count", self.count),
        )

    def add(self) -> None:
        self.added += 1

    def count(self) -> None:
        self.counted += 1

    def open(self, text: str) -> None:
        self.text = text

    def clear(self) -> None:
        self.added = self.counted = 0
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


# Picks a file, and presses a button once the file has been read. The page draws
# nothing until then, so the press still waits when the app gets the file.
PICK = """async () => {
    const add = document.querySelector("button[aria-label=Add]");
    const read = File.prototype.arrayBuffer;
    File.prototype.arrayBuffer = async function () {
        const bytes = await read.call(this);
        add.click();
        return bytes;
    };
    const files = new DataTransfer();
    files.items.add(new File(["text"], "a.txt"));
    const input = document.querySelector("input[type=file]");
    input.files = files.files;
    input.dispatchEvent(new Event("change", { bubbles: true }));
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
def test_another_button(browser: str, tmp_path: Path) -> None:
    """A button that takes the place of the one that works has no line."""
    go = Event()

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        def work() -> None:
            assert go.wait(20)

        more = [Button("Stop", app.heard.clear)] if app.heard else []
        return [
            *more,
            Button("Add", lambda: app.hear("add")),
            Button("Work", work),
        ]

    async def check(tab: Tab, _: Sample) -> None:
        # The answer to the first press moves the buttons while the second runs.
        await tab.evaluate("""() => {
            document.querySelector("button[aria-label=Add]").click();
            document.querySelector("button[aria-label=Work]").click();
        }""")
        try:
            stop = tab.get_by_role("button", name="Stop")
            await expect(stop).to_be_visible()
            for name in "Stop", "Add":
                button = tab.get_by_role("button", name=name)
                await expect(button).not_to_have_attribute("aria-busy", "true")
        finally:
            go.set()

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
            await expect(title).to_have_text(
                "0 added, 0 counted", timeout=TIMEOUT
            )
            await tab.evaluate(WATCH)
            await tab.get_by_role("button", name="Add").click()
            await expect(title).to_have_text("1 added, 0 counted")
            await tab.wait_for_function("window.marks.length === 2")
            assert await tab.evaluate("window.marks") == [
                "Add true: 0 added, 0 counted",
                "Add null: 1 added, 0 counted",
            ]
            assert await tab.evaluate(HURRY) == "2 added, 1 counted"
            await tab.evaluate(PICK)
            clear = tab.get_by_role("button", name="Clear")
            await expect(clear).to_be_visible()
            await expect(title).to_have_text("3 added, 1 counted")

    with serve(app) as port:
        shared.run(check(port))
