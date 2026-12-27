"""Tests of the picture that the user paints on."""

import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from io import BytesIO
from pathlib import Path
from threading import Event

import pytest
from browsers import in_each_browser, open_tab, serve_app, shared
from PIL import Image
from playwright.async_api import FilePayload, Route, expect
from playwright.async_api import Page as Tab
from sample import Sample, run

from dreamland import (
    LocalApp,
    OpenPictureButton,
    PaintBox,
    Part,
    Text,
    UserError,
    session,
)

PAINT = Path(__file__).parents[1] / "examples" / "paint.py"
RED, GREEN = 1, 2
COLOURS = ("#ff0000", "#00c000")
# What the canvas holds for a pixel without paint and for a painted one.
CLEAR, SHOWN_RED, SHOWN_GREEN = [0, 0, 0, 0], [255, 0, 0, 255], [0, 192, 0, 255]
SIDE = 100
# The app of a test refuses this stroke.
REFUSED = 3
# Whole boxes, so the page takes it for a photo, but there is no picture in it.
HEIC = b"".join(
    (8 + len(content)).to_bytes(4) + name + content
    for name, content in [
        (b"ftyp", b"heic\0\0\0\0mif1heic"),
        (b"meta", b"what is where"),
        (b"mdat", b"pixels"),
    ]
)


def png(side: int = 200) -> bytes:
    file = BytesIO()
    Image.new("RGB", (side, side), "teal").save(file, "PNG")
    return file.getvalue()


def at(paint: bytes, x: int, y: int) -> int:
    return paint[y * SIDE + x]


async def loaded(tab: Tab, width: int = 200) -> None:
    image = tab.get_by_role("img", name="Cats")
    await expect(image).to_have_js_property("naturalWidth", width)


@asynccontextmanager
async def answered(tab: Tab) -> AsyncGenerator[None]:
    """Do something, and wait until the page shows the app's answer to it.

    A choice shows on the page at once, but a stroke started before the answer
    still has the old colour and the old brush.
    """
    async with tab.expect_response("**/send") as waiting:
        yield
    await (await waiting.value).finished()
    await tab.evaluate(
        "new Promise((drawn) => setTimeout(() => requestAnimationFrame(drawn)))"
    )


async def expect_pixel(tab: Tab, x: int, y: int, colour: list[int]) -> None:
    """Wait until the canvas has this colour at a pixel of the paint."""
    await tab.wait_for_function(
        """([x, y, wanted]) => {
            const context = document.querySelector("canvas").getContext("2d");
            const found = context.getImageData(x, y, 1, 1).data;
            return wanted.every((each, index) => each === found[index]);
        }""",
        arg=[x, y, colour],
    )


async def paint_line(tab: Tab, *places: tuple[float, float]) -> None:
    """Hold the mouse from the first place to the last, and let go.

    A place is a share of the picture's width and height, in percent.
    """
    box = await tab.locator("canvas").bounding_box()
    assert box is not None
    for index, (x, y) in enumerate(places):
        await tab.mouse.move(
            box["x"] + box["width"] * x / 100,
            box["y"] + box["height"] * y / 100,
        )
        if index == 0:
            await tab.mouse.down()
    await tab.mouse.up()


