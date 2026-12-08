"""Tests of pictures."""

from pathlib import Path
from typing import override

import pytest
from browsers import blank_page, in_each_browser, serve_app, shared
from playwright.async_api import Page as Tab
from playwright.async_api import Route
from pydantic import ValidationError

from dreamland import List, LocalApp, Page, Picture, Section, Text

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
