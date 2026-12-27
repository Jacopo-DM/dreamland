"""Tests of pictures."""

import asyncio
import re
from functools import partial
from io import BytesIO
from pathlib import Path
from re import Pattern
from threading import Event
from typing import override

import pytest
from browsers import blank_page, in_each_browser, open_tab, serve_app, shared
from PIL import Image
from playwright.async_api import Page as Tab
from playwright.async_api import Request, Route, expect
from pydantic import TypeAdapter, ValidationError
from sample import Sample, run

from dreamland import (
    Button,
    CropBox,
    List,
    LocalApp,
    Page,
    Part,
    Picture,
    Question,
    Section,
    Text,
    UserError,
    session,
)

EXAMPLE = Path(__file__).parents[1] / "examples" / "videos"
FILM = Path(__file__).parents[1] / "examples" / "film.py"
WIDTH = 320
WEB = "https://pictures.example/a.png"
# The app of a test refuses a crop that starts here.
LEFTMOST = 0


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
                size = (box["width"], box["height"])
                assert size == pytest.approx((96, 54), abs=0.01)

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


@in_each_browser
def test_late_pictures(browser: str, tmp_path: Path) -> None:
    """Pictures show too if each comes only after the app has the next one."""
    width = [10]
    seen, done = Event(), Event()

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        return [Picture("Film", png(width[0])), Text(app.text)]

    def play(app: Sample) -> None:
        while not seen.wait(0.1):
            width[0] += 1
            app.redraw()
        width[0] = 5
        app.redraw()
        done.set()

    async def late(route: Route) -> None:
        await asyncio.sleep(0.3)
        await route.continue_()

    async def check(tab: Tab, app: Sample) -> None:
        shown = tab.get_by_role("img", name="Film")
        await expect(shown).to_have_js_property("naturalWidth", 10)
        await tab.route("**/held/*", late)
        app.in_background(partial(play, app))
        try:
            await tab.wait_for_function(
                "document.querySelector('.picture').naturalWidth > 12",
                timeout=5000,
            )
        finally:
            seen.set()
        # The last one shows in the end.
        await expect(shown).to_have_js_property("naturalWidth", 5)
        assert done.is_set()

    run(browser, tmp_path, build, check)


