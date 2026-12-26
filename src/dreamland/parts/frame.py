"""What shows a picture, or a page of the app in a frame."""

from collections.abc import Callable, Mapping
from typing import Literal

from dreamland.parts.base import Content, File, OnEdges, OnText, Part


class Picture(Part):
    """A picture.

    *   `label` says what is on it, for those who cannot see it.
    *   `file` is the path of the file in the app's own folder, as in `Frame`,
        or a web address that starts with `https://`. Or it is the bytes of a
        picture file, such as a PNG that the app made. The page gets them only
        once, until they change.
    *   It keeps its shape and is never enlarged. It gets no wider than its
        place on the page, and a tall one gets lower than the window.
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


class CropBox(Part):
    """A picture with a frame that the user drags over the part to keep.

    *   `label` and `file` are as in `Picture`.
    *   `size` is the width and height in pixels that the edges count in. The
        file may be a smaller copy of that picture, in the same shape.
    *   `crop` holds the left, top, right and bottom edge of the frame. The
        whole picture is `(0, 0, width, height)`.
    *   The user drags the frame, its corners or its edges. Or they choose one
        of these with Tab and move it with the arrow keys, by 10 pixels with
        Shift. A drag leaves the frame large enough to drag again, and the
        keys leave at least one pixel.
    *   `on_change` gets the four edges when the user lets go. dreamland cuts
        nothing off, so the app does that itself.
    """

    part: Literal["crop_box"] = "crop_box"
    label: str
    file: File | Content
    size: tuple[int, int]
    crop: tuple[int, int, int, int]
    on_change: OnEdges

    def __init__(
        self,
        label: str,
        file: str | bytes,
        *,
        size: tuple[int, int],
        crop: tuple[int, int, int, int],
        on_change: Callable[[int, int, int, int], None],
    ) -> None:
        width, height = size
        left, top, right, bottom = crop
        if not (0 <= left < right <= width and 0 <= top < bottom <= height):
            message = f"The crop box {label!r} of {size} cannot show {crop}"
            raise ValueError(message)
        super().__init__(
            label=label, file=file, size=size, crop=crop, on_change=on_change
        )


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
