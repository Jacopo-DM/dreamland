"""How much of a book you have read.

Run it with: uv run dreamland run examples/book.py.
"""

from typing import override

from dreamland import App, Button, Page, ProgressBar

CHAPTERS = 8


class Book(App):
    chapters: int = 3

    @override
    def page(self) -> Page:
        return Page(
            "My book",
            ProgressBar("Chapters read", done=self.chapters, total=CHAPTERS),
            Button("Read one", self.read, enabled=self.chapters < CHAPTERS),
        )

    def read(self) -> None:
        self.chapters += 1
