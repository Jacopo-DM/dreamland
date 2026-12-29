"""Tests of changes that Python on the computer makes by itself."""

import asyncio
import json
import socket
import subprocess  # ruff: ignore[suspicious-subprocess-import]
import sys
import threading
import time
from collections.abc import Generator
from contextlib import contextmanager
from functools import partial
from http.client import HTTPConnection
from pathlib import Path
from typing import override

import pytest
from browsers import (
    blank_page,
    in_each_browser,
    open_tab,
    press_copy,
    serve_app,
    shared,
    stop_clock,
)
from playwright.async_api import Page as Tab
from playwright.async_api import expect
from pydantic import Field

from dreamland import (
    Button,
    List,
    LocalApp,
    NumberBox,
    Page,
    TextBox,
    UserError,
    bundle,
    local,
    server,
    session,
)

EXAMPLE = Path(__file__).parents[1] / "examples" / "downloads.py"
# What the spec allows, in milliseconds.
LIVE = 1000
SCROLL = 1000
# A press that is shorter than the second for which it holds a change back.
HELD = 900


class Words(LocalApp):
    words: list[str] = Field(default_factory=list)
    pressed: list[str] = Field(default_factory=list)

    @override
    def page(self) -> Page:
        return Page(
            f"Pressed {len(self.pressed)}",
            List(Button(w, partial(self.press, w)) for w in self.words),
        )

    def press(self, word: str) -> None:
        # A click already holds the lock.
        with self.change():
            self.pressed.append(word)


async def hide(tab: Tab, *, hidden: bool) -> None:
    await tab.evaluate(
        """hidden => {
            Object.defineProperty(document, "hidden", {
                value: hidden, configurable: true,
            });
            document.dispatchEvent(new Event("visibilitychange"));
        }""",
        hidden,
    )


@in_each_browser
def test_background(browser: str, tmp_path: Path) -> None:
    """A change in the background shows without a click, and is saved."""
    app = Words()

    def work() -> None:
        with app.change():
            app.words.append("one")

    async def check() -> None:
        async with open_tab(browser, url) as tab:
            app.in_background(work)
            row = tab.locator("li")
            await expect(row).to_have_text(["one"], timeout=LIVE)

    with serve_app(app, tmp_path) as url:
        shared.run(check())
    saved = json.loads((tmp_path / "data.json").read_text())
    assert saved["words"] == ["one"]


class Growing(Words):
    @override
    def page(self) -> Page:
        return Page(
            "Growing",
            # Each one pushes the rest of the page down.
            *(Button(f"Forget {w}", self.words.clear) for w in self.words),
            TextBox("Word", text="", on_enter=self.words.append),
            Button("Press", partial(self.press, "Press")),
        )


@in_each_browser
@pytest.mark.parametrize("typed", [True, False])
def test_press(browser: str, tmp_path: Path, *, typed: bool) -> None:
    """A button does not move while the user presses it."""
    app = Growing()

    async def check() -> None:
        async with open_tab(browser, url) as tab:
            if typed:
                # The press leaves the box, which sends its text.
                await tab.get_by_role("textbox").fill("one")
            await tab.get_by_role("button", name="Press").hover()
            # Without this, a busy computer can hold the button for longer than
            # the second for which the page waits.
            await stop_clock(tab)
            await tab.mouse.down()
            if not typed:
                with app.change():
                    app.words.append("one")
            await tab.clock.run_for(HELD)
            # The change gets the time to come, which the page must not show.
            await asyncio.sleep(0.5)
            await tab.mouse.up()
            await tab.clock.resume()
            forget = tab.get_by_role("button", name="Forget one")
            await expect(forget).to_be_visible()
            # An answer to this click comes after that to the press.
            await forget.click()
            await expect(forget).to_have_count(0)

    with serve_app(app, tmp_path) as url:
        shared.run(check())
    assert app.pressed == ["Press"]


@in_each_browser
def test_long_press(browser: str, tmp_path: Path) -> None:
    """A press that does not end holds a change back only for a second."""
    app = Words()

    async def check() -> None:
        async with open_tab(browser, url) as tab:
            await tab.mouse.down()
            with app.change():
                app.words.append("one")
            await expect(tab.locator("li")).to_have_text(["one"])

    with serve_app(app, tmp_path) as url:
        shared.run(check())