@in_each_browser
def test_film(
    browser: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The example's picture changes after Play, and stays after Pause."""
    monkeypatch.syspath_prepend(FILM.parent)
    app = session.find(FILM.stem)()
    assert isinstance(app, LocalApp)

    async def check() -> None:
        async with open_tab(browser, url) as tab:
            shown = tab.get_by_role("img", name="Hills")
            await expect(shown).to_have_js_property("naturalWidth", 1200)
            for _ in range(2):
                before = await shown.get_attribute("src") or ""
                await tab.get_by_role("button", name="Play").click()
                await expect(shown).not_to_have_attribute("src", before)
                await tab.get_by_role("button", name="Pause").click()
                play = tab.get_by_role("button", name="Play")
                await expect(play).to_be_visible()
                # The one that it was drawing may still come.
                await tab.wait_for_timeout(300)
                last = await shown.get_attribute("src") or ""
                await tab.wait_for_timeout(300)
                await expect(shown).to_have_attribute("src", last)

    with serve_app(app, tmp_path) as url:
        shared.run(check())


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


async def drag(tab: Tab, name: str, x: int, y: int) -> None:
    """Drag one part of the frame, and let go while the mouse still moves."""
    place = await tab.get_by_role("button", name=name).bounding_box()
    assert place is not None
    middle_x = place["x"] + place["width"] / 2
    middle_y = place["y"] + place["height"] / 2
    await tab.mouse.move(middle_x, middle_y)
    await tab.mouse.down()
    await tab.mouse.move(middle_x + x, middle_y + y, steps=3)
    await tab.mouse.up()


@in_each_browser
def test_crop_box(browser: str, tmp_path: Path) -> None:
    """The user drags the frame, a corner or an edge, or uses the keys."""
    file = BytesIO()
    Image.new("RGB", (200, 200), "teal").save(file, "PNG")
    picture = file.getvalue()

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        def change(*edges: int) -> None:
            app.hear(str(edges))
            if edges[0] == LEFTMOST:
                message = "Not so far."
                raise UserError(message)
            crop[0] = edges[0], edges[1], edges[2], edges[3]

        return [
            CropBox(
                # Twice the size of the file, as for a smaller copy.
                "Cats",
                picture,
                size=(400, 400),
                crop=crop[0],
                on_change=change,
            ),
            Text(f"heard {len(app.heard)}"),
        ]

    crop = [(100, 100, 300, 300)]

    async def check(tab: Tab, app: Sample) -> None:
        box = tab.get_by_role("group", name="Cats")
        image = box.get_by_role("img", name="Cats")
        await expect(image).to_have_js_property("naturalWidth", 200)

        for name, x, y, edges in [
            ("Whole frame", 10, -5, (120, 90, 320, 290)),
            ("Top left corner", -10, 5, (100, 100, 320, 290)),
            # An edge moves only its own way.
            ("Right edge", -10, 40, (100, 100, 300, 290)),
            ("Bottom edge", 30, 5, (100, 100, 300, 300)),
            # Beyond the picture, it stops there and keeps its size.
            ("Whole frame", 90, 90, (200, 200, 400, 400)),
            # One edge stops before the other, so that the frame, 30 pixels
            # wide on the screen, can still be dragged.
            ("Bottom right corner", -190, -190, (200, 200, 260, 260)),
            ("Whole frame", 5, 0, (210, 200, 270, 260)),
            ("Right edge", 5, 0, (210, 200, 280, 260)),
        ]:
            heard = len(app.heard)
            await drag(tab, name, x, y)
            said = tab.get_by_text(f"heard {heard + 1}", exact=True)
            await expect(said).to_be_visible()
            assert app.heard[-1] == str(edges)
        corner = box.get_by_role("button", name="Bottom right corner")
        await corner.press("Shift+ArrowRight")
        await expect(tab.get_by_text("heard 9")).to_be_visible()
        await corner.press("ArrowDown")
        await expect(tab.get_by_text("heard 10")).to_be_visible()
        assert app.heard[-1] == "(210, 200, 290, 261)"
        # A click without a move says nothing.
        await drag(tab, "Whole frame", 0, 0)
        # The app refuses this one, and the frame goes back.
        frame = box.get_by_role("button", name="Whole frame")
        before = await frame.bounding_box()
        await drag(tab, "Left edge", -150, 0)
        await expect(tab.get_by_role("alert")).to_contain_text("Not so far.")
        assert await frame.bounding_box() == before
        assert app.heard[-1] == "(0, 200, 290, 261)"

    run(browser, tmp_path, build, check)


@in_each_browser
def test_crop_while_answering(browser: str, tmp_path: Path) -> None:
    """The last place counts, also while the app is still at one before."""
    file = BytesIO()
    Image.new("RGB", (200, 200), "teal").save(file, "PNG")
    picture = file.getvalue()
    free = Event()
    crop = [(50, 50, 150, 150)]

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        def change(*edges: int) -> None:
            app.hear(str(edges))
            assert free.wait(60)
            crop[0] = edges[0], edges[1], edges[2], edges[3]

        return [
            CropBox(
                "Cats", picture, size=(200, 200), crop=crop[0], on_change=change
            ),
            Text(f"now {crop[0]}, heard {len(app.heard)}"),
        ]

    async def check(tab: Tab, app: Sample) -> None:
        image = tab.get_by_role("img", name="Cats")
        await expect(image).to_have_js_property("naturalWidth", 200)
        frame = tab.get_by_role("button", name="Whole frame")
        await drag(tab, "Whole frame", 30, 0)
        # Neither a click nor a press elsewhere says it again.
        await drag(tab, "Whole frame", 0, 0)
        await tab.get_by_text("heard 0").click()
        await drag(tab, "Whole frame", -30, 0)
        await frame.press("ArrowDown")
        await frame.press("ArrowUp")
        free.set()
        said = "now (50, 50, 150, 150), heard 4"
        await expect(tab.get_by_text(said)).to_be_visible()
        assert app.heard == [
            "(80, 50, 180, 150)",
            "(50, 50, 150, 150)",
            "(50, 51, 150, 151)",
            "(50, 50, 150, 150)",
        ]
        # The browser may tell of the last move only with the release, and a
        # second finger has no say.
        await frame.evaluate(
            """button => {
                const say = (type, id, x) => button.dispatchEvent(
                    new PointerEvent(type, {
                        pointerId: id, clientX: x, isPrimary: id === 1,
                        bubbles: true,
                    }));
                // No real pointer has these numbers.
                button.setPointerCapture = () => {};
                say("pointerdown", 1, 100);
                say("pointermove", 1, 110);
                say("pointerdown", 2, 300);
                say("pointermove", 2, 350);
                say("pointerup", 2, 350);
                say("pointerup", 1, 120);
            }"""
        )
        said = "now (70, 50, 170, 150), heard 5"
        await expect(tab.get_by_text(said)).to_be_visible()
        # The arrows do nothing during a drag, and a cancelled drag is undone.
        before = await frame.bounding_box()
        await frame.evaluate(
            """button => {
                const say = (type, x) => button.dispatchEvent(
                    new PointerEvent(type, {
                        pointerId: 1, clientX: x, isPrimary: true,
                        bubbles: true,
                    }));
                say("pointerdown", 100);
                say("pointermove", 120);
                for (const type of ["keydown", "keyup"]) {
                    button.dispatchEvent(new KeyboardEvent(
                        type, { key: "ArrowDown", bubbles: true }));
                }
                say("pointercancel", 120);
            }"""
        )
        assert await frame.bounding_box() == before
        assert app.heard[-1] == "(70, 50, 170, 150)"

    run(browser, tmp_path, build, check)


@in_each_browser
def test_refused_crop(browser: str, tmp_path: Path) -> None:
    """The frame goes back, also after a click on it before the answer."""
    file = BytesIO()
    Image.new("RGB", (200, 200), "teal").save(file, "PNG")
    picture = file.getvalue()
    free = Event()

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        def refuse(*edges: int) -> None:
            app.hear(str(edges))
            assert free.wait(60)
            message = "Not there"
            raise UserError(message)

        return [
            CropBox(
                "Cats",
                picture,
                size=(200, 200),
                crop=(50, 50, 150, 150),
                on_change=refuse,
            )
        ]

    async def check(tab: Tab, app: Sample) -> None:
        image = tab.get_by_role("img", name="Cats")
        await expect(image).to_have_js_property("naturalWidth", 200)
        frame = tab.get_by_role("button", name="Whole frame")
        before = await frame.bounding_box()
        await drag(tab, "Whole frame", 30, 0)
        # The same edges again, first by keys that the user holds together.
        await tab.keyboard.down("ArrowRight")
        await tab.keyboard.down("ArrowLeft")
        await tab.keyboard.up("ArrowRight")
        await tab.keyboard.up("ArrowLeft")
        await drag(tab, "Whole frame", 0, 0)
        free.set()
        await expect(tab.get_by_text("Not there")).to_be_visible()
        await tab.get_by_role("button", name="Dismiss").click()
        await expect(tab.get_by_role("alert")).to_have_count(0)
        # The error above the picture may have moved it down.
        after = await frame.bounding_box()
        assert before is not None
        assert after is not None
        assert after["x"] == before["x"]
        assert app.heard == ["(80, 50, 180, 150)"]

    run(browser, tmp_path, build, check)


@in_each_browser
def test_other_picture_during_drag(browser: str, tmp_path: Path) -> None:
    """A drag that began on another picture, or never moved, says nothing."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        side, crop = {
            "old": (200, (50, 50, 150, 150)),
            "smaller": (100, (10, 10, 90, 90)),
            "cropped": (100, (0, 0, 60, 60)),
        }[app.text]
        file = BytesIO()
        Image.new("RGB", (side, side), "teal").save(file, "PNG")
        return [
            CropBox(
                "Cats",
                file.getvalue(),
                size=(side, side),
                crop=crop,
                on_change=lambda *edges: app.hear(str(edges)),
            ),
            Text(f"heard {len(app.heard)}"),
        ]

    async def check(tab: Tab, app: Sample) -> None:
        image = tab.get_by_role("img", name="Cats")
        await expect(image).to_have_js_property("naturalWidth", 200)
        frame = tab.get_by_role("button", name="Whole frame")
        # The frame can move away under the mouse, which is then on the picture.
        await tab.evaluate(
            """() => {
                window.dragged = 0;
                window.addEventListener("dragstart", (event) => {
                    if (!event.defaultPrevented) window.dragged += 1;
                });
            }"""
        )

        async def press() -> None:
            place = await frame.bounding_box()
            assert place is not None
            await tab.mouse.move(place["x"] + 40, place["y"] + 40)
            await tab.mouse.down()

        def left(share: int) -> Pattern[str]:
            return re.compile(rf"left: {share}%")

        await press()
        with app.change():
            app.text = "smaller"
        await expect(image).to_have_js_property("naturalWidth", 100)
        await expect(frame.locator("..")).to_have_attribute("style", left(10))
        await tab.mouse.move(300, 300, steps=2)
        await tab.mouse.up()
        await press()
        with app.change():
            app.text = "cropped"
        await expect(frame.locator("..")).to_have_attribute("style", left(0))
        await tab.mouse.up()
        # A real drag still counts, and shows that nothing else came before.
        await drag(tab, "Whole frame", 10, 0)
        await expect(tab.get_by_text("heard 1")).to_be_visible()
        assert app.heard == ["(10, 0, 70, 60)"]
        assert await tab.evaluate("window.dragged") == 0

    run(browser, tmp_path, build, check)


@in_each_browser
def test_crop_before_the_picture(browser: str, tmp_path: Path) -> None:
    """A drag counts only once the picture gives the frame its size."""
    file = BytesIO()
    Image.new("RGB", (200, 200), "teal").save(file, "PNG")

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        return [
            CropBox(
                "Cats",
                file.getvalue(),
                size=(200, 200),
                crop=(0, 0, 200, 200),
                on_change=lambda *edges: app.hear(str(edges)),
            ),
            Text(f"heard {len(app.heard)}"),
        ]

    async def check(tab: Tab, app: Sample) -> None:
        here = asyncio.Event()

        async def hold(route: Route) -> None:
            await here.wait()
            await route.continue_()

        await tab.route("**/held/**", hold)
        await tab.reload()
        await drag(tab, "Top left corner", 50, 50)
        here.set()
        image = tab.get_by_role("img", name="Cats")
        await expect(image).to_have_js_property("naturalWidth", 200)
        await drag(tab, "Top left corner", 50, 50)
        await expect(tab.get_by_text("heard 1")).to_be_visible()
        assert app.heard == ["(50, 50, 200, 200)"]

    run(browser, tmp_path, build, check)


@pytest.mark.parametrize("size", [(120, 90), (3000, 150), (90, 3000)])
@in_each_browser
def test_place_of_a_picture(
    browser: str, tmp_path: Path, size: tuple[int, int]
) -> None:
    """The page keeps a place for a picture until it arrives."""
    file = BytesIO()
    Image.new("RGB", size, "teal").save(file, "PNG")
    folder = tmp_path / "app"
    folder.mkdir()
    (folder / "a.png").write_bytes(file.getvalue())
    crop = (0, 0, *size)

    class Late(LocalApp):
        @override
        def page(self) -> Page:
            return Page(
                "Late",
                Section("File", Picture("File", "a.png")),
                Section("Bytes", Picture("Bytes", file.getvalue())),
                Section(
                    "Crop",
                    CropBox(
                        "Crop", "a.png", size=size, crop=crop, on_change=print
                    ),
                ),
                Section("Missing", Picture("Missing", "none.png")),
                Text("The end"),
            )

    async def heights(tab: Tab) -> list[float]:
        found = await tab.get_by_role("img").evaluate_all(
            "all => all.map(each => each.getBoundingClientRect().height)"
        )
        return TypeAdapter(list[float]).validate_python(found)

    async def check() -> None:
        here = asyncio.Event()

        async def hold(route: Route) -> None:
            await here.wait()
            await route.continue_()

        async with blank_page(browser) as tab:
            await tab.route(re.compile(r"/held/|a.png"), hold)
            await tab.goto(url)
            await expect(tab.get_by_text("The end")).to_be_visible()
            before = await heights(tab)
            here.set()
            pictures = tab.get_by_role("img")
            for index in range(3):
                picture = pictures.nth(index)
                await picture.scroll_into_view_if_needed()
                await expect(picture).to_have_js_property(
                    "naturalWidth", size[0]
                )
            await expect(tab.locator(".waiting")).to_have_count(0)
            after = await heights(tab)
        assert min(after[:3]) > 0
        assert before[:3] == pytest.approx(after[:3], abs=0.6)

    with serve_app(Late(), tmp_path, tmp_path / "app.py") as url:
        shared.run(check())


@in_each_browser
def test_crop_keys_of_the_app(browser: str, tmp_path: Path) -> None:
    """An arrow key moves the frame that has the focus, not the app."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        return [
            CropBox(
                "Cats",
                "cats.png",
                size=(200, 200),
                crop=(50, 50, 150, 150),
                on_change=lambda *edges: app.hear(str(edges)),
            ),
            Button("Next", lambda: app.hear("next"), key="ArrowRight"),
            Text(f"heard {len(app.heard)}"),
        ]

    async def check(tab: Tab, app: Sample) -> None:
        await tab.keyboard.press("ArrowRight")
        await expect(tab.get_by_text("heard 1")).to_be_visible()
        await tab.get_by_role("button", name="Right edge").press("ArrowRight")
        await expect(tab.get_by_text("heard 2")).to_be_visible()
        assert app.heard == ["next", "(50, 50, 151, 150)"]

    run(browser, tmp_path, build, check)