@in_each_browser
def test_paint(browser: str, tmp_path: Path) -> None:
    """The user paints with two colours, and rubs paint out."""
    kept = [b""]
    colour = [RED]
    picture = png()

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        def change(paint: bytes) -> None:
            app.hear("paint")
            kept[0] = paint

        return [
            # The picture has twice the width of the paint.
            PaintBox(
                "Cats",
                picture,
                size=(SIDE, SIDE),
                paint=kept[0],
                colours=COLOURS,
                colour=colour[0],
                brush=10,
                on_change=change,
            ),
            Text(f"heard {len(app.heard)}, colour {colour[0]}"),
        ]

    async def choose(tab: Tab, app: Sample, to: int) -> None:
        with app.change():
            colour[0] = to
        await expect(tab.get_by_text(f"colour {to}")).to_be_visible()

    async def check(tab: Tab, app: Sample) -> None:
        await loaded(tab)
        # Two moves far apart make one line without gaps.
        await paint_line(tab, (20, 50), (80, 50))
        await expect(tab.get_by_text("heard 1,")).to_be_visible()
        assert len(kept[0]) == SIDE * SIDE
        for x in range(20, 80):
            assert at(kept[0], x, 50) == RED
            # The brush is ten pixels wide.
            assert at(kept[0], x, 46) == RED
            assert at(kept[0], x, 43) == 0
        assert at(kept[0], 5, 50) == 0
        await expect_pixel(tab, 50, 50, SHOWN_RED)
        await expect_pixel(tab, 50, 30, CLEAR)

        # The same paint again changes nothing, so the app does not hear it.
        await paint_line(tab, (30, 50), (70, 50))
        await choose(tab, app, GREEN)
        await paint_line(tab, (50, 20), (50, 80))
        await expect(tab.get_by_text("heard 2,")).to_be_visible()
        assert at(kept[0], 50, 50) == GREEN
        assert at(kept[0], 30, 50) == RED
        await expect_pixel(tab, 50, 50, SHOWN_GREEN)

        await choose(tab, app, 0)
        # It may go beyond the picture.
        await paint_line(tab, (50, 50), (120, 50))
        await expect(tab.get_by_text("heard 3,")).to_be_visible()
        assert at(kept[0], 70, 50) == 0
        assert at(kept[0], 50, 30) == GREEN
        await expect_pixel(tab, 70, 50, CLEAR)

        # The app may change the paint too.
        with app.change():
            kept[0] = b""
        await expect_pixel(tab, 50, 30, CLEAR)

    run(browser, tmp_path, build, check)


@in_each_browser
def test_paint_while_answering(browser: str, tmp_path: Path) -> None:
    """Paint shows at once, and more can follow before the app answers."""
    free = Event()
    kept = [b""]

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        def change(paint: bytes) -> None:
            app.hear("paint")
            assert free.wait(60)
            if len(app.heard) == REFUSED:
                message = "No more."
                raise UserError(message)
            kept[0] = paint

        return [
            PaintBox(
                "Cats",
                png(),
                size=(SIDE, SIDE),
                paint=kept[0],
                colours=COLOURS,
                colour=RED,
                brush=10,
                on_change=change,
            ),
            Text(f"heard {len(app.heard)}"),
        ]

    async def check(tab: Tab, _: Sample) -> None:
        await loaded(tab)
        await paint_line(tab, (20, 20), (40, 20))
        await paint_line(tab, (20, 80), (40, 80))
        await expect_pixel(tab, 30, 20, SHOWN_RED)
        await expect_pixel(tab, 30, 80, SHOWN_RED)
        free.set()
        await expect(tab.get_by_text("heard 2")).to_be_visible()
        assert at(kept[0], 30, 20) == at(kept[0], 30, 80) == RED
        await expect_pixel(tab, 30, 20, SHOWN_RED)
        # The app refuses this one, so it goes back.
        await paint_line(tab, (70, 50), (80, 50))
        await expect(tab.get_by_role("alert")).to_contain_text("No more.")
        await expect_pixel(tab, 75, 50, CLEAR)
        await expect_pixel(tab, 30, 80, SHOWN_RED)

    run(browser, tmp_path, build, check)


