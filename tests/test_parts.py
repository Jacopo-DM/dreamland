"""Tests of the parts of a page."""

import pytest

import dreamland
from dreamland import (
    Branch,
    Button,
    Checkbox,
    List,
    Page,
    Picture,
    SaveButton,
    TextBox,
)
from dreamland.parts import Drawing
from dreamland.parts.base import Line


def test_calls() -> None:
    """Each function in a page gets its own number."""
    heard: list[str] = []
    page = Page(
        "Two boxes",
        TextBox("One", button="Send", on_enter=lambda _: None),
        List([
            Checkbox("Tick", checked=False, on_change=lambda _: heard.clear())
        ]),
        TextBox("Two", button="Send", on_enter=heard.append),
    )
    drawing = Drawing()
    json = page.model_dump_json(context=drawing)
    assert '"on_enter":0' in json
    assert '"on_press":1' in json
    assert '"on_enter":2' in json
    calls = drawing.calls
    calls[2]("no", b"")
    calls[1]("", b"")
    calls[2]("hello", b"")
    assert heard == ["hello"]


@pytest.mark.parametrize("checked", [True, False])
def test_checkbox(*, checked: bool) -> None:
    """A checkbox says its new value, the opposite of what it showed."""
    heard: list[bool] = []
    drawing = Drawing()
    box = Checkbox("Tick", checked=checked, on_change=heard.append)
    box.model_dump_json(context=drawing)
    (call,) = drawing.calls
    call("", b"")
    # A second press before the page has changed asks for the same.
    call("", b"")
    assert heard == [not checked, not checked]


def test_list_ids() -> None:
    """The rows of a list have ids if the app gives them."""
    button = Button("Press", lambda: None)
    plain, named = List([button]), List({"a": (button, button), "b": (button,)})
    assert plain.ids is None
    assert named.ids == ("a", "b")
    assert named.rows == ((button, button), (button,))
    assert List({"a": button}).rows == plain.rows


def test_none_rows() -> None:
    """A row that is None, or a part in a row that is None, is left out."""
    button = Button("Press", lambda: None)
    page = Page("Rows", None, button, (button, None), (None, None))
    assert page.parts == (button, Line((button,)))
    shown = List({"a": button, "b": None, "c": (None, button)})
    assert shown.ids == ("a", "c")
    assert shown.rows == ((button,), (button,))
    assert List([None, button]).rows == ((button,),)
    branch = Branch("Tasks", None, (button, None), done=0, total=1)
    assert branch.rows == (Line((button,)),)


def test_kinds_exported() -> None:
    """An app can name an icon and the kinds of a text, a status and a panel."""

    def warn(
        icon: dreamland.Icon,
        text: dreamland.TextKind,
        status: dreamland.StatusKind,
        panel: dreamland.PanelKind,
    ) -> dreamland.Panel:
        return dreamland.Panel(
            "Check",
            dreamland.Text("Disk full", kind=text),
            dreamland.Status("late", kind=status),
            dreamland.Number("Waiting", "3", icon=icon),
            kind=panel,
        )

    found = warn("clock", "error", "warning", "warning")
    assert found.kind == "warning"


def test_empty() -> None:
    """A section or panel without parts shows its text for that, quietly."""
    nothing = dreamland.Section("Chats", None, empty="No chat yet.")
    assert nothing.parts == (dreamland.Text("No chat yet.", kind="quiet"),)
    full = dreamland.Panel("Chats", dreamland.quiet("one"), empty="No chat.")
    assert full.parts == (dreamland.Text("one", kind="quiet"),)
    assert dreamland.Panel("Chats").parts == ()


def test_empty_rows_left_out() -> None:
    """A row whose parts are all None counts as nothing."""
    card = dreamland.Section("Chats", (None, None), None, empty="No chat.")
    assert card.parts == (dreamland.quiet("No chat."),)
    assert dreamland.Panel("Chats", empty="No chat.").parts == (
        dreamland.quiet("No chat."),
    )


def test_marks() -> None:
    """A link and a list of bullets can carry a tick or a cross."""
    assert dreamland.Link("Done", mark="good").mark == "good"
    assert dreamland.Link("Open").mark is None
    assert dreamland.Bullets("slow", mark="error").mark == "error"
    assert dreamland.Bullets("plain").mark is None


def test_copyable() -> None:
    """An error can carry a button that copies it."""
    pair = dreamland.copyable("Disk full")
    assert pair == (
        dreamland.Text("Disk full", kind="error"),
        dreamland.CopyButton("Copy", "Disk full"),
    )
    card = dreamland.Section("Download", pair)
    assert card.parts == (Line(pair),)
    warning, _ = dreamland.copyable("Slow", kind="warning")
    assert warning == dreamland.Text("Slow", kind="warning")
    with pytest.raises(ValueError, match="cannot be empty"):
        dreamland.copyable("")


def test_same_bytes() -> None:
    """A picture that can also be saved has one key."""
    photo = b"\x89PNG"
    drawing = Drawing()
    Page(
        "Photo", Picture("Photo", photo), SaveButton("Save", "a.png", photo)
    ).model_dump_json(context=drawing)
    assert list(drawing.files) == [photo]
