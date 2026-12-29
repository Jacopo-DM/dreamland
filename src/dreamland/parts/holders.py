"""The parts that hold other parts."""

from collections.abc import Callable, Iterable, Mapping
from typing import Literal

from pydantic import SerializeAsAny

from dreamland.parts.base import OnText, Part, Row, lines, row_parts
from dreamland.parts.buttons import CopyButton, Icon
from dreamland.parts.texts import Text, TextKind, quiet


def copyable(text: str, *, kind: TextKind = "error") -> tuple[Text, CopyButton]:
    """Give a text and a button beside it that copies the text.

    The user can paste an error into a report without typing it out. The two
    are a row of their own, as in `Section("Download", copyable(error))`, or
    go into a longer row, as in `(status, *copyable(error))`.

    Parameters
    ----------
    text : str
        What it says, and what the button copies.
    kind : TextKind
        The kind of the text, "error" unless the app says otherwise.

    Returns
    -------
    tuple[Text, CopyButton]
        The text, then a button "Copy".

    Raises
    ------
    ValueError
        If the text is empty, because the button would copy nothing.
    """
    if not text:
        message = "A copyable text cannot be empty."
        raise ValueError(message)
    return Text(text, kind=kind), CopyButton("Copy", text)


def or_empty(parts: tuple[Part, ...], empty: str | None) -> tuple[Part, ...]:
    """Give the parts, or a quiet text in their place if there are none.

    Parameters
    ----------
    parts : tuple[Part, ...]
        The parts.
    empty : str | None
        What to say if there are none. Without it, nothing.

    Returns
    -------
    tuple[Part, ...]
        The parts, or the text.
    """
    if parts or empty is None:
        return parts
    return (quiet(empty),)


class Post(Part):
    """What somebody wrote, such as one message of a chat."""

    part: Literal["post"] = "post"
    name: str
    time: str
    parts: tuple[SerializeAsAny[Part], ...]

    def __init__(self, name: str, *rows: Row, time: str = "") -> None:
        super().__init__(name=name, time=time, parts=lines(rows))


class Empty(Part):
    """What stands in the place of things that are not there yet."""

    part: Literal["empty"] = "empty"
    title: str
    parts: tuple[SerializeAsAny[Part], ...]

    def __init__(self, title: str, *rows: Row) -> None:
        super().__init__(title=title, parts=lines(rows))


class Table(Part):
    """Rows and columns.

    *   `columns` are the titles, or a dict from each title to what is below it:
        "text", "number", which lines up at the right, or "wide", a text that
        gets the space that is left. A cell is a part or a text.
    *   With `on_choose`, the user can choose a row, also with the arrow keys.
        Then `rows` is a dict from the id of each row to the row. `on_choose`
        gets the id, and `chosen` is the id of the chosen row. A long table
        scrolls in its box.
    """

    part: Literal["table"] = "table"
    label: str
    columns: tuple[tuple[str, Literal["text", "number", "wide"]], ...]
    rows: tuple[tuple[SerializeAsAny[Part], ...], ...]
    ids: tuple[str, ...] | None
    chosen: str | None
    on_choose: OnText | None

    def __init__(
        self,
        label: str,
        columns: Iterable[str]
        | Mapping[str, Literal["text", "number", "wide"]],
        rows: Iterable[tuple[Part | str, ...]]
        | Mapping[str, tuple[Part | str, ...]],
        *,
        chosen: str | None = None,
        on_choose: Callable[[str], None] | None = None,
    ) -> None:
        ids = None
        if isinstance(rows, Mapping):
            ids = tuple(rows)
            rows = rows.values()
        if on_choose is not None and ids is None:
            message = f"The table {label!r} needs an id for each row"
            raise ValueError(message)
        if chosen is not None and chosen not in (ids or ()):
            message = f"The table {label!r} has no row {chosen!r}"
            raise ValueError(message)
        titles = (
            tuple(columns.items())
            if isinstance(columns, Mapping)
            else tuple((title, "text") for title in columns)
        )
        cells = tuple(
            tuple(Text(cell) if isinstance(cell, str) else cell for cell in row)
            for row in rows
        )
        if any(len(row) != len(titles) for row in cells):
            message = f"The table {label!r} needs {len(titles)} cells in a row"
            raise ValueError(message)
        super().__init__(
            label=label,
            columns=titles,
            rows=cells,
            ids=ids,
            chosen=chosen,
            on_choose=on_choose,
        )