@in_each_browser
def test_pointers(browser: str, tmp_path: Path) -> None:
    """Only one finger paints, and a cancelled stroke is undone."""
    kept = [b""]

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        def change(paint: bytes) -> None:
            app.hear("paint")
            kept[0] = paint

        return [
            PaintBox(
                "Cats",
                png(),
                size=(SIDE, SIDE),
                paint=kept[0],
                colours=COLOURS,
                colour=RED,
                brush=10,
                on_change=change,
            ),
            Text(f"heard {len(app.heard)}"),
        ]

    async def say(tab: Tab, *events: tuple[str, int, int, int]) -> None:
        await tab.locator("canvas").evaluate(
            """(canvas, events) => {
                // No real pointer has these numbers.
                canvas.setPointerCapture = () => {};
                const box = canvas.getBoundingClientRect();
                for (const [type, id, x, y] of events) {
                    canvas.dispatchEvent(new PointerEvent(type, {
                        pointerId: id, isPrimary: id === 1, bubbles: true,
                        clientX: box.left + box.width * x / 100,
                        clientY: box.top + box.height * y / 100,
                    }));
                }
            }""",
            events,
        )

    async def check(tab: Tab, app: Sample) -> None:
        await loaded(tab)
        await say(
            tab,
            ("pointerdown", 1, 20, 20),
            ("pointerdown", 2, 80, 80),
            ("pointermove", 2, 60, 80),
            ("pointerup", 2, 60, 80),
            ("pointercancel", 2, 60, 80),
            ("pointermove", 1, 40, 20),
            ("pointerup", 1, 40, 20),
        )
        await expect(tab.get_by_text("heard 1")).to_be_visible()
        assert at(kept[0], 30, 20) == RED
        assert at(kept[0], 70, 80) == 0
        await say(tab, ("pointerdown", 1, 50, 50), ("pointercancel", 1, 50, 50))
        await expect_pixel(tab, 50, 50, CLEAR)
        await expect_pixel(tab, 30, 20, SHOWN_RED)
        # The other buttons of a mouse do not paint.
        await tab.locator("canvas").click(button="right")
        assert app.heard == ["paint"]

    run(browser, tmp_path, build, check)


