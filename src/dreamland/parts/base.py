"""What all parts are made of."""

from collections.abc import Callable, Iterable, Mapping
from datetime import date
from io import BytesIO
from math import isfinite
from pathlib import Path
from typing import Annotated, Literal
from uuid import uuid4

from pydantic import (
    PlainSerializer,
    SerializationInfo,
    SerializeAsAny,
    Strict,
    StringConstraints,
    TypeAdapter,
)

from dreamland.model import Model
from dreamland.shapes import Size, read_size


class Call:
    """What a part calls when the user does something.

    It gets a text, and bytes, which are empty for all but an
    OpenPictureButton and a PaintBox. `function` is the app's own.
    """

    def __init__(
        self, function: object, run: Callable[[str, bytes], None]
    ) -> None:
        self.function = function
        self._run = run

    def __call__(self, text: str, content: bytes) -> None:
        """Call the app's function with what the web page sent.

        Parameters
        ----------
        text : str
            The text.
        content : bytes
            The bytes that came with the text, which may be empty.
        """
        self._run(text, content)


class Drawing:
    """What the JSON of a page leaves out: functions and bytes.

    It is the context of the serialization. `calls` gets each function of the
    page, and `files` gets the bytes that the page shows or saves, each under
    the key that the JSON holds in their place. Bytes that equal ones of the
    drawing before keep their key, so the web page need not get them again.
    `find` says where a file of the app's own folder is, or None if Python
    cannot read it, as when it runs in the page.
    """

    def __init__(
        self,
        before: Mapping[bytes, str] | None = None,
        find: Callable[[str], Path | None] = lambda _: None,
    ) -> None:
        self.calls: list[Call] = []
        self.files: dict[bytes, str] = {}
        self._before = before or {}
        self._find = find

    def number(self, call: Call) -> int:
        """Keep a function, and give its number.

        Parameters
        ----------
        call : Call
            The function.

        Returns
        -------
        int
            Its place in `calls`.
        """
        self.calls.append(call)
        return len(self.calls) - 1

    def key(self, content: bytes) -> str:
        """Keep the bytes of a file, and give their key.

        Parameters
        ----------
        content : bytes
            The bytes.

        Returns
        -------
        str
            Their key in `files`.
        """
        # Python keeps the hash of a bytes object, so an app that gives the
        # same object again pays nothing for its size.
        if content not in self.files:
            self.files[content] = self._before.get(content) or uuid4().hex
        return self.files[content]

    def size(self, file: str | bytes) -> Size | None:
        """Read the size of a picture.

        Parameters
        ----------
        file : str | bytes
            The bytes of the picture, or its path in the app's own folder.

        Returns
        -------
        Size | None
            Its width and height, or None if they cannot be read.
        """
        if isinstance(file, bytes):
            return read_size(BytesIO(file))
        path = self._find(file)
        if path is None:
            return None
        try:
            # Raises OSError too, as for a very long web address.
            if not path.is_file():
                return None
            with path.open("rb") as opened:
                return read_size(opened)
        except OSError:
            # The page says that it cannot show the picture.
            return None


class Held(Model):
    """Where the JSON has bytes: the key under which Python holds them."""

    held: str


def _number(
    function: Callable[[str], None], info: SerializationInfo[Drawing]
) -> int:
    return info.context.number(Call(function, lambda text, _: function(text)))


def _number_press(
    function: Callable[[], None], info: SerializationInfo[Drawing]
) -> int:
    return info.context.number(Call(function, lambda *_: function()))


def _number_line(
    function: Callable[[int], None], info: SerializationInfo[Drawing]
) -> int:
    return info.context.number(
        Call(function, lambda text, _: function(int(text)))
    )


def _number_value(
    function: Callable[[float], None], info: SerializationInfo[Drawing]
) -> int:
    def take(text: str, _: bytes) -> None:
        number = float(text)
        # JSON has no infinity and no nan, so the app could not save them.
        if not isfinite(number):
            message = f"The app cannot take {text}, which is not finite"
            raise ValueError(message)
        function(number)

    return info.context.number(Call(function, take))


def _number_date(
    function: Callable[[date], None], info: SerializationInfo[Drawing]
) -> int:
    return info.context.number(
        Call(function, lambda text, _: function(date.fromisoformat(text)))
    )


_EDGES = TypeAdapter(tuple[int, int, int, int])


def _number_edges(
    function: Callable[[int, int, int, int], None],
    info: SerializationInfo[Drawing],
) -> int:
    return info.context.number(
        Call(function, lambda text, _: function(*_EDGES.validate_json(text)))
    )


def _number_file(
    function: Callable[[str, bytes], None], info: SerializationInfo[Drawing]
) -> int:
    return info.context.number(Call(function, function))


def _number_bytes(
    function: Callable[[bytes], None], info: SerializationInfo[Drawing]
) -> int:
    return info.context.number(
        Call(function, lambda _, content: function(content))
    )


def _hold(content: bytes, info: SerializationInfo[Drawing]) -> Held:
    return Held(held=info.context.key(content))


def _measure(
    file: str | bytes | None, info: SerializationInfo[Drawing]
) -> Size | None:
    return None if file is None else info.context.size(file)


type OnPress = Annotated[Callable[[], None], PlainSerializer(_number_press)]

type OnText = Annotated[Callable[[str], None], PlainSerializer(_number)]

type OnEdges = Annotated[
    Callable[[int, int, int, int], None], PlainSerializer(_number_edges)
]

type OnNumber = Annotated[
    Callable[[float], None], PlainSerializer(_number_value)
]

type OnDate = Annotated[Callable[[date], None], PlainSerializer(_number_date)]

type OnLine = Annotated[Callable[[int], None], PlainSerializer(_number_line)]

type OnFile = Annotated[
    Callable[[str, bytes], None], PlainSerializer(_number_file)
]

type OnPaint = Annotated[
    Callable[[bytes], None], PlainSerializer(_number_bytes)
]

# The bytes of a file, which the JSON of the page does not hold. Strict, or a
# wrong path, which is a text, would count as bytes.
type Content = Annotated[bytes, Strict(), PlainSerializer(_hold)]

# A picture, of which the JSON of the page holds the width and the height.
type Measured = Annotated[str | bytes | None, PlainSerializer(_measure)]

# Such as "e", "Delete", "Mod+k" and "Shift+Mod+z".
type Key = Annotated[
    str, StringConstraints(pattern=r"^((Alt|Mod|Shift)\+)*([^+\s]+|\+)$")
]

# The path of a file in the app's own folder.
type OwnFile = Annotated[str, StringConstraints(pattern=r"^[^:]+$")]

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
