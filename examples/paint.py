"""A photo that the user paints on, with a brush and an eraser.

Run it with: uv run dreamland run examples/paint.py.
"""

from functools import partial
from io import BytesIO
from typing import override

from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import PrivateAttr

from dreamland import (
    Choice,
    Field,
    LocalApp,
    OpenPictureButton,
    Page,
    PaintBox,
    Section,
    Slider,
    Text,
    UserError,
    quiet,
)

# The longest side of the picture that the page shows, in pixels.
LONGEST = 1200
# What the user paints with. The number is what `PaintBox` calls it.
TOOLS = {"1": "Red", "2": "Green", "0": "Eraser"}


class Paint(LocalApp):
    tool: str = "1"
    brush: float = 40
    # Private, so the app's saved data does not hold them.
    _name: str = PrivateAttr(default="")
    _photo: bytes = PrivateAttr(default=b"")
    _size: tuple[int, int] = PrivateAttr(default=(1, 1))
    _paint: bytes = PrivateAttr(default=b"")

    @override
    def page(self) -> Page:
        button = OpenPictureButton("Open a picture", self.take)
        if not self._photo:
            return Page("Paint", quiet("No picture yet."), button)
        return Page(
            "Paint",
            Section(
                "Brush",
                Choice(
                    "Paint with",
                    TOOLS,
                    chosen=self.tool,
                    on_choose=self.set_tool,
                    kind="buttons",
                ),
                Field(
                    "Size of the brush",
                    Slider(
                        "Size of the brush",
                        self.brush,
                        low=5,
                        high=200,
                        on_change=self.set_brush,
                    ),
                ),
            ),
            PaintBox(
                self._name,
                self._photo,
                size=self._size,
                paint=self._paint,
                colours=("#ff0000", "#00c000"),
                colour=int(self.tool),
                brush=self.brush,
                on_change=partial(self.set_paint, self._photo),
            ),
            Text(
                f"{self._paint.count(1):,} red and "
                f"{self._paint.count(2):,} green pixels"
            ),
            button,
        )

    def take(self, name: str, content: bytes) -> None:
        try:
            with Image.open(BytesIO(content)) as opened:
                photo = ImageOps.exif_transpose(opened).convert("RGB")
        except UnidentifiedImageError as error:
            message = f"This app cannot read {name}. Try a JPEG or a PNG."
            raise UserError(message) from error
        photo.thumbnail((LONGEST, LONGEST))
        file = BytesIO()
        photo.save(file, "PNG")
        self._name, self._photo, self._size = name, file.getvalue(), photo.size
        self._paint = b""

    def set_tool(self, tool: str) -> None:
        self.tool = tool

    def set_brush(self, brush: float) -> None:
        self.brush = brush

    def set_paint(self, photo: bytes, paint: bytes) -> None:
        # The user may still paint on a photo while the next one opens.
        if photo is self._photo:
            self._paint = paint