@in_each_browser
def test_other_picture_while_painting(browser: str, tmp_path: Path) -> None:
    """Paint on a picture that has gone does not reach the next one."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        side = 200 if app.text == "old" else 100
        return [
            PaintBox(
                "Cats",
                png(side),
                size=(side, side),
                paint=b"",
                colours=COLOURS,
                colour=RED,
                brush=10,
                on_change=lambda paint: app.hear(str(len(paint))),
            ),
            Text(f"heard {len(app.heard)}"),
        ]

    async def check(tab: Tab, app: Sample) -> None:
        await loaded(tab)
        box = await tab.locator("canvas").bounding_box()
        assert box is not None
        await tab.evaluate(
            """() => {
                window.dragged = 0;
                window.addEventListener("dragstart", (event) => {
                    if (!event.defaultPrevented) window.dragged += 1;
                });
            }"""
        )
        await tab.mouse.move(box["x"] + 20, box["y"] + 20)
        await tab.mouse.down()
        with app.change():
            app.text = "new"
        await loaded(tab, 100)
        await tab.mouse.move(box["x"] + 60, box["y"] + 60, steps=3)
        await tab.mouse.up()
        await expect_pixel(tab, 50, 50, CLEAR)
        await paint_line(tab, (20, 20), (40, 20))
        await expect(tab.get_by_text("heard 1")).to_be_visible()
        assert app.heard == [str(100 * 100)]
        assert await tab.evaluate("window.dragged") == 0

    run(browser, tmp_path, build, check)


@in_each_browser
def test_paint_that_comes_late(browser: str, tmp_path: Path) -> None:
    """The user paints once the paint is here, and sees if it is lost."""
    picture = png()

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        return [
            PaintBox(
                "Cats",
                picture,
                size=(SIDE, SIDE),
                paint=bytes([GREEN]) * SIDE * SIDE,
                colours=COLOURS,
                colour=RED,
                brush=10,
                on_change=lambda _: app.hear("paint"),
            ),
            Text(f"heard {len(app.heard)}"),
        ]

    async def check(tab: Tab, app: Sample) -> None:
        here = asyncio.Event()

        async def hold(route: Route) -> None:
            answer = await route.fetch()
            if await answer.body() != picture:
                await here.wait()
            await route.fulfill(response=answer)

        async def lose(route: Route) -> None:
            answer = await route.fetch()
            if await answer.body() != picture:
                await route.fulfill(status=404)
            else:
                await route.fulfill(response=answer)

        await tab.route("**/held/**", hold)
        await tab.reload()
        await loaded(tab)
        await paint_line(tab, (20, 20), (40, 20))
        here.set()
        await expect_pixel(tab, 30, 20, SHOWN_GREEN)
        assert app.heard == []
        await tab.unroute("**/held/**")
        await tab.route("**/held/**", lose)
        await tab.reload()
        problem = tab.get_by_role("alert")
        await expect(problem).to_contain_text(
            "The paint on Cats cannot be shown."
        )
        await problem.get_by_role("button", name="Dismiss").click()
        await expect(problem).to_have_count(0)

    run(browser, tmp_path, build, check)


@pytest.mark.parametrize(
    ("size", "paint", "colour", "brush", "wrong"),
    [
        ((0, 2), b"", 1, 1, "size"),
        ((2, 2), b"", 3, 1, "colour 3"),
        ((2, 2), b"", -1, 1, "colour -1"),
        ((2, 2), b"", 1, 0, "brush of 0"),
        ((2, 2), bytes(3), 1, 1, "does not fit"),
        ((2, 2), bytes([0, 1, 2, 3]), 1, 1, "does not fit"),
    ],
)
def test_wrong_paint_box(
    size: tuple[int, int], paint: bytes, colour: int, brush: float, wrong: str
) -> None:
    """A paint box that cannot be shown is refused at once."""
    with pytest.raises(ValueError, match=wrong):
        PaintBox(
            "Cats",
            "cats.png",
            size=size,
            paint=paint,
            colours=COLOURS,
            colour=colour,
            brush=brush,
            on_change=lambda _: None,
        )


def test_wrong_colour() -> None:
    """A colour needs six digits, as the page reads them."""
    with pytest.raises(ValueError, match="colours"):
        PaintBox(
            "Cats",
            "cats.png",
            size=(2, 2),
            paint=b"",
            colours=("red",),
            colour=1,
            brush=1,
            on_change=lambda _: None,
        )


@in_each_browser
def test_paint_example(
    browser: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The example opens a photo, paints on it and rubs the paint out."""
    monkeypatch.syspath_prepend(PAINT.parent)
    app = session.find(PAINT.stem)()
    assert isinstance(app, LocalApp)

    async def check() -> None:
        async with open_tab(browser, url) as tab:
            async with tab.expect_file_chooser() as waiting:
                await tab.get_by_role("button", name="Open a picture").click()
            bad = FilePayload(name="bad.heic", mimeType="", buffer=HEIC)
            await (await waiting.value).set_files(bad)
            refused = tab.get_by_role("alert")
            await expect(refused).to_contain_text("cannot read bad.heic")
            await refused.get_by_role("button", name="Dismiss").click()
            # Not with the button, as in `pick` of test_files.py.
            cats = FilePayload(name="Cats", mimeType="", buffer=png())
            await tab.locator("input[type=file]").set_input_files(cats)
            await loaded(tab)
            await expect(tab.get_by_text("0 red and 0 green")).to_be_visible()
            size = tab.get_by_role("slider", name="Size of the brush")
            await size.press("Home")
            await paint_line(tab, (20, 50), (60, 50))
            await expect(tab.get_by_text("0 green pixels")).to_be_visible()
            await expect(tab.get_by_text("0 red and")).to_have_count(0)
            async with answered(tab):
                await tab.get_by_role("radio", name="Eraser").click()
            async with answered(tab):
                await size.press("End")
            await paint_line(tab, (20, 50), (60, 50))
            await expect(tab.get_by_text("0 red and 0 green")).to_be_visible()

    with serve_app(app, tmp_path) as url:
        shared.run(check())


def test_stroke_on_the_photo_before(monkeypatch: pytest.MonkeyPatch) -> None:
    """The example leaves out a stroke that comes after the next photo."""
    monkeypatch.syspath_prepend(PAINT.parent)
    app = session.find(PAINT.stem)()

    def paint_box() -> PaintBox:
        page = app.page()
        return next(each for each in page.parts if isinstance(each, PaintBox))

    take = next(
        each.on_open
        for each in app.page().parts
        if isinstance(each, OpenPictureButton)
    )
    take("Cats", png())
    old = paint_box()
    take("Dogs", png(100))
    old.on_change(bytes([RED]) * 200 * 200)
    assert paint_box().paint == bytes(100 * 100)
    paint_box().on_change(bytes([RED]) * 100 * 100)
    assert paint_box().paint == bytes([RED]) * 100 * 100
