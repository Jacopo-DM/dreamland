"""Trees and outlines."""

from collections.abc import Callable, Mapping
from typing import Literal

from pydantic import SerializeAsAny

from dreamland.parts.base import Line, OnPress, Part, Row
from dreamland.parts.charts import check_share
from dreamland.parts.texts import Status


class Branch(Part):
    """One tile of a tree, with the rows that show when it is selected.

    `done` of `total` is how much of it is done. A `total` of 0 means that
    there is nothing to do in it yet.
    """

    title: str
    done: int
    total: int
    rows: tuple[SerializeAsAny[Line], ...]

    def __init__(self, title: str, *rows: Row, done: int, total: int) -> None:
        check_share(f"The branch {title!r}", done, total)
        lines = (
            Line(row if isinstance(row, tuple) else (row,)) for row in rows
        )
        super().__init__(title=title, done=done, total=total, rows=tuple(lines))


class Tree(Part):
    """Tiles that grow out of one circle, of which the user can select one.

    * The circle shows `title`, the large `text` and the smaller `note`. With
        `done` and `total`, its edge shows how much of the whole is done.
    * `branches` is a dict from the id of each tile to the tile.
    * `selected` is the id of the tile that is selected when the page opens.
    """

    part: Literal["tree"] = "tree"
    title: str
    text: str
    note: str
    done: float | None
    total: int
    branches: tuple[tuple[str, Branch], ...]
    selected: str | None

    def __init__(  # ruff: ignore[too-many-arguments]  # most have names
        self,
        title: str,
        branches: Mapping[str, Branch],
        *,
        text: str = "",
        note: str = "",
        done: float | None = None,
        total: int = 0,
        selected: str | None = None,
    ) -> None:
        if done is not None:
            check_share(f"The tree {title!r}", done, total)
        elif total != 0:
            message = f"The tree {title!r} has a total but no done"
            raise ValueError(message)
        if selected is not None and selected not in branches:
            message = f"The tree {title!r} has no branch {selected!r}"
            raise ValueError(message)
        super().__init__(
            title=title,
            text=text,
            note=note,
            done=done,
            total=total,
            branches=tuple(branches.items()),
            selected=selected,
        )


class Twig(Part):
    """One row of an outline, with the rows that belong to it.

    `quiet` makes it grey, `selected` gives it an outline, and `on_press` makes
    it a button.
    """

    text: str
    twigs: tuple["Twig", ...]
    status: Status | None
    quiet: bool
    selected: bool
    on_press: OnPress | None

    def __init__(
        self,
        text: str,
        *twigs: "Twig",
        status: Status | None = None,
        quiet: bool = False,
        selected: bool = False,
        on_press: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(
            text=text,
            twigs=twigs,
            status=status,
            quiet=quiet,
            selected=selected,
            on_press=on_press,
        )


class Outline(Part):
    """Rows that have rows of their own, at any depth."""

    part: Literal["outline"] = "outline"
    label: str
    twigs: tuple[Twig, ...]

    def __init__(self, label: str, *twigs: Twig) -> None:
        super().__init__(label=label, twigs=twigs)