@in_each_browser
def test_crop_of_missing_picture(browser: str, tmp_path: Path) -> None:
    """The user can dismiss the error, which the frame does not cover."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        return [
            CropBox(
                "Cats",
                app.text.encode(),
                size=(9, 9),
                crop=(0, 0, 9, 9),
                on_change=print,
            )
        ]

    async def check(tab: Tab, app: Sample) -> None:
        await tab.route("**/held/**", lambda route: route.abort())
        app.text = "new"
        await tab.reload()
        problem = tab.get_by_role("alert")
        await expect(problem).to_contain_text("Cats cannot be shown.")
        await problem.get_by_role("button", name="Dismiss").click()
        await expect(problem).to_have_count(0)

    run(browser, tmp_path, build, check)


@in_each_browser
def test_place_of_missing_bytes(browser: str, tmp_path: Path) -> None:
    """The page keeps no place for a picture whose bytes do not come."""
    file = BytesIO()
    Image.new("RGB", (300, 200)).save(file, "PNG")

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [Picture("Cats", file.getvalue())]

    async def check(tab: Tab, _: Sample) -> None:
        await tab.route("**/held/**", lambda route: route.abort())
        await tab.reload()
        await expect(tab.get_by_role("alert")).to_be_visible()
        await expect(tab.locator(".waiting")).to_have_count(0)

    run(browser, tmp_path, build, check)


@pytest.mark.parametrize(
    "crop",
    [(-1, 0, 5, 5), (0, 0, 11, 5), (5, 0, 5, 5), (0, 6, 5, 5), (0, 0, 5, 9)],
)
def test_impossible_crop(crop: tuple[int, int, int, int]) -> None:
    """The frame holds at least one pixel, and only those of the picture."""
    with pytest.raises(ValueError, match="cannot show"):
        CropBox("A", "a.png", size=(10, 8), crop=crop, on_change=print)
