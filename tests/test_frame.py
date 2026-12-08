"""Tests of the frame part in real browsers."""

import socket
from io import BytesIO
from pathlib import Path
from typing import TYPE_CHECKING

from browsers import TIMEOUT, blank_page, in_each_browser, serve, shared
from PIL import Image
from playwright.async_api import expect

from dreamland import Frame

if TYPE_CHECKING:
    from dreamland.parts import Calls

# The page is near black. Opaque white is 255 in each channel.
LIGHTEST_DARK = 100

APP = """
from typing import override

from dreamland import App, Button, Frame, Page, UserError


class Counter(App):
    presses: int = 0
    word: str = "hello <b>there</b>"

    @override
    def page(self) -> Page:
        return Page(
            f"Pressed {self.presses}",
            Button("Press", self.press),
            Button("Reset", self.reset),
            Frame(
                "Inner page",
                "inner/index.html",
                text=self.word,
                on_message=self.hear,
            ),
        )

    def hear(self, word: str) -> None:
        if word == "rude":
            raise UserError("Not that word")
        self.word = word

    def reset(self) -> None:
        self.word = "reset"

    def press(self) -> None:
        self.presses += 1
"""

# The counter of loads is in the session storage, which a frame that loads
# again shares with the one before. Frames of one origin in one tab share it,
# so a frame that is made again would count 2, not 1.
INNER = """<!doctype html>
<p id="out"></p>
<script>
    const loads = Number(sessionStorage.getItem("loads") ?? 0) + 1;
    sessionStorage.setItem("loads", loads);
    const texts = [];
    const show = () => {
        const all = texts.join("|");
        out.textContent = `loads ${loads}, messages ${texts.length}: ${all}`;
    };
    addEventListener("message", (event) => {
        texts.push(event.data);
        show();
    });
    show();
</script>
"""


def counter_app(folder: Path) -> Path:
    """Write the test app and its inner page into the folder.

    Returns
    -------
    Path
        The path of the app's file.
    """
    app = folder / "counter.py"
    app.write_text(APP)
    (folder / "counter" / "inner").mkdir(parents=True)
    (folder / "counter" / "inner" / "index.html").write_text(INNER)
    return app


def test_json() -> None:
    """The web page gets the fields of a frame under their names."""
    heard: list[str] = []
    calls: Calls = []
    frame = Frame("Inner", "a/b.html", text="hi", on_message=heard.append)
    assert frame.model_dump(context=calls) == {
        "part": "frame",
        "title": "Inner",
        "file": "a/b.html",
        "text": "hi",
        "messages": (),
        "on_message": 0,
    }
    calls[0]("hello")
    assert heard == ["hello"]


@in_each_browser
def test_frame(browser: str, tmp_path: Path) -> None:
    """The frame has its title, gets its text, and stays after a new drawing."""
    app = counter_app(tmp_path)

    async def check(port: int) -> None:
        async with blank_page(browser) as page:
            await page.goto(f"http://localhost:{port}")
            frame = page.locator("iframe")
            await expect(frame).to_have_attribute(
                "title", "Inner page", timeout=TIMEOUT
            )
            await expect(frame).to_have_attribute(
                "src", "files/inner/index.html"
            )
            inside = page.frame_locator("iframe[title='Inner page']")
            text = "loads 1, messages 1: hello <b>there</b>"
            await expect(inside.locator("#out")).to_have_text(text)
            await page.get_by_role("button", name="Press").click()
            heading = page.get_by_role("heading", name="Pressed 1")
            await expect(heading).to_be_visible()
            await page.get_by_role("button", name="Press").click()
            await expect(
                page.get_by_role("heading", name="Pressed 2")
            ).to_be_visible()
            await expect(inside.locator("#out")).to_have_text(text)

    with serve(app) as port:
        shared.run(check(port))


