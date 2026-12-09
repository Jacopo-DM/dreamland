"""What all parts are made of."""

from collections.abc import Callable, Iterable
from typing import Annotated, Literal

from pydantic import (
    PlainSerializer,
    SerializationInfo,
    SerializeAsAny,
    StringConstraints,
)

from dreamland.model import Model

type Calls = list[Callable[[str], None]]


def _number(
    function: Callable[[str], None], info: SerializationInfo[Calls]
) -> int:
    info.context.append(function)
    return len(info.context) - 1


def _number_press(
    function: Callable[[], None], info: SerializationInfo[Calls]
) -> int:
    return _number(lambda _: function(), info)


def _number_line(
    function: Callable[[int], None], info: SerializationInfo[Calls]
) -> int:
    return _number(lambda text: function(int(text)), info)


def _number_value(
    function: Callable[[float], None], info: SerializationInfo[Calls]
) -> int:
    return _number(lambda text: function(float(text)), info)


type OnPress = Annotated[Callable[[], None], PlainSerializer(_number_press)]

type OnText = Annotated[Callable[[str], None], PlainSerializer(_number)]

type OnNumber = Annotated[
    Callable[[float], None], PlainSerializer(_number_value)
]

type OnLine = Annotated[Callable[[int], None], PlainSerializer(_number_line)]

# Such as "e", "Delete", "Mod+k" and "Shift+Mod+z".
type Key = Annotated[
    str, StringConstraints(pattern=r"^((Alt|Mod|Shift)\+)*([^+\s]+|\+)$")
]

# The path of a file in the app's own folder, or a web address.
type File = Annotated[str, StringConstraints(pattern=r"^(https://.+|[^:]+)$")]


class Part(Model):
    """Base for everything that can be on screen."""

    def __init__(self, **fields: object) -> None:
        super().__init__(**fields)


# A tuple of parts shares one row. None stands for a part or row that is not
# there, as in `Text("Looking up…") if looking else None`.
type Row = Part | tuple[Part | None, ...] | None


class Line(Part):
    """Parts next to each other. An app writes it as a tuple."""

    part: Literal["line"] = "line"
    parts: tuple[SerializeAsAny[Part], ...]

    def __init__(self, parts: tuple[Part, ...]) -> None:
        super().__init__(parts=parts)


def row_parts(row: Part | tuple[Part | None, ...]) -> tuple[Part, ...]:
    """Give the parts of a row, without those that are None.

    Parameters
    ----------
    row : Part | tuple[Part | None, ...]
        One part, or a tuple of parts.

    Returns
    -------
    tuple[Part, ...]
        The parts.
    """
    parts = row if isinstance(row, tuple) else (row,)
    return tuple(part for part in parts if part is not None)


def lines(rows: Iterable[Row]) -> tuple[Part, ...]:
    """Make each tuple of parts a line, and leave out each None.

    A tuple whose parts are all None is left out too, so that a card whose rows
    are all left out counts as empty.

    Parameters
    ----------
    rows : Iterable[Row]
        The parts, in their order on screen.

    Returns
    -------
    tuple[Part, ...]
        The same parts, with a `Line` in place of each tuple.
    """
    kept: list[Part] = []
    for row in rows:
        if isinstance(row, tuple):
            inner = row_parts(row)
            if inner:
                kept.append(Line(inner))
        elif row is not None:
            kept.append(row)
    return tuple(kept)
