"""Tests of starting an app."""

import contextlib
import json
import re
from functools import partial
from pathlib import Path
from typing import override

import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from pydantic import PrivateAttr, ValidationError

from dreamland import (
    App,
    Button,
    CropBox,
    NumberBox,
    OpenPictureButton,
    Page,
    Picture,
    Slider,
    TextBox,
    UserError,
    session,
)

ONE = """
from dreamland import App, Page


class {name}(App):
    def page(self):
        return Page("Hello")
"""


@pytest.fixture
def folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.syspath_prepend(tmp_path)
    return tmp_path


def test_start(folder: Path) -> None:
    """The app's page arrives as JSON."""
    (folder / "app_one.py").write_text(ONE.format(name="One"))
    expected = session.Reply(
        page=Page("Hello"), pages={}, messages=(), data="{}", accepted=True
    ).model_dump_json()
    assert session.start("app_one", None).reply() == expected


def test_no_app(folder: Path) -> None:
    """A module without an app is refused, also if it imports App."""
    (folder / "app_none.py").write_text("from dreamland import App")
    with pytest.raises(session.AppError, match="but defines 0"):
        session.start("app_none", None)


def test_two_apps(folder: Path) -> None:
    """A module with two apps is refused."""
    code = ONE.format(name="One") + ONE.format(name="Two")
    (folder / "app_two.py").write_text(code)
    with pytest.raises(session.AppError, match="but defines 2"):
        session.start("app_two", None)


class Echo(App):
    last: str = "nothing"

    @override
    def page(self) -> Page:
        box = TextBox("Say", button="Send", on_enter=self.say)
        return Page(self.last, box)

    def say(self, text: str) -> None:
        if text == "rude":
            raise UserError(text)
        self.last = text


# The app refuses "rude", and Hypothesis may take that text from this file.
@given(st.text().filter(lambda text: text != "rude"))
def test_send(text: str) -> None:
    """A call reaches the app's method, and the reply is the new page."""
    app = Echo()
    echo = session.Session(app)
    echo.reply()
    event = session.Event(call=0, text=text).model_dump_json()
    assert echo.send(event) == echo.reply()
    assert app.last == text


def test_user_error() -> None:
    """An error of the user is shown until it is dismissed."""
    app = Echo()
    echo = session.Session(app)
    before = echo.reply()
    shown = echo.send(session.Event(call=0, text="rude").model_dump_json())
    assert '"accepted":false' in shown
    assert '"text":"rude"' in shown
    assert '"kind":"error"' in shown
    dismiss = re.search(r'"Dismiss","on_press":(\d+)', shown)
    assert dismiss is not None
    event = session.Event(call=int(dismiss[1]), text="")
    assert echo.send(event.model_dump_json()) == before
    assert app.last == "nothing"


def test_error_until_done() -> None:
    """An error goes once the method that gave it does what is asked."""
    app = Echo()
    echo = session.Session(app)
    echo.reply()
    rude = session.Event(call=0, text="rude").model_dump_json()
    assert '"kind":"error"' in echo.send(rude)
    assert '"kind":"error"' in echo.send(rude)
    event = session.Event(call=0, text="kind").model_dump_json()
    assert '"kind":"error"' not in echo.send(event)
    assert app.last == "kind"


def test_show_error() -> None:
    """An app can show an error with buttons of its own."""
    app = Echo()
    app.show(
        "Broken", Button("Copy", partial(app.show, "Copied")), kind="error"
    )
    shown = session.Session(app).reply()
    assert '"text":"Broken"' in shown
    assert '"text":"Copy"' in shown
    assert '"kind":"error"' in shown


def test_load() -> None:
    """Data from another tab replaces the app's own, in the same app."""
    app = Echo(last="old")
    app.show("Hello")
    echo = session.Session(app)
    reply = echo.load('{"last":"new"}')
    assert app.last == "new"
    assert '"title":"new"' in reply
    assert '"Hello"' in reply
    echo.load(None)
    assert app.last == "nothing"
    with pytest.raises(session.DataError, match="damaged"):
        echo.load("{")


@given(st.text())
@example('{"call": 0, "text": ""}')
def test_event_boundary(raw: str) -> None:
    """Any text is an event or raises ValidationError, nothing else."""
    try:
        event = session.Event.model_validate_json(raw)
    except ValidationError:
        return
    assert event.call >= 0


def typed(heard: list[object]) -> session.Session:
    """Show a number box, a crop box and a slider that note what they get.

    Returns
    -------
    session.Session
        The app, with its page made. The number box is call 0, the crop box 1
        and the slider 2.
    """

    # Inside, because a module defines one app.
    class Typed(App):
        @override
        def page(self) -> Page:
            return Page(
                "Typed",
                NumberBox("N", 1, on_change=heard.append),
                CropBox(
                    "C",
                    b"",
                    size=(10, 10),
                    crop=(0, 0, 10, 10),
                    on_change=lambda *edges: heard.append(edges),
                ),
                Slider("S", 1, on_change=heard.append),
            )

    running = session.Session(Typed())
    running.reply()
    return running


