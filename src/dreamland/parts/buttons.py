"""What the user presses, or follows to another page."""

from collections.abc import Callable
from typing import Literal

from dreamland.parts.base import (
    Content,
    File,
    Key,
    OnFile,
    OnPress,
    OnText,
    Part,
)
from dreamland.parts.texts import Mark


class Button(Part):
    """Something to press.

    *   One of kind "main" is the most important on the page. One of kind
        "quiet" is drawn as a text, one of kind "delete" in red, and one of kind
        "remove" as a cross.
    *   `key` is a key that also presses it, as in `Page`.
    *   A line moves along its bottom while `on_press` runs, from 0.3 seconds
        on.
    """

    part: Literal["button"] = "button"
    text: str
    on_press: OnPress
    kind: Literal["normal", "main", "quiet", "delete", "remove"]
    enabled: bool
    key: Key | None

    def __init__(
        self,
        text: str,
        on_press: Callable[[], None],
        *,
        kind: Literal["normal", "main", "quiet", "delete", "remove"] = "normal",
        enabled: bool = True,
        key: str | None = None,
    ) -> None:
        super().__init__(
            text=text, on_press=on_press, kind=kind, enabled=enabled, key=key
        )


class CopyButton(Part):
    """A button that copies `copies`, which the user can then paste."""

    part: Literal["copy_button"] = "copy_button"
    text: str
    copies: str

    def __init__(self, text: str, copies: str) -> None:
        super().__init__(text=text, copies=copies)


class SaveButton(Part):
    """A button that saves a text or bytes as a file on the user's device.

    `file` is the name that it suggests, and `saves` is what the file holds. A
    text is saved as UTF-8, and bytes, such as those of a picture that the app
    made, as they are. The page gets bytes only when the user presses.
    """

    part: Literal["save_button"] = "save_button"
    text: str
    file: str
    saves: str | Content

    def __init__(self, text: str, file: str, saves: str | bytes) -> None:
        super().__init__(text=text, file=file, saves=saves)


class OpenButton(Part):
    """A button that lets the user pick a file on their device.

    `on_open` gets the text in the file. If the file holds something else, such
    as a picture, the page says so.
    """

    part: Literal["open_button"] = "open_button"
    text: str
    on_open: OnText

    def __init__(self, text: str, on_open: Callable[[str], None]) -> None:
        super().__init__(text=text, on_open=on_open)


class OpenPictureButton(Part):
    """A button that lets the user pick a picture on their device.

    *   `on_open` gets the name of the file and its bytes, unchanged.
        dreamland does not decode them.
    *   The file is a PNG, JPEG or HEIC (also named HEIF) picture. A
        `Picture` cannot show HEIC, the format of an iPhone's camera, so the
        app must convert it first, for example on a Mac with `sips`. Python
        in the page cannot run `sips`. A HEIC file has the bytes `ftyp` at
        `content[4:8]`.
    *   A phone's picture may lie on its side in the bytes, with a note in them
        (EXIF) of how to turn it. The page turns it as the note says, but the
        app's own code must do that itself before it changes the pixels.
    *   If the file is empty, cut off or none of these pictures, the page says
        so, and the app gets nothing. The page also tries to show a PNG or
        JPEG file first. It cannot do so with a HEIC file, whose pixels may
        still be damaged. For a picture that the app cannot use, `on_open` may
        raise a `UserError`.
    *   The app keeps the bytes only if it does so itself. A private attribute,
        such as `_photo: bytes`, is not part of the app's saved data.
    """

    part: Literal["open_picture_button"] = "open_picture_button"
    text: str
    on_open: OnFile

    def __init__(
        self, text: str, on_open: Callable[[str, bytes], None]
    ) -> None:
        super().__init__(text=text, on_open=on_open)


class Menu(Part):
    """A button that opens a box with more buttons.

    The box shows the `key` of each of them that has one.
    """

    part: Literal["menu"] = "menu"
    text: str
    buttons: tuple[Button, ...]

    def __init__(self, text: str, *buttons: Button) -> None:
        super().__init__(text=text, buttons=buttons)


type Icon = Literal[
    "book",
    "box",
    "chat",
    "check",
    "circuit",
    "clock",
    "code",
    "dna",
    "folder",
    "grid",
    "image",
    "keyboard",
    "network",
    "palette",
    "pen",
    "plan",
    "robot",
    "tag",
    "terminal",
    "tree",
    "trend",
]


class Link(Part):
    """A text that leads to another page of the app.

    `page` is the name that the page has in the app's `pages`. Without it, the
    link leads to the app's first page. `note` is a label next to the text, such
    as a count. `mark` is "good", a green tick, or "error", a red cross, at the
    end of the link. A link shows `icon` before its text, or instead a small
    `picture`, which is a file as in `Picture`.
    """

    part: Literal["link"] = "link"
    text: str
    page: str
    note: str
    mark: Mark | None
    icon: Icon | None
    picture: File | None

    def __init__(  # ruff: ignore[too-many-parameters]  # most have names
        self,
        text: str,
        page: str = "",
        *,
        note: str = "",
        mark: Mark | None = None,
        icon: Icon | None = None,
        picture: str | None = None,
    ) -> None:
        super().__init__(
            text=text,
            page=page,
            note=note,
            mark=mark,
            icon=icon,
            picture=picture,
        )