class List(Part):
    """Rows below each other. A tuple of parts shares one row.

    The rows may have ids, as in `List({task.id: Button(...)})`. Give them ids
    if rows can move or go away. Then a text that the user is typing in a row
    stays in it, and a double-click changes one row and not also the one that
    takes its place. If the row with the keyboard's focus goes away, a row next
    to it gets the focus.
    """

    part: Literal["list"] = "list"
    rows: tuple[tuple[SerializeAsAny[Part], ...], ...]
    ids: tuple[str, ...] | None

    def __init__(self, rows: Iterable[Row] | Mapping[str, Row]) -> None:
        ids = None
        if isinstance(rows, Mapping):
            shown = {key: row for key, row in rows.items() if row is not None}
            ids = tuple(shown)
            rows = shown.values()
        tuples = (row_parts(row) for row in rows if row is not None)
        super().__init__(rows=tuple(tuples), ids=ids)


class Fold(Part):
    """Parts that are out of sight until the user opens it.

    If its title changes, it closes. `count` is a number after the title, such
    as how many rows it has, which can change without that.
    """

    part: Literal["fold"] = "fold"
    title: str
    parts: tuple[SerializeAsAny[Part], ...]
    count: int | None

    def __init__(
        self, title: str, *rows: Row, count: int | None = None
    ) -> None:
        super().__init__(title=title, parts=lines(rows), count=count)


class Section(Part):
    """A card of its own on the page, with a title.

    *   One of kind "read", such as a chart or a table, is sunk into the page.
        One of kind "use", such as a form, stands out.
    *   On a page, sections in a tuple are next to each other. Of those, a
        `wide` one gets more space.
    *   If its title changes, a text that the user is typing in it is lost.
    *   With `empty`, a section without parts shows that text, quietly. A table
        with no rows can be left out with `None`, as in
        `Table(...) if rows else None`, so that `empty` shows in its place.
    *   `as_typed` shows the backticks in the title and no code, for a title
        that a person wrote or that comes from outside.
    """

    part: Literal["section"] = "section"
    title: str
    parts: tuple[SerializeAsAny[Part], ...]
    kind: Literal["use", "read"]
    wide: bool
    as_typed: bool

    def __init__(
        self,
        title: str,
        *rows: Row,
        kind: Literal["use", "read"] = "use",
        wide: bool = False,
        empty: str | None = None,
        as_typed: bool = False,
    ) -> None:
        super().__init__(
            title=title,
            parts=or_empty(lines(rows), empty),
            kind=kind,
            wide=wide,
            as_typed=as_typed,
        )


class Grid(Part):
    """Parts in equally wide columns, as many as there is room for.

    A phone has room for one. If the last row is not full, its parts are as
    wide as the others. Use a tuple instead for parts that should fill the row.

    A grid of sections or numbers on a page lines up their cards. In a grid, the
    `wide` of a section has no effect.
    """

    part: Literal["grid"] = "grid"
    parts: tuple[SerializeAsAny[Part], ...]

    def __init__(self, *parts: Part) -> None:
        super().__init__(parts=parts)


class Number(Part):
    """A large number, or a word or two, that says how something is going.

    On a page, it is a card, and those in a tuple are next to each other.
    """

    part: Literal["number"] = "number"
    label: str
    text: str
    parts: tuple[SerializeAsAny[Part], ...]
    icon: Icon | None

    def __init__(
        self, label: str, text: str, *rows: Row, icon: Icon | None = None
    ) -> None:
        super().__init__(label=label, text=text, parts=lines(rows), icon=icon)


type PanelKind = Literal["normal", "warning"]


class Panel(Part):
    """A box to read inside a card, with a small title.

    One of kind "warning" holds something that the user should look at. With
    `empty`, a panel without parts shows that text, quietly.
    """

    part: Literal["panel"] = "panel"
    title: str
    parts: tuple[SerializeAsAny[Part], ...]
    kind: PanelKind

    def __init__(
        self,
        title: str,
        *rows: Row,
        kind: PanelKind = "normal",
        empty: str | None = None,
    ) -> None:
        parts = or_empty(lines(rows), empty)
        super().__init__(title=title, parts=parts, kind=kind)