@given(call=st.sampled_from([0, 1, 2]), text=st.text())
@example(call=0, text="2.5")
@example(call=1, text="[0, 0, 5, 5]")
def test_typed_boundary(call: int, text: str) -> None:
    """Any text for a box is read or gives a ValueError, nothing else."""
    running = typed([])
    event = session.Event(call=call, text=text).model_dump_json()
    with contextlib.suppress(ValueError):
        running.send(event)


# The property above also passes if a valid text is refused.
@pytest.mark.parametrize(
    ("call", "text", "value"),
    [
        (0, "2.5", 2.5),
        (0, "0", 0),
        (0, "100", 100),
        (1, "[0, 0, 5, 5]", (0, 0, 5, 5)),
        (2, "2.5", 2.5),
    ],
)
def test_typed_value(call: int, text: str, value: object) -> None:
    """A valid text for a box reaches the app as its value."""
    heard: list[object] = []
    typed(heard).send(session.Event(call=call, text=text).model_dump_json())
    assert heard == [value]


@pytest.mark.parametrize("call", [0, 2])
@pytest.mark.parametrize("text", ["nan", "inf", "-inf", "1e999"])
def test_not_finite(call: int, text: str) -> None:
    """A number that is not finite never reaches the app."""
    heard: list[object] = []
    event = session.Event(call=call, text=text).model_dump_json()
    with pytest.raises(ValueError, match="cannot take"):
        typed(heard).send(event)
    assert heard == []


@pytest.mark.parametrize("text", ["-0.5", "100.5"])
def test_outside_limits(text: str) -> None:
    """A number outside the limits of a number box never reaches the app."""
    heard: list[object] = []
    event = session.Event(call=0, text=text).model_dump_json()
    with pytest.raises(ValueError, match="'N' cannot take"):
        typed(heard).send(event)
    assert heard == []


def test_number_error_until_done() -> None:
    """An error of a number box goes once the app takes a number from it."""

    # Inside, because a module defines one app.
    class Even(App):
        last: float = 2

        @override
        def page(self) -> Page:
            return Page("Even", NumberBox("N", self.last, on_change=self.take))

        def take(self, number: float) -> None:
            if number % 2:
                message = "odd"
                raise UserError(message)
            self.last = number

    app = Even()
    running = session.Session(app)
    running.reply()
    odd = session.Event(call=0, text="3").model_dump_json()
    assert '"kind":"error"' in running.send(odd)
    even = 4
    event = session.Event(call=0, text=str(even)).model_dump_json()
    assert '"kind":"error"' not in running.send(event)
    assert app.last == even


@pytest.fixture(scope="module")
def echo_module() -> str:
    return Echo.__module__


@given(saved=st.text())
@example(saved='{"last": "hello"}')
def test_saved_boundary(echo_module: str, saved: str) -> None:
    """Any saved text is read or raises DataError, nothing else."""
    try:
        echo = session.start(echo_module, saved)
    except session.DataError:
        return
    assert "data" in echo.reply()


@given(last=st.text())
def test_saved_round_trip(echo_module: str, last: str) -> None:
    """An app that starts with its saved data is as it was."""
    saved = Echo(last=last).model_dump_json()
    reply = session.start(echo_module, saved).reply()
    assert reply == session.Session(Echo(last=last)).reply()


def shown(reply: str) -> str:
    """Find the key of the picture on the page of a reply.

    Returns
    -------
    str
        The key.
    """
    page = json.loads(reply)["page"]
    key = page["parts"][1]["file"]["held"]
    assert isinstance(key, str)
    return key


@given(st.binary())
def test_picked_file(content: bytes) -> None:
    """A picked file's bytes reach the app, and the page asks for them."""

    # Inside, because a module defines one app.
    class Keeper(App):
        last: str = ""
        _content: bytes = PrivateAttr(default=b"")

        @override
        def page(self) -> Page:
            picture = Picture("Kept", self._content)
            return Page("Keeper", OpenPictureButton("Open", self.take), picture)

        def take(self, name: str, content: bytes) -> None:
            self.last, self._content = name, content

    keeper = session.Session(Keeper())
    keeper.reply()
    event = session.Event(call=0, text="a.png").model_dump_json()
    # A web page gives a view of memory.
    reply = keeper.send(event, memoryview(content))
    assert keeper.held(shown(reply)) == content
    # The bytes are not in the saved data.
    assert json.loads(reply)["data"] == '{"last":"a.png"}'
    # Unchanged bytes keep their key, so the page does not get them again.
    assert shown(keeper.reply()) == shown(reply)
    with pytest.raises(KeyError):
        keeper.held("other")


FRAIL = """
from dreamland import App, Button, Page


class Frail(App):
    broken: bool = False

    def page(self):
        if self.broken:
            raise LookupError
        return Page("Hello", Button("Go", self.break_it))

    def break_it(self):
        self.broken = True
"""


def test_press_after_mistake(folder: Path) -> None:
    """A page that could not be made leaves nothing to press."""
    (folder / "app_frail.py").write_text(FRAIL)
    running = session.start("app_frail", None)
    running.reply()
    press = session.Event(call=0, text="").model_dump_json()
    with pytest.raises(LookupError):
        running.send(press)
    with pytest.raises(session.CallError):
        running.send(press)
