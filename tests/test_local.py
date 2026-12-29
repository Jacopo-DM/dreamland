"""Tests of apps whose Python runs on the computer."""

import http.client
import json
import re
import socket
import stat
import time
from collections.abc import Generator, Mapping
from contextlib import ExitStack, contextmanager
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from typing import ClassVar, override

import pytest
from browsers import POLL, blank_page, in_each_browser, serve_app, shared
from hypothesis import example, given
from hypothesis import strategies as st
from playwright.async_api import expect
from pydantic import PrivateAttr, ValidationError
from test_frame import counter_app

from dreamland import (
    LocalApp,
    OpenPictureButton,
    Page,
    Picture,
    TextBox,
    bundle,
    local,
    server,
    session,
)

WORDS = """
import subprocess
import sys


def shout(word: str) -> str:
    code = "import sys; print(sys.argv[1].upper())"
    command = [sys.executable, "-c", code, word]
    return subprocess.check_output(command, text=True).strip()
"""

APP = """
from typing import ClassVar, override

from pytest_words import shout

from dreamland import Button, List, LocalApp, Page, TextBox, UserError


class Shouts(LocalApp):
    words: list[str] = []

    @override
    def page(self) -> Page:
        return Page(
            f"{len(self.words)} words",
            TextBox("Word", button="Shout", on_enter=self.add),
            List(Button(word, self.clear) for word in self.words),
        )

    def add(self, word: str) -> None:
        if not word:
            raise UserError("Type a word first.")
        self.words.append(shout(word))

    def clear(self) -> None:
        self.words.clear()
"""


@pytest.fixture
def app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.syspath_prepend(tmp_path)
    (tmp_path / "pytest_words.py").write_text(WORDS)
    file = tmp_path / "pytest_shouts.py"
    file.write_text(APP)
    return file


@contextmanager
def serve(file: Path) -> Generator[int]:
    # The data is next to the app, in a temporary folder.
    with TemporaryDirectory() as name:
        folder = Path(name)
        bundle.build(file, None, folder)
        app = session.find(file.stem)
        assert issubclass(app, LocalApp)
        begin = partial(local.start, app, file.parent / "data" / "data.json")
        with server.for_app(begin, folder, 0) as web:
            Thread(target=web.serve_forever, args=(POLL,)).start()
            try:
                yield web.server_port
            finally:
                web.shutdown()


@in_each_browser
def test_click(browser: str, app: Path) -> None:
    """What the user does reaches Python, which can start another program."""

    async def check(port: int) -> None:
        async with blank_page(browser) as page:
            await page.goto(f"http://localhost:{port}")
            box = page.get_by_role("textbox", name="Word")
            await box.fill("hello")
            await box.press("Enter")
            # The box is free at once, also while Python is busy.
            await page.keyboard.type("there")
            await expect(page.locator("li")).to_have_text(["HELLO"])
            await expect(box).to_have_value("there")
            await page.get_by_role("button", name="Shout").click()
            await expect(page.locator("li")).to_have_text(["HELLO", "THERE"])
            await expect(box).to_have_value("")
            await expect(box).to_be_focused()
            await page.reload()
            heading = page.get_by_role("heading", name="2 words")
            await expect(heading).to_be_visible()
            await page.get_by_role("button", name="HELLO").click()
            await expect(page.locator("li")).to_have_count(0)

    with serve(app) as port:
        shared.run(check(port))


@in_each_browser
def test_refused_click(browser: str, app: Path) -> None:
    """An error of the user is shown, and the text box keeps its text."""

    async def check(port: int) -> None:
        async with blank_page(browser) as page:
            await page.goto(f"http://localhost:{port}")
            await page.get_by_role("button", name="Shout").click()
            alert = page.get_by_role("alert")
            await expect(alert).to_contain_text("Type a word first.")
            await alert.get_by_role("button", name="Dismiss").click()
            await expect(alert).to_have_count(0)

    with serve(app) as port:
        shared.run(check(port))


