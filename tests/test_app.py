"""Tests of what an app inherits."""

from typing import ClassVar, override

import pytest

from dreamland import App, Button, CopyButton, LocalApp, Page, Record


class Empty(App):
    @override
    def page(self) -> Page:
        return Page("Empty")


def test_record() -> None:
    """Two records with the same content differ."""
    assert Record() != Record()


@pytest.mark.parametrize(("press", "expected"), [(0, ["undone"]), (1, [])])
def test_show(press: int, expected: list[str]) -> None:
    """Each button of a message also takes the message away."""
    app = Empty()
    done: list[str] = []
    app.show("Deleted", Button("Undo", lambda: done.append("undone")))
    message = app.message
    assert message is not None
    button = message.buttons[press]
    assert isinstance(button, Button)
    button.on_press()
    assert done == expected
    assert app.message is None
    assert app.page().title == "Empty"


def test_show_copy() -> None:
    """A copy button stays as it is, before the button that dismisses."""
    app = Empty()
    copy = CopyButton("Copy error", "Traceback")
    app.show("It broke", copy, kind="error")
    message = app.message
    assert message is not None
    assert message.buttons[0] is copy
    assert [each.text for each in message.buttons] == ["Copy error", "Dismiss"]


def _define(base: type[App], name: str) -> type:
    return type(
        "Notes",
        (base,),
        {"__module__": __name__, "__annotations__": {name: str}, name: "hello"},
    )


# pydantic itself only warns about the fields.
@pytest.mark.filterwarnings("ignore:Field name:UserWarning")
@pytest.mark.parametrize(
    ("base", "name"),
    [
        (App, "message"),
        (App, "page"),
        (App, "_message"),
        (App, "_dismiss"),
        (LocalApp, "show"),
        (LocalApp, "change"),
        (LocalApp, "more_files"),
        (LocalApp, "_host"),
        (Empty, "message"),
    ],
)
def test_taken_name(base: type[App], name: str) -> None:
    """An app cannot keep something under a name that dreamland uses."""
    with pytest.raises(TypeError, match=f"^Notes cannot .* `{name}`"):
        _define(base, name)


@pytest.mark.parametrize("name", ["message", "_message", "show", "change"])
@pytest.mark.parametrize(
    ("kind", "value"), [(ClassVar[str], "hello"), (None, lambda _: None)]
)
def test_taken_by_class(name: str, kind: object, value: object) -> None:
    """Neither a class variable nor a method has such a name."""
    space = {"__module__": __name__, name: value}
    if kind is not None:
        space["__annotations__"] = {name: kind}
    with pytest.raises(TypeError, match=f"^Notes cannot .* `{name}`"):
        type("Notes", (LocalApp,), space)


@pytest.mark.parametrize(
    ("base", "name"),
    [
        (LocalApp, "tab"),
        (LocalApp, "lock"),
        (LocalApp, "attach"),
        (App, "change"),
        (App, "_secret"),
    ],
)
def test_free_name(base: type[App], name: str) -> None:
    """An app may use each other name."""
    assert not hasattr(base, name)
    app = _define(base, name)
    # A class that inherits it has the same names.
    type("Inherited", (app,), {"__module__": __name__})


def test_show_error_copies() -> None:
    """An error without a copy button gets one that copies its text."""
    app = Empty()
    app.show("It broke", kind="error")
    message = app.message
    assert message is not None
    copy = message.buttons[0]
    assert isinstance(copy, CopyButton)
    assert copy.copies == "It broke"
    assert [each.text for each in message.buttons] == ["Copy", "Dismiss"]


def test_show_warning_has_no_copy() -> None:
    """Only an error gets the copy button by itself."""
    app = Empty()
    app.show("Look", kind="warning")
    message = app.message
    assert message is not None
    assert [each.text for each in message.buttons] == ["Dismiss"]
