"""What shows a picture, or a page of the app in a frame."""

from collections.abc import Callable, Mapping
from typing import Literal

from dreamland.parts.base import Content, File, OnText, Part


class Picture(Part):
    """A picture.

    *   `label` says what is on it, for those who cannot see it.
    *   `file` is the path of the file in the app's own folder, as in `Frame`,
        or a web address that starts with `https://`. Or it is the bytes of a
        picture file, such as a PNG that the app made. The page gets them only
        once, until they change.
    *   It keeps its shape and is never enlarged. A wide one gets no wider than
        its place on the page, and a tall one about as high as the window.
    *   One of kind "small" is as large as others of its kind, as in a list.
        What does not fit is cut off.
    """

    part: Literal["picture"] = "picture"
    label: str
    file: File | Content
    kind: Literal["normal", "small"]

    def __init__(
        self,
        label: str,
        file: str | bytes,
        *,
        kind: Literal["normal", "small"] = "normal",
    ) -> None:
        super().__init__(label=label, file=file, kind=kind)


class Frame(Part):
    """An HTML page of the app, shown inside the page.

    `file` is the path of the file in the app's own folder. dreamland does not
    look into the texts that the app and the page in the frame send each other:

    *   `text` goes to the page in the frame when it has loaded, and again when
        `text` changes.
    *   `messages` is a dict from an id to a text, for small changes. Each text
        goes to the page in the frame when its id is new or the text has
        changed. After each `text`, all of them go there again.
    *   A text that the page in the frame posts to its parent goes to
        `on_message`. The answer is `true`, and then the page in the frame
        must show the change itself, because it does not get the new `text`.
        Or, if the app did not do what was asked, the answer is `false`,
        followed by `text`.
    *   The page in the frame may also post `{id, text}`, with an id of its
        own choosing. `text` goes to `on_message` as above, and the answer
        is `{id, accepted}`, so the page need not match answers by order.

    dreamland also gives the page in the frame the colours, font and sizes of
    the look, as CSS variables such as `--dreamland-accent`. The font's file is
    not part of that, so the page shows Verdana.
    """

    part: Literal["frame"] = "frame"
    title: str
    file: str
    text: str
    messages: tuple[tuple[str, str], ...]
    on_message: OnText

    def __init__(
        self,
        title: str,
        file: str,
        *,
        text: str,
        on_message: Callable[[str], None],
        messages: Mapping[str, str] | None = None,
    ) -> None:
        super().__init__(
            title=title,
            file=file,
            text=text,
            messages=tuple((messages or {}).items()),
            on_message=on_message,
        )