@in_each_browser
def test_background_example(
    browser: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The example's downloads go on by themselves, until they are removed."""
    monkeypatch.syspath_prepend(EXAMPLE.parent)
    app = session.find(EXAMPLE.stem)
    assert issubclass(app, LocalApp)

    async def check() -> None:
        async with open_tab(browser, url) as tab:
            await tab.get_by_role("button", name="Download").click()
            alert = tab.get_by_role("alert")
            await expect(alert).to_contain_text("Type a name first.")
            await tab.get_by_role("textbox").fill("cats")
            await tab.get_by_role("button", name="Download").click()
            row = tab.locator("li")
            # Two readings, because the first may be of any number.
            await expect(row).to_have_count(1)
            first = await row.inner_text()
            await expect(row).not_to_have_text([first], timeout=LIVE)
            await row.get_by_role("button").click()
            await expect(row).to_have_count(0)

    with serve_app(app(), tmp_path) as url:
        shared.run(check())


def test_background_example_restart(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A download that was not done goes on at the next start."""
    monkeypatch.syspath_prepend(EXAMPLE.parent)
    app = session.find(EXAMPLE.stem)
    assert issubclass(app, LocalApp)
    file = tmp_path / "data.json"
    file.write_text(
        '{"videos": [{"id": "a", "name": "cats", "percent": 98},'
        ' {"id": "b", "name": "dogs", "percent": 100}]}'
    )
    running = local.start(app, file)
    assert isinstance(running, local.LocalSession)
    shown = running.reply()
    number = json.loads(shown)["number"]
    while "cats (100%)" not in shown:
        newer = running.newer(number, 5)
        assert newer is not None
        number, shown = newer.number, newer.reply
    assert "dogs (100%)" in shown


def test_background_failed_change(tmp_path: Path) -> None:
    """What a failed block changed stays, and is saved and shown."""
    app = Words()
    running = local.LocalSession(app, tmp_path / "data")

    def fail() -> None:
        with app.change():
            app.words.append("one")
            message = "too late"
            raise ValueError(message)

    number = json.loads(running.reply())["number"]
    with pytest.raises(ValueError, match="too late"):
        fail()
    assert "one" in (tmp_path / "data").read_text()
    newer = running.newer(number, 5)
    assert newer is not None
    assert '"one"' in newer.reply


def test_background_unattached() -> None:
    """An app that nobody shows can change too."""
    app = Words()
    with app.change():
        app.words.append("one")
    assert app.words == ["one"]


def test_background_pace(tmp_path: Path) -> None:
    """Quick changes make at most 25 pages a second, and the last one shows."""
    app = Words()
    running = local.LocalSession(app, tmp_path / "data")
    assert running.newer(0, 0) is not None
    number = 1

    def work() -> None:
        for i in range(500):
            with app.change():
                app.words[:] = [str(i)]
            time.sleep(0.001)

    start = time.monotonic()
    app.in_background(work)
    shown = ""
    while "499" not in shown:
        newer = running.newer(number, 5)
        assert newer is not None
        number, shown = newer.number, newer.reply
    assert 1 < number <= 2 + (time.monotonic() - start) / local.PAUSE
    # Nothing is new now.
    assert running.newer(number, 0.01) is None


def test_twenty_pages_a_second(tmp_path: Path) -> None:
    """A change 0.05 seconds after the last page shows at once."""
    app = Words()
    running = local.LocalSession(app, tmp_path / "data")
    running.reply()
    time.sleep(0.05)
    with app.change():
        app.words.append("one")
    assert running.newer(1, 0) is not None


def test_background_wait_ends(tmp_path: Path) -> None:
    """A wait ends on time, also if a change is too fresh to be drawn."""
    app = Words()
    running = local.LocalSession(app, tmp_path / "data")
    running.reply()
    with app.change():
        app.words.append("one")
    assert running.newer(1, 0) is None


@in_each_browser
def test_tabs(browser: str, tmp_path: Path) -> None:
    """All tabs show the same page."""
    app = Words(words=["one"])

    async def check() -> None:
        async with open_tab(browser, url) as first:
            second = await first.context.new_page()
            await second.goto(url)
            await second.get_by_role("button", name="one").click()
            for tab in (first, second):
                heading = tab.get_by_role("heading")
                await expect(heading).to_have_text("Pressed 1", timeout=LIVE)
                await expect(tab).to_have_title("Pressed 1")
            with app.change():
                app.words.append("two")
            for tab in (first, second):
                row = tab.locator("li")
                await expect(row).to_have_text(["one", "two"], timeout=LIVE)

    with serve_app(app, tmp_path) as url:
        shared.run(check())


@in_each_browser
def test_many_tabs(browser: str, tmp_path: Path) -> None:
    """Tabs that nobody sees leave connections to the others."""
    app = Words(words=["one"])

    async def check() -> None:
        async with open_tab(browser, url) as first:
            for _ in range(8):
                await hide(first, hidden=True)
                tab = await first.context.new_page()
                await tab.goto(url)
                button = tab.get_by_role("button", name="one")
                await expect(button).to_be_visible()
                await hide(tab, hidden=True)
            await first.get_by_role("button", name="one").click()
            heading = first.get_by_role("heading")
            await expect(heading).to_have_text("Pressed 1")
            # It catches up once somebody sees it again.
            with app.change():
                app.words.append("two")
            await hide(first, hidden=False)
            await expect(first.locator("li")).to_have_text(["one", "two"])

    with serve_app(app, tmp_path) as url:
        shared.run(check())


def test_closed_tabs(tmp_path: Path) -> None:
    """The stream of a tab ends once the tab is closed."""
    app = Words()

    def streams() -> int:
        # The server names its threads after their function.
        return sum(
            "process_request" in thread.name for thread in threading.enumerate()
        )

    with serve_app(app, tmp_path) as url:
        # Streams of other tests may still be ending.
        before = streams()
        connection = HTTPConnection(url.removeprefix("http://"))
        connection.request("GET", "/pages")
        response = connection.getresponse()
        assert response.readline().startswith(b"data: {")
        assert response.readline() == b"\n"
        assert response.readline() == b":\n"
        assert streams() > 0
        response.close()
        connection.close()

        def ended(_: int) -> bool:
            time.sleep(0.05)
            return streams() <= before

        # For at least 10 seconds.
        assert any(map(ended, range(200)))


@in_each_browser
def test_app_knows_whether_a_tab_has_it_open(
    browser: str, tmp_path: Path
) -> None:
    """The app is open while at least one tab shows it."""
    app = Words()

    def wait(*, expected: bool) -> None:
        until = time.monotonic() + 10
        while app.is_open is not expected:
            assert time.monotonic() < until
            time.sleep(0.05)

    async def expect_open(*, expected: bool) -> None:
        await asyncio.to_thread(wait, expected=expected)

    async def check() -> None:
        async with open_tab(browser, url) as first:
            await expect_open(expected=True)
            await hide(first, hidden=True)
            await expect_open(expected=False)
            second = await first.context.new_page()
            await second.goto(url)
            await expect_open(expected=True)
            await hide(first, hidden=False)
            await second.close()
            # Longer than the server needs to notice.
            await asyncio.sleep(3 * server.BEAT)
            assert app.is_open
        await expect_open(expected=False)

    assert not app.is_open
    with serve_app(app, tmp_path) as url:
        shared.run(check())


@in_each_browser
def test_old_page(browser: str, tmp_path: Path) -> None:
    """A click does what its button said, also if the page has changed."""
    app = Words(words=["one"])

    async def check() -> None:
        async with open_tab(browser, url) as tab:
            # So that the tab does not learn of the change.
            await hide(tab, hidden=True)
            with app.change():
                app.words.insert(0, "zero")
            await tab.get_by_role("button", name="one").click()
            await expect(tab.locator("li")).to_have_text(["zero", "one"])
            assert app.pressed == ["one"]

    with serve_app(app, tmp_path) as url:
        shared.run(check())


@in_each_browser
def test_very_old_page(browser: str, tmp_path: Path) -> None:
    """A click on a page that is too old only brings the newest page."""
    app = Words(words=["one"])

    async def check() -> None:
        async with open_tab(browser, url) as tab:
            await hide(tab, hidden=True)
            with app.change():
                app.words.insert(0, "zero")
            for _ in range(local.KEPT + 1):
                await tab.request.post(f"{url}/reply")
            await tab.get_by_role("button", name="one").click()
            await expect(tab.locator("li")).to_have_text(["zero", "one"])
            alert = tab.get_by_role("alert")
            await expect(alert).to_contain_text("Please press again.")
            assert app.pressed == []
            await tab.get_by_role("button", name="one").click()
            await expect(tab.get_by_role("heading")).to_have_text("Pressed 1")
            assert app.pressed == ["one"]

    with serve_app(app, tmp_path) as url:
        shared.run(check())


def test_old_page_kept(tmp_path: Path) -> None:
    """The last pages are kept, but not those of an earlier start."""
    app = Words(words=["one"])
    running = local.LocalSession(app, tmp_path / "data")
    first = json.loads(running.reply())

    def press(run: str) -> bool:
        event = local.LocalEvent(
            call=0, text="", run=run, number=first["number"]
        )
        reply = json.loads(running.send(event.model_dump_json()))
        return reply["accepted"] is True

    for _ in range(local.KEPT - 1):
        running.reply()
    assert press(first["run"])
    assert not press(first["run"])
    assert not press("another")
    assert app.pressed == ["one"]


class Notes(LocalApp):
    names: list[str] = Field(default_factory=list)
    busy: bool = False

    @override
    def page(self) -> Page:
        boxes = (Button("Stop", self.names.clear),) if self.busy else ()
        main = TextBox("New", button="Add", on_enter=self.names.append)
        rows = {
            name: (
                Button(f"Delete {name}", partial(self.names.remove, name)),
                TextBox(f"Note on {name}", button="Keep", on_enter=print),
            )
            for name in self.names
        }
        return Page("Notes", *boxes, main, List(rows))


@in_each_browser
@pytest.mark.parametrize("label", ["New", "Note on b"])
def test_typing(browser: str, label: str, tmp_path: Path) -> None:
    """A change leaves the text that the user is typing, and the cursor."""
    app = Notes(names=["a", "b", "c"])
    orders = [["a", "b"], ["b", "a", "c"], ["c", "a", "b"], ["d", "c", "b"]]

    async def check() -> None:
        async with open_tab(browser, url) as tab:
            box = tab.get_by_role("textbox", name=label, exact=True)
            await box.fill("helo")
            await box.press("ArrowLeft")
            buttons = tab.locator("li button:first-child")
            for order in orders:
                with app.change():
                    app.names[:] = order
                    app.busy = not app.busy
                shown = [f"Delete {name}" for name in order]
                await expect(buttons).to_have_text(shown)
            await expect(box).to_be_focused()
            await tab.keyboard.type("l")
            await expect(box).to_have_value("hello")

    with serve_app(app, tmp_path) as url:
        shared.run(check())


@in_each_browser
def test_scroll(browser: str, tmp_path: Path) -> None:
    """A change leaves the scroll position."""
    app = Words(words=[f"word {i}" for i in range(100)])

    async def check() -> None:
        async with open_tab(browser, url) as tab:
            await tab.evaluate(f"scrollTo(0, {SCROLL})")
            with app.change():
                app.words[:] = [f"{word}!" for word in app.words]
                app.words.append("last")
            await expect(tab.locator("li").last).to_have_text("last")
            assert await tab.evaluate("scrollY") == SCROLL

    with serve_app(app, tmp_path) as url:
        shared.run(check())


class Trouble(LocalApp):
    mood: str = "fine"

    @override
    def page(self) -> Page:
        if self.mood == "broken":
            message = "no page"
            raise ValueError(message)
        return Page(
            f"Feeling {self.mood}",
            Button("Fail", self.fail),
            Button("Break", self.break_page),
            Button("Fail later", self.fail_later),
            Button("Refuse later", self.refuse_later),
        )

    def fail(self) -> None:
        self.mood = "bad"
        message = "oh no"
        raise ValueError(message)

    def break_page(self) -> None:
        self.mood = "broken"

    def fail_later(self) -> None:
        self.in_background(self.fail)

    def refuse_later(self) -> None:
        def work() -> None:
            message = "Not today."
            raise UserError(message)

        self.in_background(work)


ERRORS = [
    ("Fail", "ValueError: oh no"),
    ("Break", "ValueError: no page"),
    ("Fail later", "ValueError: oh no"),
    ("Refuse later", "Not today."),
]


@in_each_browser
@pytest.mark.parametrize(("button", "text"), ERRORS)
def test_error(browser: str, button: str, text: str, tmp_path: Path) -> None:
    """An error in the app shows until Dismiss, and the app keeps running."""
    app = Trouble()

    async def check() -> None:
        async with open_tab(browser, url) as tab:
            alert = tab.get_by_role("alert")
            # Twice, because the same error may come again.
            for _ in range(2):
                press = tab.get_by_role("button", name=button, exact=True)
                await press.click()
                await expect(alert.locator("p")).to_have_text(text)
                await alert.get_by_role("button", name="Dismiss").click()
                await expect(alert).to_have_count(0)
            with app.change():
                app.mood = "better"
            heading = tab.get_by_role("heading")
            await expect(heading).to_have_text("Feeling better")

    with serve_app(app, tmp_path) as url:
        shared.run(check())


@in_each_browser
def test_error_first_page(browser: str, tmp_path: Path) -> None:
    """An app whose first page fails shows the error, until the page works."""
    app = Trouble(mood="broken")

    async def check() -> None:
        async with open_tab(browser, url) as tab:
            alert = tab.get_by_role("alert")
            await expect(alert).to_contain_text("ValueError: no page")
            with app.change():
                app.mood = "better"
            heading = tab.get_by_role("heading")
            await expect(heading).to_have_text("Feeling better")

    with serve_app(app, tmp_path) as url:
        shared.run(check())


def test_error_before_start(tmp_path: Path) -> None:
    """Work that the app starts before it is shown waits until then."""
    app = Trouble()
    app.fail_later()
    time.sleep(0.05)
    assert app.mood == "fine"
    running = local.LocalSession(app, tmp_path / "data")
    number, shown = 0, ""
    while "oh no" not in shown:
        newer = running.newer(number, 5)
        assert newer is not None
        number, shown = newer.number, newer.reply


def test_error_unsavable(tmp_path: Path) -> None:
    """Data that cannot become JSON shows an error, and the app goes on."""
    app = Words()
    running = local.LocalSession(app, tmp_path / "data")
    with app.change():
        # As in the name of a file that is not UTF-8.
        app.pressed.append("\udcff")
    shown = running.reply()
    assert "Cannot save the data" in shown
    # Dismiss works, as after any other error.
    event = local.LocalEvent(
        call=0,
        text="",
        run=json.loads(shown)["run"],
        number=json.loads(shown)["number"],
    )
    assert "Cannot save" not in running.send(event.model_dump_json())
    with app.change():
        app.pressed.clear()
        app.words.append("one")
    assert "one" in (tmp_path / "data").read_text()


NOTE = """
from typing import override

from dreamland import Button, LocalApp, Page, TextBox


class Note(LocalApp):
    notes: int = 0

    @override
    def page(self) -> Page:
        return Page(
            f"{self.notes} notes",
            TextBox("Note", button="Keep", on_enter=self.keep),
            Button("More", self.more),
        )

    def keep(self, text: str) -> None:
        self.more()

    def more(self) -> None:
        self.notes += 1
"""

SERVE = """
import sys
from pathlib import Path

from dreamland import bundle, local, server, session

folder = Path(sys.argv[1])
sys.path.insert(0, str(folder))
app = local.start(session.find("pytest_note"), folder / "data.json")
port = int(sys.argv[2])
server.for_app(lambda: app, folder / "page", port).serve_forever()
"""


@contextmanager
def apart(folder: Path, port: int) -> Generator[None]:
    """Serve the app in a program of its own, which ends without a warning."""
    command = [sys.executable, "-c", SERVE, str(folder), str(port)]
    program = subprocess.Popen(command)  # ruff: ignore[subprocess-without-shell-equals-true]
    with program:
        try:
            until = time.monotonic() + 10
            while True:
                try:
                    socket.create_connection(("127.0.0.1", port)).close()
                    break
                except ConnectionRefusedError:
                    assert time.monotonic() < until
                    time.sleep(0.05)
            yield
        finally:
            program.kill()


@pytest.fixture
def note(tmp_path: Path) -> tuple[Path, int]:
    """Make an app, and find a free port.

    Returns
    -------
    tuple[Path, int]
        The folder of the app and the port.
    """
    file = tmp_path / "pytest_note.py"
    file.write_text(NOTE)
    (tmp_path / "page").mkdir()
    bundle.build(file, None, tmp_path / "page")
    # Free at ::1 too, where an app also listens.
    with server.for_files(tmp_path, 0) as free:
        return tmp_path, free.server_port


@in_each_browser
def test_reconnect(browser: str, note: tuple[Path, int]) -> None:
    """The page says that Python stopped, and goes on once it is back."""
    folder, port = note

    async def check() -> None:
        async with blank_page(browser) as tab:
            alert = tab.get_by_role("alert")
            more = tab.get_by_role("button", name="More")
            heading = tab.get_by_role("heading")
            box = tab.get_by_role("textbox")
            with apart(folder, port):
                await tab.goto(f"http://localhost:{port}")
                await more.click()
                await expect(heading).to_have_text("1 notes")
                await box.fill("hello")
            await expect(alert).to_contain_text("The app has stopped.")
            buttons = alert.get_by_role("button")
            await expect(buttons).to_have_text(["Copy", "Dismiss"])
            said = await alert.locator("p").first.text_content()
            assert await press_copy(buttons.first) == said
            await alert.get_by_role("button", name="Dismiss").click()
            await expect(alert).to_have_count(0)
            # Nothing is lost, and the click says why it did nothing.
            await tab.get_by_role("button", name="Keep").click()
            await expect(alert).to_contain_text("The app has stopped.")
            await expect(box).to_have_value("hello")
            with apart(folder, port):
                await expect(alert).to_have_count(0)
                await expect(heading).to_have_text("1 notes")
                await expect(box).to_have_value("hello")
                await more.click()
                await expect(heading).to_have_text("2 notes")
            await expect(alert).to_contain_text("The app has stopped.")

    shared.run(check())


@in_each_browser
def test_reconnect_damaged(browser: str, note: tuple[Path, int]) -> None:
    """If Python comes back and cannot read the data, the page says so."""
    folder, port = note

    async def check() -> None:
        async with blank_page(browser) as tab:
            alert = tab.get_by_role("alert")
            with apart(folder, port):
                await tab.goto(f"http://localhost:{port}")
                await expect(tab.get_by_role("heading")).to_be_visible()
            await expect(alert).to_contain_text("The app has stopped.")
            (folder / "data.json").write_text("{")
            with apart(folder, port):
                await expect(alert).to_contain_text("is damaged")

    shared.run(check())


def test_redraw(tmp_path: Path) -> None:
    """A redraw shows the page again, though the data stays the same."""
    app = Words()
    running = local.LocalSession(app, tmp_path / "data")
    running.reply()
    time.sleep(local.PAUSE)
    app.redraw()
    assert running.newer(1, 1) is not None


class Named(LocalApp):
    name: str = "Old"
    changes: int = 0

    @override
    def page(self) -> Page:
        return Page(
            f"{self.name} changed {self.changes}",
            TextBox("Name", text=self.name, on_type=self.rename),
        )

    def rename(self, name: str) -> None:
        self.name = name


@in_each_browser
def test_typed_before_its_event(browser: str, tmp_path: Path) -> None:
    """A drawing between a key and its event leaves the typed text."""
    app = Named()

    async def check() -> None:
        async with open_tab(browser, url) as tab:
            box = tab.get_by_role("textbox", name="Name")
            await expect(box).to_have_value("Old")
            # As if WebKit had not yet sent the event of the typing.
            await box.evaluate("(box) => { box.value = 'Ours'; }")
            with app.change():
                app.changes += 1
            heading = tab.get_by_role("heading", name="Changed 1")
            await expect(heading).to_be_visible()
            await expect(box).to_have_value("Ours")
            await box.dispatch_event("input")
            named = tab.get_by_role("heading", name="Ours changed 1")
            await expect(named).to_be_visible()
            assert app.name == "Ours"

    with serve_app(app, tmp_path) as url:
        shared.run(check())


class Sized(LocalApp):
    width: float = 30
    changes: int = 0

    @override
    def page(self) -> Page:
        return Page(
            f"{self.width:g} changed {self.changes}",
            NumberBox("Width", self.width, on_change=self.resize),
        )

    def resize(self, width: float) -> None:
        self.width = width


@in_each_browser
@pytest.mark.parametrize("name", ["Width", "Text size"])
def test_number_before_its_event(
    browser: str, name: str, tmp_path: Path
) -> None:
    """A drawing between a key and its event leaves the typed number."""
    app = Sized()

    async def check() -> None:
        async with open_tab(browser, url) as tab:
            if name == "Text size":
                await tab.get_by_role("button", name="Light or dark").click()
            box = tab.get_by_role("spinbutton", name=name)
            # As with typing, React does not see the browser's own setter.
            await box.evaluate(
                """(box) => Object.getOwnPropertyDescriptor(
                    HTMLInputElement.prototype, "value",
                ).set.call(box, "15")"""
            )
            with app.change():
                app.changes += 1
            heading = tab.get_by_role("heading", name="changed 1")
            await expect(heading).to_be_visible()
            await expect(box).to_have_value("15")
            await box.dispatch_event("input")
            await box.press("Enter")
            await expect(box).to_have_value("15")
            if name == "Width":
                changed = tab.get_by_role("heading", name="15 changed 1")
                await expect(changed).to_be_visible()
            else:
                stored = "Object.values({...localStorage}).includes('15')"
                assert await tab.evaluate(stored)

    with serve_app(app, tmp_path) as url:
        shared.run(check())
