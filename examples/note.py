"""A note that can be copied, saved as a file and replaced by a file's text.

Run it with: uv run dreamland run examples/note.py.
"""

from typing import override

from dreamland import App, CopyButton, OpenButton, Page, SaveButton, TextBox


class Note(App):
    text: str = ""

    @override
    def page(self) -> Page:
        return Page(
            "Note",
            TextBox("Text", text=self.text, kind="lines", on_enter=self.take),
            (
                CopyButton("Copy", self.text),
                SaveButton("Save as a file", "note.txt", self.text),
                OpenButton("Open a file", self.take),
            ),
        )

    def take(self, text: str) -> None:
        self.text = text
