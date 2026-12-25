"""A picture from the user's device, shown and saved as a copy.

Run it with: uv run dreamland run examples/photo.py.
"""

from typing import override

from pydantic import PrivateAttr

from dreamland import (
    App,
    OpenPictureButton,
    Page,
    Picture,
    SaveButton,
    Text,
    UserError,
    quiet,
)


class Photo(App):
    # Private, so the app's saved data does not hold them.
    _name: str = PrivateAttr(default="")
    _photo: bytes = PrivateAttr(default=b"")

    @override
    def page(self) -> Page:
        button = OpenPictureButton("Open a picture", self.take)
        if not self._photo:
            return Page("Photo", quiet("No picture yet."), button)
        return Page(
            "Photo",
            Picture(self._name, self._photo),
            Text(f"{len(self._photo) / 1000:,.0f} kB"),
            (
                button,
                SaveButton("Save a copy", f"copy of {self._name}", self._photo),
            ),
        )

    def take(self, name: str, content: bytes) -> None:
        if content[4:8] == b"ftyp":
            message = "This app cannot show a HEIC picture."
            raise UserError(message)
        # A real app would change the pixels here.
        self._name, self._photo = name, content
