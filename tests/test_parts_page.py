"""Tests of docs/parts.md, and of the two examples that it shows."""

from pathlib import Path

import pytest
from parts_page import BOOK, GALLERY, INSIDE, PICTURES, REPO, groups, write

import dreamland
from dreamland import Part, Search, session

pytestmark = pytest.mark.usefixtures("find_examples")


@pytest.fixture
def find_examples(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(GALLERY.parent)


def test_all() -> None:
    """The page has each part once."""
    shown = [each.part for examples in groups().values() for each in examples]
    parts = {
        name
        for name in dreamland.__all__
        if isinstance(part := getattr(dreamland, name), type)
        and issubclass(part, Part)
        and part is not Part
    }
    assert sorted([*shown, *INSIDE]) == sorted(parts)


def test_current(tmp_path: Path) -> None:
    """The page in docs/ is the one that the examples make."""
    write(tmp_path)
    docs = REPO / "docs"
    made = (tmp_path / "parts.md").read_text()
    assert made == (docs / "parts.md").read_text()
    names = {path.name for path in (tmp_path / PICTURES).iterdir()}
    assert names == {path.name for path in (docs / PICTURES).iterdir()}


def test_gallery() -> None:
    """The user can choose each book that the gallery's search finds."""
    app = session.find(GALLERY.stem)()
    started = session.Session(app)
    vars(app)["over"] = "search"
    search = app.page().over
    assert isinstance(search, Search)
    for book, _ in search.options:
        search.on_choose(book)
        started.reply()
        assert app.page().over is None


def test_book() -> None:
    """The user can read the example's book to its end."""
    started = session.start(BOOK.stem, None)
    reply = started.reply()
    while '"enabled":true' in reply:
        reply = started.send('{"call": 0, "text": ""}')
    assert '"done":8.0,"total":8' in reply
