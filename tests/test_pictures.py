"""Tests of pictures."""

from functools import partial
from io import BytesIO
from pathlib import Path
from typing import override

import pytest
from browsers import blank_page, in_each_browser, open_tab, serve_app, shared
from PIL import Image
from playwright.async_api import Page as Tab
from playwright.async_api import Request, Route, expect
from pydantic import ValidationError
from sample import Sample, run

from dreamland import (
    Button,
    List,
    LocalApp,
    Page,
    Part,
    Picture,
    Question,
    Section,
    Text,
)

EXAMPLE = Path(__file__).parents[1] / "examples" / "videos"
WIDTH = 320
WEB = "https://pictures.example/a.png"


class Pictures(LocalApp):
    @override
    def page(self) -> Page:
        return Page(
            "Pictures",
            Section("Large", Picture("Large", "in/a #1.png")),
            List([
                (Picture("Small", "in/a #1.png", kind="small"), Text("Row")),
                (Picture("From the web", WEB, kind="small"), Text("Row")),
                (Picture("Missing", "none.png", kind="small"), Text("Row")),
            ]),
        )


async def width(tab: Tab, label: str) -> int:
    # It is 0 if the file is missing.
    picture = tab.get_by_role("img", name=label, exact=True)
    await picture.scroll_into_view_if_needed()
    await picture.evaluate(
        "each => each.complete || "
        "new Promise((done) => { each.onload = each.onerror = done; })"
    )
    found = await picture.evaluate("each => each.naturalWidth")
    assert isinstance(found, int)
    return found


@in_each_browser
def test_pictures(browser: str, tmp_path: Path) -> None:
    """Pictures come from the app's own folder or from the web."""
    files = tmp_path / "pictures" / "in"
    files.mkdir(parents=True)
    content = (EXAMPLE / "cats.png").read_bytes()
    (files / "a #1.png").write_bytes(content)
    referrers: list[str | None] = []

    async def answer(route: Route) -> None:
        referrers.append(await route.request.header_value("referer"))
        await route.fulfill(body=content, content_type="image/png")

    async def check() -> None:
        async with blank_page(browser) as tab:
            await tab.route(WEB, answer)
            await tab.goto(url)
            for label in ("Large", "Small", "From the web"):
                assert await width(tab, label) == WIDTH
            assert await width(tab, "Missing") == 0
            for label in ("Small", "From the web", "Missing"):
                box = await tab.get_by_role("img", name=label).bounding_box()
                assert box is not None
                assert (box["width"], box["height"]) == (96, 54)

    with serve_app(Pictures(), tmp_path, tmp_path / "pictures.py") as url:
        shared.run(check())
    # The website does not hear which app shows its picture.
    assert referrers == [None]


@pytest.mark.parametrize("file", ["", "http://a/b.png", "file:///a", "data:a"])
def test_mistakes(file: str) -> None:
    """A picture is a file of the app, or has a safe web address."""
    with pytest.raises(ValidationError):
        Picture("Label", file)


# How often the page asks for the bytes: at first, and once they change.
ONCE, TWICE = 1, 2


def png(width: int) -> bytes:
    file = BytesIO()
    Image.new("RGB", (width, 8), "purple").save(file, "PNG")
    return file.getvalue()


@in_each_browser
def test_picture_of_bytes(browser: str, tmp_path: Path) -> None:
    """The page shows the app's bytes, and gets them once until they change."""
    first, second = png(10), png(20)
    content = [first]

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        def change(to: bytes) -> None:
            content[0] = to

        # Before the picture, so that its place on the page changes.
        more = [Text(word) for word in app.heard]
        return [
            Button("Say", partial(app.hear, "said")),
            Button("Same", lambda: change(bytes(bytearray(content[0])))),
            Button("Change", lambda: change(second)),
            *more,
            Picture("Held", content[0]),
        ]

    async def check(tab: Tab, _: Sample) -> None:
        asked: list[str] = []

        def note(request: Request) -> None:
            if "/held/" in request.url:
                asked.append(request.url)

        tab.on("request", note)
        await tab.reload()
        shown = tab.get_by_role("img", name="Held")
        await expect(shown).to_have_js_property("naturalWidth", 10)
        address = await shown.get_attribute("src")
        await tab.get_by_role("button", name="Say").click()
        await expect(tab.get_by_text("said", exact=True)).to_be_visible()
        await tab.get_by_role("button", name="Same").click()
        await tab.get_by_role("button", name="Say").click()
        await expect(tab.get_by_text("said", exact=True)).to_have_count(2)
        await expect(shown).to_have_attribute("src", address or "")
        assert len(asked) == ONCE
        await tab.get_by_role("button", name="Change").click()
        await expect(shown).to_have_js_property("naturalWidth", 20)
        assert len(asked) == TWICE

    run(browser, tmp_path, build, check)


class Tall(LocalApp):
    over: bool = False

    @override
    def page(self) -> Page:
        file = BytesIO()
        Image.new("RGB", (900, 1200), "purple").save(file, "PNG")
        picture = Picture("Tall", file.getvalue())
        if not self.over:
            return Page("Tall", Section("Photo", picture))
        close = Button("Close", self.close)
        question = Question("Photo", (close,), picture, on_cancel=self.close)
        return Page("Tall", over=question)

    def close(self) -> None:
        self.over = False


@in_each_browser
@pytest.mark.parametrize("over", [False, True])
def test_tall_picture(browser: str, tmp_path: Path, *, over: bool) -> None:
    """A tall picture fits into the window and keeps its shape."""

    async def check() -> None:
        async with open_tab(browser, url) as tab:
            shown = tab.get_by_role("img", name="Tall")
            await expect(shown).to_have_js_property("naturalHeight", 1200)
            for height in (850, 600):
                await tab.set_viewport_size({"width": 1400, "height": height})
                box = await shown.bounding_box()
                assert box is not None
                # The window over the page ends above the bottom.
                end = 0.88 * height if over else height
                assert height / 3 < box["height"]
                assert box["y"] + box["height"] < end
                shape = box["width"] / box["height"]
                assert shape == pytest.approx(3 / 4, abs=0.01)
            if over:
                await tab.get_by_role("button", name="Close").click()
                await expect(tab.get_by_role("dialog")).to_have_count(0)

    with serve_app(Tall(over=over), tmp_path) as url:
        shared.run(check())


@in_each_browser
def test_lost_picture(browser: str, tmp_path: Path) -> None:
    """The page says so if it cannot get the bytes of a picture."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [Picture("Cat", png(10))]

    async def check(tab: Tab, _: Sample) -> None:
        await tab.route("**/held/*", lambda route: route.fulfill(status=404))
        await tab.reload()
        problem = tab.get_by_role("alert")
        await expect(problem).to_contain_text("Cat cannot be shown.")
        await problem.get_by_role("button", name="Dismiss").click()
        await expect(problem).to_have_count(0)

    run(browser, tmp_path, build, check)
