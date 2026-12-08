"""Tests of what an app inherits."""

from typing import override

import pytest

from dreamland import App, Button, Page, Record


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
    message.buttons[press].on_press()
    assert done == expected
    assert app.message is None
    assert app.page().title == "Empty"
