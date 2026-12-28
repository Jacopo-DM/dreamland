"""What shows a picture, or a page of the app in a frame."""

from collections.abc import Callable, Mapping
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from dreamland.parts.base import (
    Content,
    File,
    Measured,
    OnEdges,
    OnPaint,
    OnText,
    OwnFile,
    Part,
)

type _Colour = Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")]


class Picture(Part):
    """A picture.

    *   `label` says what is on it, for those who cannot see it.
    *   `file` is the path of the file in the app's own folder, as in `Frame`,
        or a web address that starts with `https://`. Or it is the bytes of a
        picture file, such as a PNG that the app made. The page gets them only
        once, until they change.
    *   It keeps its shape and is never enlarged. It gets no wider than its
        place on the page, and a tall one gets lower than the window.
    *   The page keeps its place until it arrives, if it is a PNG, JPEG, GIF or
        WebP in the app's own folder or in bytes. A file in the folder needs
        an app whose Python runs on the computer.
    *   One of kind "small" is as large as others of its kind, as in a list.
        What does not fit is cut off.
    """

    part: Literal["picture"] = "picture"
    label: str
    file: File | Content
    kind: Literal["normal", "small"]
    # So that the page can keep its place. A small one has the same size as the
    # others.
    place: Measured

    def __init__(
        self,
        label: str,
        file: str | bytes,
        *,
        kind: Literal["normal", "small"] = "normal",
    ) -> None:
        place = None if kind == "small" else file
        super().__init__(label=label, file=file, kind=kind, place=place)


class Pdf(Part):
    """A PDF, which the user scrolls through.

    *   `label` is not on the page. A screen reader says it, and the part's
        own save button names the file after it.
    *   `file` is the path of a PDF in the app's own folder, as in `Frame`,
        or the bytes of one, such as a PDF that the app made. The browser
        gets the bytes again only when they change.
    *   A PDF elsewhere on the computer needs a name in `more_files`, and
        `file` is then that name. `more_files` is a dict on the class of a
        `LocalApp`, from names to paths, such as
        `{"may.pdf": Path("/Users/anna/Downloads/may.pdf")}`. The app may
        replace it while it runs. The page does not notice that a file has
        changed, so a new version needs a new name.
    *   An app whose Python runs in the page shows a PDF from its folder or
        from bytes in the same way. It has no `more_files`.
    *   `page` is the page that is in view first, counted from 1. When the app
        changes it, the PDF goes to that page.
    *   The browser shows the PDF with its own viewer, so the buttons around it
        differ between browsers. An app installed on a Mac uses Safari's.
    *   An iPhone or iPad shows only the first page, whatever `page` is, and
        some browsers show no PDF at all. The app's page then says so, and has
        a button that saves the PDF.
    """

    part: Literal["pdf"] = "pdf"
    label: str
    file: OwnFile | Content
    page: Annotated[int, Field(ge=1)]

    def __init__(self, label: str, file: str | bytes, *, page: int = 1) -> None:
        super().__init__(label=label, file=file, page=page)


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
    place: Measured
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
            label=label,
            file=file,
            place=file,
            size=size,
            crop=crop,
            on_change=on_change,
        )


class PaintBox(Part):
    """A picture that the user paints on.

    *   `label` and `file` are as in `Picture`.
    *   `size` is the width and height in pixels of the paint. The file may be
        a picture of another size, in the same shape.
    *   `paint` has one byte for each of these pixels, row by row from the top
        left. It is 0 where there is no paint, 1 for the first of `colours`, 2
        for the second, and so on. Empty bytes stand for no paint at all.
    *   `colours` are written as in "#ff0000". The picture stays visible
        through them.
    *   `colour` is what the user paints with now, counted from 1, and 0 rubs
        paint out. `brush` is how wide the round brush is, in pixels of `size`.
        The app shows its own parts to choose them, such as a `Slider`.
    *   `on_change` gets the whole new `paint` when the user lets go. The paint
        goes back if the app does not keep it. The user can go on while the app
        works, so the bytes also hold the strokes that it has not answered yet,
        and may belong to a picture that the app has just replaced.
    """

    part: Literal["paint_box"] = "paint_box"
    label: str
    file: File | Content
    place: Measured
    size: tuple[int, int]
    paint: Content
    colours: tuple[_Colour, ...]
    colour: int
    brush: float
    on_change: OnPaint

    def __init__(  # ruff: ignore[too-many-parameters]  # most have names
        self,
        label: str,
        file: str | bytes,
        *,
        size: tuple[int, int],
        paint: bytes,
        colours: tuple[str, ...],
        colour: int,
        brush: float,
        on_change: Callable[[bytes], None],
    ) -> None:
        width, height = size
        name = f"The paint box {label!r}"
        if width < 1 or height < 1:
            message = f"{name} cannot have the size {size}"
            raise ValueError(message)
        if not (0 <= colour <= len(colours) and brush > 0):
            message = f"{name} has no colour {colour} with a brush of {brush}"
            raise ValueError(message)

        def check(content: bytes) -> bytes:
            # Deleting the bytes that are allowed leaves the wrong ones.
            wrong = content.translate(None, bytes(range(len(colours) + 1)))
            if len(content) != width * height or wrong:
                message = f"{name} of {size} got paint that does not fit it"
                raise ValueError(message)
            return content

        super().__init__(
            label=label,
            file=file,
            place=file,
            size=size,
            paint=check(paint or bytes(width * height)),
            colours=colours,
            colour=colour,
            brush=brush,
            on_change=lambda content: on_change(check(content)),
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

    dreamland also gives the page in the frame the colours, fonts and corners
    of the look, as CSS variables such as `--dreamland-accent`. The font's
    file is not part of that, so the page shows Verdana.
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
