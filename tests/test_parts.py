"""Tests of the parts of a page."""

from typing import TYPE_CHECKING

from dreamland import Button, Checkbox, List, Page, TextBox

if TYPE_CHECKING:
    from dreamland.parts import Calls


def test_calls() -> None:
    """Each function in a page gets its own number."""
    heard: list[str] = []
    page = Page(
        "Two boxes",
        TextBox("One", button="Send", on_enter=lambda _: None),
        List([Checkbox("Tick", checked=False, on_press=heard.clear)]),
        TextBox("Two", button="Send", on_enter=heard.append),
    )
    calls: Calls = []
    json = page.model_dump_json(context=calls)
    assert '"on_enter":0' in json
    assert '"on_press":1' in json
    assert '"on_enter":2' in json
    calls[2]("no")
    calls[1]("")
    calls[2]("hello")
    assert heard == ["hello"]


def test_list_ids() -> None:
    """The rows of a list have ids if the app gives them."""
    button = Button("Press", lambda: None)
    plain, named = List([button]), List({"a": (button, button), "b": (button,)})
    assert plain.ids is None
    assert named.ids == ("a", "b")
    assert named.rows == ((button, button), (button,))
    assert List({"a": button}).rows == plain.rows
