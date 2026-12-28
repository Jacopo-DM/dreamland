"""What the user reads."""

from collections.abc import Callable, Mapping
from typing import Literal

from dreamland.parts.base import OnLine, Part

type TextKind = Literal[
    "normal", "quiet", "code", "quote", "good", "warning", "error"
]


class Text(Part):
    """A text to read.

    *   A word between backticks is shown as code, but not in a text of kind
        "code". The titles of parts, and bullets, show it too.
    *   `as_typed` shows the backticks and no code, for a text that a person
        wrote or that comes from outside, such as the title of a video.
    *   `quiet(text)` is short for `Text(text, kind="quiet")`.
    """

    part: Literal["text"] = "text"
    text: str
    kind: TextKind
    as_typed: bool

    def __init__(
        self, text: str, *, kind: TextKind = "normal", as_typed: bool = False
    ) -> None:
        super().__init__(text=text, kind=kind, as_typed=as_typed)


type Mark = Literal["good", "error"]


class Bullets(Part):
    """Short texts below each other, each after a dot.

    With `mark`, each text is after a green tick, for "good", or a red cross,
    for "error", such as the pros and the cons of a choice.
    """

    part: Literal["bullets"] = "bullets"
    texts: tuple[str, ...]
    mark: Mark | None

    def __init__(self, *texts: str, mark: Mark | None = None) -> None:
        super().__init__(texts=texts, mark=mark)


class Code(Part):
    """Lines of code. Those of Python are coloured.

    *   `on_line` makes each line a button, and gets the number of the line. The
        first line is 1.
    *   `marks` is a dict from the numbers of lines to "good", which makes a
        line green, or "error", which makes it red.
    *   `show` is the number of a line to scroll to.

    With any of these, the lines have numbers, and long code scrolls in its box.
    """

    part: Literal["code"] = "code"
    text: str
    language: Literal["python", "other"]
    on_line: OnLine | None
    marks: tuple[tuple[int, Mark], ...]
    show: int | None

    def __init__(
        self,
        text: str,
        *,
        language: Literal["python", "other"] = "python",
        on_line: Callable[[int], None] | None = None,
        marks: Mapping[int, Mark] | None = None,
        show: int | None = None,
    ) -> None:
        pairs = tuple((marks or {}).items())
        last = text.count("\n") + 1
        named = [line for line, _ in pairs] + [1 if show is None else show]
        for line in named:
            if not 1 <= line <= last:
                message = f"The code has no line {line}"
                raise ValueError(message)
        super().__init__(
            text=text,
            language=language,
            on_line=on_line,
            marks=pairs,
            show=show,
        )


class Loading(Part):
    """Grey bars, until the app has what belongs there."""

    part: Literal["loading"] = "loading"
    label: str

    def __init__(self, label: str) -> None:
        super().__init__(label=label)


class Heading(Part):
    """The title of the parts below it."""

    part: Literal["heading"] = "heading"
    text: str

    def __init__(self, text: str) -> None:
        super().__init__(text=text)


def quiet(text: str) -> Text:
    """Give a quiet text, such as a note or a time beside a title.

    Parameters
    ----------
    text : str
        What it says.

    Returns
    -------
    Text
        The same as `Text(text, kind="quiet")`.
    """
    return Text(text, kind="quiet")


type StatusKind = Literal[
    "normal", "quiet", "main", "info", "good", "warning", "error"
]


class Status(Part):
    """A label of one or two words, such as "done" or "waiting".

    One of kind "info" is blue.
    """

    part: Literal["status"] = "status"
    text: str
    kind: StatusKind

    def __init__(self, text: str, *, kind: StatusKind = "normal") -> None:
        super().__init__(text=text, kind=kind)