@in_each_browser
def test_messages(browser: str, tmp_path: Path) -> None:
    """The app hears the frame, and the frame hears what became of it."""
    app = counter_app(tmp_path)

    async def check(port: int) -> None:
        async with blank_page(browser) as page:
            await page.goto(f"http://localhost:{port}")
            out = page.frame_locator("iframe").locator("#out")

            async def ask(word: str) -> None:
                await out.evaluate(
                    "(_, word) => parent.postMessage(word)", word
                )

            first = "hello <b>there</b>"
            await expect(out).to_have_text(
                f"loads 1, messages 1: {first}", timeout=TIMEOUT
            )
            # An accepted word does not come back.
            await ask("kind")
            heard = f"{first}|true"
            await expect(out).to_have_text(f"loads 1, messages 2: {heard}")
            await ask("rude")
            heard += "|false|kind"
            await expect(out).to_have_text(f"loads 1, messages 4: {heard}")
            await expect(page.get_by_role("alert")).to_contain_text(
                "Not that word"
            )
            await page.get_by_role("button", name="Reset").click()
            heard += "|reset"
            await expect(out).to_have_text(f"loads 1, messages 5: {heard}")
            # A message from the page itself, not from its frame, is no word.
            await page.evaluate("postMessage('stranger', location.origin)")
            await page.get_by_role("button", name="Press").click()
            await expect(
                page.get_by_role("heading", name="Pressed 1")
            ).to_be_visible()
            await expect(out).to_have_text(f"loads 1, messages 5: {heard}")
            await page.reload()
            await expect(out).to_have_text(
                "loads 2, messages 1: reset", timeout=TIMEOUT
            )

    with serve(app) as port:
        shared.run(check(port))


@in_each_browser
def test_missed_change(browser: str, tmp_path: Path) -> None:
    """A word on top of old data only brings the frame up to date."""
    app = counter_app(tmp_path)

    async def check(port: int) -> None:
        async with blank_page(browser) as page:
            await page.goto(f"http://localhost:{port}")
            out = page.frame_locator("iframe").locator("#out")
            heard = "hello <b>there</b>"
            await expect(out).to_have_text(
                f"loads 1, messages 1: {heard}", timeout=TIMEOUT
            )

            async def ask(word: str) -> None:
                await out.evaluate(
                    "(_, word) => parent.postMessage(word)", word
                )

            await ask("kind")
            heard += "|true"
            await expect(out).to_have_text(f"loads 1, messages 2: {heard}")
            # A tab hears only of what other tabs save, so it misses this.
            await page.evaluate("""() => {
                const key = "dreamland:counter";
                localStorage[key] = localStorage[key].replace("kind", "missed");
            }""")
            await ask("late")
            heard += "|false|missed"
            await expect(out).to_have_text(f"loads 1, messages 4: {heard}")
            await ask("late")
            heard += "|true"
            await expect(out).to_have_text(f"loads 1, messages 5: {heard}")

    with serve(app) as port:
        shared.run(check(port))


@in_each_browser
def test_early_message(browser: str, tmp_path: Path) -> None:
    """A frame that has not loaded yet gets an answer too."""
    app = counter_app(tmp_path)
    inner = tmp_path / "counter" / "inner" / "index.html"

    async def check(port: int) -> None:
        async with blank_page(browser) as page:
            # The page's own load may wait for the frame's.
            await page.goto(f"http://localhost:{port}", wait_until="commit")
            out = page.frame_locator("iframe").locator("#out")
            await expect(out).to_have_text(
                "loads 1, messages 1: true", timeout=TIMEOUT
            )

    # Nothing answers at this port, so the image never loads, nor the frame.
    # Playwright's own way to hold a request makes Chromium sometimes fail to
    # load Pyodide.
    with socket.create_server(("127.0.0.1", 0)) as silent:
        never = f"http://127.0.0.1:{silent.getsockname()[1]}/never.png"
        inner.write_text(
            f"{INNER}<script>parent.postMessage('kind')</script>"
            f"<img src='{never}'>"
        )
        with serve(app) as port:
            shared.run(check(port))


@in_each_browser
def test_frame_background(browser: str, tmp_path: Path) -> None:
    """An inner page without a background shows the dark page, not white."""
    app = counter_app(tmp_path)

    async def check(port: int) -> None:
        async with blank_page(browser) as page:
            await page.goto(f"http://localhost:{port}")
            inside = page.frame_locator("iframe[title='Inner page']")
            await expect(inside.locator("#out")).to_have_text(
                "loads 1, messages 1: hello <b>there</b>", timeout=TIMEOUT
            )
            image = Image.open(
                BytesIO(await page.locator("iframe").screenshot())
            )
            pixel = image.convert("RGB").getpixel((
                image.width // 2,
                image.height // 2,
            ))
            assert isinstance(pixel, tuple)
            assert max(pixel) < LIGHTEST_DARK

    with serve(app) as port:
        shared.run(check(port))
