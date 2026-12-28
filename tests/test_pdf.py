"""Tests of the part that shows a PDF."""

import asyncio
import re
from collections.abc import AsyncGenerator, Mapping
from contextlib import asynccontextmanager
from io import BytesIO
from pathlib import Path
from typing import ClassVar, override

import pytest
from browsers import blank_page, in_each_browser, serve_app, shared
from PIL import Image
from playwright.async_api import Locator, Route, expect
from playwright.async_api import Page as Tab
from pydantic import ValidationError

from dreamland import Button, LocalApp, Page, Pdf, Section

RED = (1, 0, 0)
GREEN = (0, 1, 0)
BLUE = (0, 0, 1)
# Less than this much of a colour is nearly none. The viewer's grey has more.
DARK = 100
STATEMENT = "statements/May é #1.pdf"
# What a browser says of itself.
VIEWER = """Object.defineProperty(
    Navigator.prototype, "pdfViewerEnabled", {{ get: () => {0} }},
)"""
PHONE = """Object.defineProperty(
    Navigator.prototype, "userAgent", { get: () => "iPhone" },
)"""
TABLET = """
Object.defineProperty(
    Navigator.prototype, "userAgent", { get: () => "Macintosh" },
);
Object.defineProperty(
    Navigator.prototype, "maxTouchPoints", { get: () => 5 },
)"""
GONE = "(url) => fetch(url).then(() => false, () => true)"
READ = """async (frame) => {
    const answer = await fetch(frame.src);
    return [answer.headers.get("Content-Type"), await answer.text()];
}"""


def pdf(*colours: tuple[int, int, int]) -> bytes:
    # A PDF with a page in each colour.
    count = len(colours)
    kids = " ".join(f"{3 + 2 * index} 0 R" for index in range(count))
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {count} >>",
    ]
    for index, colour in enumerate(colours):
        draw = f"{' '.join(map(str, colour))} rg 0 0 300 400 re f"
        objects += [
            (
                "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 400] "
                f"/Contents {4 + 2 * index} 0 R >>"
            ),
            f"<< /Length {len(draw)} >>\nstream\n{draw}\nendstream",
        ]
    text = "%PDF-1.4\n"
    places = []
    for number, each in enumerate(objects, 1):
        places.append(f"{len(text):010} 00000 n \n")
        text += f"{number} 0 obj\n{each}\nendobj\n"
    size = len(objects) + 1
    table = f"xref\n0 {size}\n0000000000 65535 f \n{''.join(places)}"
    trailer = f"trailer\n<< /Size {size} /Root 1 0 R >>\n"
    return f"{text}{table}{trailer}startxref\n{len(text)}\n%%EOF\n".encode()


class Papers(LocalApp):
    """An app with a PDF from elsewhere on the computer, and one of its own."""

    more_files: ClassVar[Mapping[str, Path]] = {}

    first: int = 2
    changes: int = 0

    _made: bytes = pdf(BLUE)

    @override
    def page(self) -> Page:
        return Page(
            f"Changed {self.changes}",
            Button("Next", self.turn),
            Section("Statement", Pdf("Statement", STATEMENT, page=self.first)),
            Section("Refund", Pdf("Refund", self._made)),
        )

    def turn(self) -> None:
        self.first += 1

    def make(self, made: bytes) -> None:
        with self.change():
            self._made = made
            self.changes += 1