@in_each_browser
def test_quick_clicks(browser: str, app: Path) -> None:
    """Clicks in quick succession all arrive, in order."""

    async def check(port: int) -> None:
        async with blank_page(browser) as page:
            await page.goto(f"http://localhost:{port}")
            await page.get_by_role("textbox").evaluate("""box => {
                for (const word of "abcde") {
                    box.value = word;
                    box.form.requestSubmit();
                }
            }""")
            await expect(page.locator("li")).to_have_text(list("ABCDE"))

    with serve(app) as port:
        shared.run(check(port))


@in_each_browser
def test_frame_click(
    browser: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A frame and the app exchange texts as when Python is in the page."""
    monkeypatch.syspath_prepend(tmp_path)
    file = counter_app(tmp_path)
    file.write_text(file.read_text().replace("App", "LocalApp"))

    async def check(port: int) -> None:
        async with blank_page(browser) as page:
            await page.goto(f"http://localhost:{port}")
            out = page.frame_locator("iframe").locator("#out")
            heard = "hello <b>there</b>"
            await expect(out).to_have_text(f"loads 1, messages 1: {heard}")
            # The last word is refused, so the frame gets Python's word.
            await out.evaluate("""() => {
                for (const word of ["one", "two", "rude"])
                    parent.postMessage(word);
            }""")
            heard += "|true|true|false|two"
            await expect(out).to_have_text(f"loads 1, messages 5: {heard}")
            # A change that the frame did not ask for does not undo what it
            # did ask for.
            await page.evaluate("""() => {
                document.querySelectorAll("button").forEach(button => {
                    if (button.textContent === "Reset") button.click();
                });
                frames[0].eval("parent.postMessage('three')");
            }""")
            heard += "|true|three"
            await expect(out).to_have_text(f"loads 1, messages 7: {heard}")

    with serve(file) as port:
        shared.run(check(port))


def status(
    port: int, method: str, path: str, headers: dict[str, str], body: str = ""
) -> int:
    connection = http.client.HTTPConnection("127.0.0.1", port)
    try:
        connection.putrequest(method, path, skip_host=True)
        for name, value in headers.items():
            connection.putheader(name, value)
        connection.endheaders(body.encode())
        return connection.getresponse().status
    finally:
        connection.close()


def fetch(port: int, path: str) -> str:
    connection = http.client.HTTPConnection("127.0.0.1", port)
    try:
        connection.request("POST", path, "")
        return connection.getresponse().read().decode()
    finally:
        connection.close()


OK, BAD, FORBIDDEN, MISSING, LENGTH, BROKEN = 200, 400, 403, 404, 411, 500


def test_other_website(app: Path) -> None:
    """Requests that another website makes are refused."""
    with serve(app) as port:
        host = {"Host": f"localhost:{port}"}
        own = {"Origin": f"http://localhost:{port}", "Content-Length": "0"}
        # Through `ssh -L`, the port is another one.
        moved = {"Host": "localhost:9", "Origin": "http://localhost:9"}
        assert status(port, "GET", "/", host) == OK
        assert status(port, "GET", "/", {"Host": f"127.0.0.1:{port}"}) == OK
        assert status(port, "POST", "/reply", host | own) == OK
        assert status(port, "POST", "/reply", own | moved) == OK

        # A website's own name can lead to this computer.
        assert status(port, "GET", "/", {"Host": "a.com"}) == FORBIDDEN
        assert status(port, "GET", "/", {}) == FORBIDDEN
        for origin in ("http://a.com", "http://localhost:9", "null"):
            foreign = host | own | {"Origin": origin}
            assert status(port, "POST", "/reply", foreign) == FORBIDDEN
        # A browser sends no Origin for a script or an image.
        for site in ("cross-site", "same-site"):
            image = host | {"Sec-Fetch-Site": site, "Sec-Fetch-Mode": "no-cors"}
            assert status(port, "GET", "/", image) == FORBIDDEN
            link = image | {"Sec-Fetch-Mode": "navigate"}
            assert status(port, "GET", "/", link) == OK


def test_other_website_files(tmp_path: Path) -> None:
    """They are refused too if the app's Python runs in the page."""
    (tmp_path / "index.html").touch()
    with server.for_files(tmp_path, 0) as web:
        thread = Thread(target=web.serve_forever, args=(POLL,))
        thread.start()
        port = web.server_port
        host = {"Host": f"localhost:{port}"}
        foreign = host | {"Origin": "http://a.com"}
        try:
            assert status(port, "GET", "/", host) == OK
            assert status(port, "GET", "/", {"Host": "a.com"}) == FORBIDDEN
            assert status(port, "GET", "/", foreign) == FORBIDDEN
            connection = http.client.HTTPConnection("localhost", port)
            connection.request("GET", "/")
            headers = connection.getresponse().headers
            connection.close()
            policy = headers["Content-Security-Policy"]
            assert policy == "frame-ancestors 'self'"
        finally:
            web.shutdown()
            thread.join()


@pytest.mark.parametrize("address", ["127.0.0.1", "::1"])
def test_many_connections(address: str, tmp_path: Path) -> None:
    """Connections that come before the server can take them are kept."""
    (tmp_path / "index.html").touch()
    with server.for_files(tmp_path, 0) as web, ExitStack() as stack:
        port = web.server_port
        waiting: list[http.client.HTTPConnection] = []
        for _ in range(20):
            tab = http.client.HTTPConnection(address, port, timeout=5)
            stack.callback(tab.close)
            tab.request("GET", "/", headers={"Host": f"localhost:{port}"})
            waiting.append(tab)
        thread = Thread(target=web.serve_forever, args=(POLL,))
        thread.start()
        try:
            assert [tab.getresponse().status for tab in waiting] == [OK] * 20
        finally:
            web.shutdown()
            thread.join()


@in_each_browser
def test_website_frame(browser: str, app: Path) -> None:
    """Another website cannot show the app in a frame."""

    async def check(port: int) -> None:
        async with blank_page(browser) as page:
            url = f"http://localhost:{port}/"
            response = await page.goto(url)
            assert response is not None
            policy = response.headers["content-security-policy"]
            assert policy == "frame-ancestors 'self'"

    with serve(app) as port:
        shared.run(check(port))


def test_website_nonsense(app: Path) -> None:
    """A request that the page would not make is refused."""
    with serve(app) as port:
        host = {"Host": "localhost"}

        def send(reply: str, call: int, text: str) -> int:
            return post("/send", event(reply, call, text))

        def post(path: str, body: str) -> int:
            length = {"Content-Length": str(len(body))}
            return status(port, "POST", path, host | length, body)

        page = fetch(port, "/reply")
        assert send(page, 0, "a") == OK
        assert send(page, 9, "") == BAD
        assert post("/send", "{") == BAD
        assert post("/send", '{"call": 0, "text": "a"}') == BAD
        assert post("/other", "") == MISSING
        for wrong in ({}, {"Content-Length": "-1"}, {"Content-Length": "x"}):
            assert status(port, "POST", "/reply", host | wrong) == LENGTH
        with socket.create_connection(("127.0.0.1", port)) as raw:
            raw.sendall(b"GET / nonsense\r\n\r\n")
            assert b"400" in raw.makefile("rb").read()


class Word(LocalApp):
    word: str = ""

    @override
    def page(self) -> Page:
        box = TextBox("Word", button="Keep", on_enter=self.keep)
        return Page(f"Word {self.word}", box)

    def keep(self, word: str) -> None:
        self.word = word


def event(reply: str, call: int, text: str) -> str:
    """Make an event on the page of a reply.

    Returns
    -------
    str
        A LocalEvent as JSON.
    """
    shown = json.loads(reply)
    return local.LocalEvent(
        call=call, text=text, run=shown["run"], number=shown["number"]
    ).model_dump_json()


def keep(running: local.LocalSession | session.DataError, word: str) -> str:
    assert isinstance(running, local.LocalSession)
    return running.send(event(running.reply(), 0, word))


@pytest.mark.parametrize("drawn", [True, False])
def test_missed_change(tmp_path: Path, *, drawn: bool) -> None:
    """A tab can ask for a change that came just before its own."""
    app = Word()
    running = local.LocalSession(app, tmp_path / "data")
    first = running.reply()
    shown = local.LocalEvent.model_validate_json(event(first, 0, "mine"))

    def send(seen: int | None) -> list[str]:
        sent = shown.model_copy(update={"seen": seen}).model_dump_json()
        replies = running.send(sent).split("\n")
        return [json.loads(reply)["page"]["title"] for reply in replies]

    assert send(shown.number) == ["Word mine"]
    with app.change():
        app.word = "theirs"
    if drawn:
        running.reply()
    assert send(shown.number) == ["Word theirs", "Word mine"]
    with app.change():
        app.word = "theirs"
    assert send(None) == ["Word mine"]


@given(word=st.text(st.characters(exclude_categories=["Cs"])))
def test_saved_again(word: str) -> None:
    """An app finds its data again, in the file that the caller picks."""
    with TemporaryDirectory() as name:
        mine, other = Path(name) / "new" / "mine", Path(name) / "other"
        keep(local.start(Word, mine), word)
        again = local.start(Word, mine)
        assert isinstance(again, local.LocalSession)
        # The app's title is the word.
        assert json.loads(again.reply())["page"]["title"] == f"Word {word}"
        assert not other.exists()


def test_saved_private(tmp_path: Path) -> None:
    """Only the user can read the file, whoever could read an older one."""
    file, left = tmp_path / "data", tmp_path / "data.new"
    for old in (file, left):
        old.touch()
        old.chmod(0o644)
    file.write_text('{"word":"old"}')
    keep(local.start(Word, file), "new")
    assert file.read_text() == '{"word":"new"}'
    assert stat.filemode(file.stat().st_mode) == "-rw-------"
    assert not left.exists()


def test_saved_unreadable(tmp_path: Path) -> None:
    """A file that cannot be opened is not taken for a missing one."""
    assert isinstance(local.start(Word, tmp_path), session.DataError)


def test_saved_only_changes(tmp_path: Path) -> None:
    """Without a change, the file is not written."""
    file = tmp_path / "data"
    keep(local.start(Word, file), "")
    assert not file.exists()


def test_unsaved(tmp_path: Path) -> None:
    """A file that cannot be saved gives an error, until the next change."""
    folder = tmp_path / "folder"
    running = local.start(Word, folder / "data")
    folder.touch()
    shown = keep(running, "one")
    assert "Cannot save the data" in shown
    dismiss = re.search(r'"Dismiss","on_press":(\d+)', shown)
    assert dismiss is not None
    assert isinstance(running, local.LocalSession)
    press = event(shown, int(dismiss[1]), "")
    assert "Cannot save" not in running.send(press)
    assert "Cannot save" in keep(running, "two")
    folder.unlink()
    keep(running, "three")
    assert (folder / "data").read_text() == '{"word":"three"}'


@given(raw=st.binary())
@example(raw=b'{"call": 0, "text": "", "run": "", "number": 1}')
def test_event_boundary(raw: bytes) -> None:
    """Any bytes are an event or raise ValidationError, nothing else."""
    try:
        sent = local.LocalEvent.model_validate_json(raw)
    except ValidationError:
        return
    assert sent.number >= 0


@given(
    st.builds(
        local.LocalEvent,
        call=st.integers(min_value=0),
        text=st.text(st.characters(exclude_categories=["Cs"])),
        run=st.text(st.characters(exclude_categories=["Cs"])),
        number=st.integers(min_value=0),
        seen=st.none() | st.integers(min_value=0),
    )
)
def test_event_round_trip(sent: local.LocalEvent) -> None:
    """An event is the same after the way through JSON."""
    again = local.LocalEvent.model_validate_json(sent.model_dump_json())
    assert again == sent


@given(raw=st.binary())
@example(raw=b'{"word": "a"}')
def test_saved_boundary(raw: bytes) -> None:
    """Any file is read or gives a DataError, and is left as it is."""
    with TemporaryDirectory() as name:
        file = Path(name) / "data"
        file.write_bytes(raw)
        running = local.start(Word, file)
        if isinstance(running, session.DataError):
            assert str(file) in str(running)
        assert file.read_bytes() == raw


@in_each_browser
@pytest.mark.parametrize("raw", [b'{"word', b"\xff"], ids=["half", "bytes"])
def test_damaged_saved_data(browser: str, raw: bytes, app: Path) -> None:
    """Data that the app cannot read gives an error and is left alone."""
    file = app.parent / "data" / "data.json"
    file.parent.mkdir()
    file.write_bytes(raw)

    async def check(port: int) -> None:
        async with blank_page(browser) as page:
            await page.goto(f"http://localhost:{port}")
            alert = page.get_by_role("alert")
            await expect(alert).to_contain_text("The saved data")
            await expect(page.get_by_role("textbox")).to_have_count(0)

    with serve(app) as port:
        shared.run(check(port))
        host = {"Host": "localhost"}
        assert status(port, "GET", "/pages", host) == BROKEN
    assert file.read_bytes() == raw


@in_each_browser
def test_saved_restart(browser: str, app: Path) -> None:
    """What the user did is still there after the app starts again."""

    async def check(port: int, word: str, *words: str) -> None:
        async with blank_page(browser) as page:
            await page.goto(f"http://localhost:{port}")
            await page.get_by_role("textbox").fill(word)
            await page.get_by_role("button", name="Shout").click()
            await expect(page.locator("li")).to_have_text(words)

    with serve(app) as port:
        shared.run(check(port, "one", "ONE"))
    with serve(app) as port:
        shared.run(check(port, "two", "ONE", "TWO"))


class Holder(LocalApp):
    _content: bytes = PrivateAttr(default=b"first")

    @override
    def page(self) -> Page:
        button = OpenPictureButton("Open", self.take)
        return Page("Holder", button, Picture("Held", self._content))

    def take(self, name: str, content: bytes) -> None:
        self._content = name.encode() + content


def test_held_bytes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A picked file and the bytes of a page go over the web server."""
    monkeypatch.setattr(local, "HELD", 0)
    # Also line breaks, which end the event before them.
    content = b"\n{}\r\n" + bytes(range(256))
    with serve_app(Holder(), tmp_path) as url:
        port = int(url.rstrip("/").rpartition(":")[2])

        def request(method: str, path: str, body: bytes) -> tuple[int, bytes]:
            connection = http.client.HTTPConnection("127.0.0.1", port)
            try:
                connection.request(method, path, body)
                response = connection.getresponse()
                if response.status == OK:
                    # Or the browser may keep private pictures on the disk.
                    kept = response.headers.get_all("Cache-Control", [])
                    assert "no-store" in kept
                return response.status, response.read()
            finally:
                connection.close()

        def key(reply: bytes) -> str:
            page = json.loads(reply)["page"]
            found = page["parts"][1]["file"]["held"]
            return f"/held/{found}"

        first = request("POST", "/reply", b"")[1]
        sent = event(first.decode(), 0, "a").encode() + b"\n" + content
        status_, second = request("POST", "/send", sent)
        assert status_ == OK
        assert request("GET", key(second), b"") == (OK, b"a" + content)
        # A tab may still ask for what the page before showed.
        assert request("GET", key(first), b"") == (OK, b"first")
        assert request("POST", "/reply", b"")[0] == OK
        assert request("GET", key(first), b"")[0] == MISSING
        assert request("GET", "/held/none", b"")[0] == MISSING


def test_find(tmp_path: Path) -> None:
    """The app reads the size of its own files only."""

    class Other(Holder):
        more_files: ClassVar[Mapping[str, Path]] = {"b.png": tmp_path / "b"}

    running = local.LocalSession(Other(), None)
    # Nothing serves its files yet.
    assert running.find("a.png") is None
    running.folder = tmp_path / "files"
    assert running.find("in/a.png") == tmp_path / "files" / "in" / "a.png"
    assert running.find("b.png") == tmp_path / "b"
    for outside in ("../a.png", "in/../../a.png", "/a.png"):
        assert running.find(outside) is None


def test_held_while_it_changes(monkeypatch: pytest.MonkeyPatch) -> None:
    """A tab that is some quick changes behind still gets its bytes."""

    def key(reply: str) -> str:
        found = json.loads(reply)["page"]["parts"][1]["file"]["held"]
        assert isinstance(found, str)
        return found

    app = Holder()
    running = local.LocalSession(app, None)
    first = key(running.reply())
    for number in range(5):
        app.take(str(number), b"")
        running.reply()
    assert running.held(first) == b"first"
    # Later, only the last two pages count.
    monkeypatch.setattr(local, "monotonic", lambda: time.monotonic() + 60)
    app.take("later", b"")
    running.reply()
    with pytest.raises(KeyError):
        running.held(first)
    assert running.held(key(running.reply())) == b"later"
