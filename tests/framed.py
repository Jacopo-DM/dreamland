"""An app for browser tests, with a frame that shows what it is sent."""

from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import override

from browsers import serve_app
from pydantic import Field

from dreamland import Button, Frame, LocalApp, Page, UserError

INNER = """<!doctype html>
<p id="out"></p>
<script>
    const texts = [];
    addEventListener("message", (event) => {
        texts.push(event.data);
        out.textContent = texts.join("|");
    });
</script>
"""


class Framed(LocalApp):
    title: str = "Framed"
    text: str = "one"
    messages: dict[str, str] = Field(default_factory=dict)
    fill: bool = False

    @override
    def page(self) -> Page:
        frame = Frame(
            "Inner",
            "index.html",
            text=self.text,
            messages=self.messages,
            on_message=self.hear,
        )
        button = Button("Press", self.press)
        if self.fill:
            return Page(self.title, button, fill=frame)
        return Page(self.title, button, frame)

    def hear(self, text: str) -> None:
        if text == "bad":
            message = "Not this one."
            raise UserError(message)
        if text != "keep":
            self.text = text

    def press(self) -> None:
        self.title = "Pressed"


@contextmanager
def serve_framed(
    app: LocalApp, folder: Path, inner: str = INNER
) -> Generator[str]:
    files = folder / "framed"
    files.mkdir()
    (files / "index.html").write_text(inner)
    with serve_app(app, folder, folder / "framed.py") as url:
        yield url