@pytest.fixture
def statement(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "elsewhere" / "may.pdf"
    path.parent.mkdir()
    path.write_bytes(pdf(RED, GREEN, BLUE))
    monkeypatch.setattr(Papers, "more_files", {STATEMENT: path})
    return path


@asynccontextmanager
async def papers(browser: str, url: str, *says: str) -> AsyncGenerator[Tab]:
    async with blank_page(browser) as tab:
        for script in says:
            await tab.add_init_script(script)
        await tab.goto(url)
        await expect(tab.get_by_role("heading", level=1)).to_be_visible()
        yield tab


async def address(frame: Locator) -> tuple[str, str]:
    # The address of a frame's PDF, and what comes after its #.
    source = await frame.get_attribute("src")
    assert source is not None
    url, _, rest = source.partition("#")
    return url, rest


@in_each_browser
@pytest.mark.usefixtures("statement")
def test_viewer(browser: str, tmp_path: Path) -> None:
    """The browser's viewer gets the PDF and the page to show first."""
    app = Papers()

    async def check() -> None:
        async with papers(browser, url, VIEWER.format("true")) as tab:
            statement = tab.locator("iframe[title=Statement]")
            refund = tab.locator("iframe[title=Refund]")
            kind, text = await statement.evaluate(READ)
            assert kind == "application/pdf"
            assert text.encode() == pdf(RED, GREEN, BLUE)
            before, rest = await address(statement)
            assert rest == "page=2&navpanes=0"
            assert (await address(refund))[1] == "page=1&navpanes=0"
            assert (await refund.evaluate(READ))[1].encode() == pdf(BLUE)
            await tab.get_by_role("button", name="Next").click()
            await expect(statement).to_have_attribute(
                "src", f"{before}#page=3&navpanes=0"
            )
            # A drawing with the same PDFs leaves the user where they are.
            await statement.evaluate("(frame) => { frame.dataset.old = '1' }")
            old, _ = await address(refund)
            app.make(pdf(RED))
            await expect(refund).not_to_have_attribute(
                "src", f"{old}#page=1&navpanes=0"
            )
            assert (await refund.evaluate(READ))[1].encode() == pdf(RED)
            await expect(statement).to_have_attribute("data-old", "1")
            # The page lets go of the old one.
            await tab.wait_for_function(GONE, arg=old)
            await expect(tab.get_by_text("Save the PDF")).to_have_count(0)

    with serve_app(app, tmp_path) as url:
        shared.run(check())


@in_each_browser
@pytest.mark.usefixtures("statement")
def test_no_viewer(browser: str, tmp_path: Path) -> None:
    """A browser without a viewer offers to save the PDF, on a phone too."""

    async def check() -> None:
        says = (VIEWER.format("false"), PHONE)
        async with papers(browser, url, *says) as tab:
            await expect(
                tab.get_by_text("This browser does not show PDFs.")
            ).to_have_count(2)
            await expect(tab.locator("iframe")).to_have_count(0)
            save = tab.get_by_role("button", name="Save the PDF")
            async with tab.expect_download() as waiting:
                await save.first.click()
            saved = await waiting.value
            assert saved.suggested_filename == "Statement.pdf"
            await saved.save_as(tmp_path / "saved.pdf")

    with serve_app(Papers(), tmp_path) as url:
        shared.run(check())
    assert (tmp_path / "saved.pdf").read_bytes() == pdf(RED, GREEN, BLUE)


@pytest.mark.usefixtures("statement")
@pytest.mark.parametrize(
    ("says", "frames"),
    [
        ((VIEWER.format("true"),), 2),
        ((VIEWER.format("true"), PHONE), 2),
        ((VIEWER.format("false"),), 0),
    ],
    ids=["viewer", "phone", "none"],
)
def test_slow_pdf(says: tuple[str, ...], frames: int, tmp_path: Path) -> None:
    """Nothing on the page moves when a PDF arrives."""

    async def check() -> None:
        async with papers("chromium", url, *says) as tab:
            free = asyncio.Event()

            async def wait(route: Route) -> None:
                await free.wait()
                await route.continue_()

            await tab.route("**/files/**", wait)
            await tab.route("**/held/**", wait)
            await tab.reload()
            await expect(tab.get_by_text("Refund")).to_be_visible()
            await expect(tab.get_by_role("status")).to_have_count(frames)
            await expect(tab.locator("iframe")).to_have_count(0)
            before = await tab.locator("main").bounding_box()
            free.set()
            await expect(tab.get_by_role("status")).to_have_count(0)
            await expect(tab.locator("iframe")).to_have_count(frames)
            await expect(tab.locator("button:disabled")).to_have_count(0)
            assert await tab.locator("main").bounding_box() == before

    with serve_app(Papers(), tmp_path) as url:
        shared.run(check())


@pytest.mark.parametrize("says", [PHONE, TABLET])
@pytest.mark.usefixtures("statement")
def test_one_page(says: str, tmp_path: Path) -> None:
    """An iPhone or iPad shows the first page, and the part says so."""

    async def check() -> None:
        async with papers("webkit", url, VIEWER.format("true"), says) as tab:
            await expect(tab.locator("iframe")).to_have_count(2)
            await expect(
                tab.get_by_text("Only the first page is shown here.")
            ).to_have_count(2)
            await expect(
                tab.get_by_role("button", name="Save the PDF")
            ).to_have_count(2)

    with serve_app(Papers(), tmp_path) as url:
        shared.run(check())


@in_each_browser
def test_no_pdf(browser: str, statement: Path, tmp_path: Path) -> None:
    """A missing file, or one that is no PDF, has an error in its place."""
    statement.unlink()
    app = Papers()

    async def check() -> None:
        async with papers(browser, url, VIEWER.format("true")) as tab:
            wrong = tab.get_by_role("alert")
            await expect(wrong).to_contain_text("Statement cannot be shown.")
            await wrong.get_by_role("button", name="Dismiss").click()
            await expect(wrong).to_have_count(0)
            refund = tab.locator("iframe[title=Refund]")
            await expect(refund).to_be_visible()
            app.make(b"<html>No PDF</html>")
            await expect(wrong).to_contain_text("Refund cannot be shown.")
            await expect(refund).to_have_count(0)
            app.make(pdf(GREEN))
            await expect(refund).to_be_visible()
            await expect(wrong).to_have_count(0)

    with serve_app(app, tmp_path) as url:
        shared.run(check())


async def middle(frame: Locator) -> tuple[int, ...]:
    # The colour in the middle of what a frame shows.
    with Image.open(BytesIO(await frame.screenshot())) as picture:
        colour = picture.convert("RGB").getpixel((
            picture.width // 2,
            picture.height // 2,
        ))
    assert isinstance(colour, tuple)
    return colour


@pytest.mark.mac
@pytest.mark.usefixtures("statement")
def test_pixels(tmp_path: Path) -> None:
    """Safari's engine on a Mac draws the page that the app asked for."""

    async def check() -> None:
        async with papers("webkit", url) as tab:
            statement = tab.locator("iframe[title=Statement]")
            for strong in (1, 2):
                # Each page has a frame of its own, and the old one goes away.
                here = re.compile(f"#page={strong + 1}&")
                await expect(statement).to_have_attribute("src", here)
                colour: tuple[int, ...] = (0, 0, 0)
                async with asyncio.timeout(20):
                    while (
                        colour.index(max(colour)) != strong
                        or min(colour) >= DARK
                    ):
                        await tab.wait_for_timeout(100)
                        colour = await middle(statement)
                await tab.get_by_role("button", name="Next").click()

    with serve_app(Papers(), tmp_path) as url:
        shared.run(check())


def test_impossible_pdf() -> None:
    """Pages count from 1, and another website's file cannot be read."""
    with pytest.raises(ValidationError, match="page"):
        Pdf("A", "a.pdf", page=0)
    with pytest.raises(ValidationError, match="file"):
        Pdf("A", "https://example.com/a.pdf")
