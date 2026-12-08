"""Tests of the graph example in real browsers.

The tests need the canvas that `sh examples/graph/copy.sh` copies from
element_51.
"""

import asyncio
import json
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from browsers import TIMEOUT, blank_page, in_each_browser, serve_app, shared
from playwright.async_api import Frame, FrameLocator, Page, expect

from dreamland import LocalApp, UserError, session
from dreamland.theme import Silver, Theme

APP = Path(__file__).parents[1] / "examples" / "graph.py"

type Point = tuple[float, float]

# The view starts at zoom 1 with no pan, so a point of a card is at the
# card's place plus the offset. Each card is 220 wide with a 28 high header.
# The last offset is between two rows, because a box to type in may have the
# colour of the empty canvas.
CARDS: list[Point] = [(40, 40), (340, 160)]
OFFSETS = [(10, 14), (110, 14), (210, 14), (110, 54)]
EMPTY = (5, 5)

# Whether every point of every card has a colour that is not the one of the
# empty canvas. Several points keep a dot of the background grid from passing
# for a card.
DRAWN = """([cards, offsets, empty]) => {
    const canvas = document.querySelector("#canvas");
    if (canvas === null) return false;
    const scale = canvas.width / canvas.getBoundingClientRect().width;
    const context = canvas.getContext("2d");
    const read = (x, y) =>
        context.getImageData(Math.round(x * scale), Math.round(y * scale), 1, 1)
            .data;
    const base = read(...empty);
    return cards.every(([x, y]) =>
        offsets.every(([dx, dy]) => {
            const pixel = read(x + dx, y + dy);
            return [0, 1, 2].some((i) => Math.abs(pixel[i] - base[i]) > 8);
        }),
    );
}"""

# Where the mouse takes hold of a card, from the card's corner.
HOLD = (110, 14)
# The ports: n1 has one input and one output, and n2 two inputs and one output.
N1_OUT = (252, 107)
N2_B = (348, 227)

# The middle of the first wire, which its curve passes through.
N2_A = (348, 201)
WIRE = ((N1_OUT[0] + N2_A[0]) / 2, (N1_OUT[1] + N2_A[1]) / 2)
# The colour of element_51's base theme for float.
FLOAT = "#edc27b"

# The colour of one point of the canvas, as "#rrggbb".
COLOUR = """([x, y]) => {
    const canvas = document.querySelector("#canvas");
    const scale = canvas.width / canvas.getBoundingClientRect().width;
    const pixel = canvas
        .getContext("2d")
        .getImageData(Math.round(x * scale), Math.round(y * scale), 1, 1).data;
    const hex = [...pixel].slice(0, 3).map((n) => n.toString(16));
    return "#" + hex.map((n) => n.padStart(2, "0")).join("");
}"""

MOVED = '{"id":"n1","node_type":"number","x":60.0,"y":340.0,"values":{}}'
LINKED = (
    '{"source":{"node":"n1","port":"out"},"target":{"node":"n2","port":"b"}}'
)


@pytest.fixture
def editor(monkeypatch: pytest.MonkeyPatch) -> LocalApp:
    monkeypatch.syspath_prepend(APP.parent)
    app = session.find("graph")
    assert issubclass(app, LocalApp)
    return app()


@pytest.fixture
def url(editor: LocalApp, tmp_path: Path) -> Iterator[str]:
    with serve_app(editor, tmp_path, APP) as address:
        yield address


@pytest.fixture
def data(tmp_path: Path) -> Path:
    return tmp_path / "data.json"


async def show(page: Page, url: str) -> None:
    await page.set_viewport_size({"width": 1280, "height": 1000})
    await page.goto(url)
    heading = page.get_by_role("heading", name="Graph")
    await expect(heading).to_be_visible(timeout=TIMEOUT)


async def inner(page: Page) -> Frame:
    handle = await page.locator("iframe").element_handle()
    assert handle is not None
    frame = await handle.content_frame()
    assert frame is not None
    return frame


def canvas(page: Page) -> FrameLocator:
    return page.frame_locator("iframe[title='Canvas']")


async def has_nodes(page: Page, count: int) -> None:
    items = canvas(page).locator("#graph-tree > [role=treeitem]")
    await expect(items).to_have_count(count, timeout=TIMEOUT)


async def draws(page: Page, cards: list[Point]) -> None:
    """Wait until the canvas shows a card at each place."""
    frame = await inner(page)
    await frame.wait_for_function(
        DRAWN, arg=[cards, OFFSETS, EMPTY], timeout=TIMEOUT
    )


def saved(data: Path) -> str:
    return data.read_text(encoding="utf-8") if data.exists() else ""


async def keeps(data: Path, text: str, *, times: int = 1) -> None:
    """Wait until the saved graph has the text that many times."""

    def wait() -> None:
        end = time.monotonic() + TIMEOUT / 1000
        while saved(data).count(text) != times:
            assert time.monotonic() < end, saved(data)
            time.sleep(0.05)

    await asyncio.to_thread(wait)


async def on_page(page: Page, point: Point) -> Point:
    box = await page.locator("iframe").bounding_box()
    assert box is not None
    return box["x"] + point[0], box["y"] + point[1]


async def click(page: Page, point: Point, *, right: bool = False) -> None:
    await page.mouse.click(
        *await on_page(page, point), button="right" if right else "left"
    )


async def drag(
    page: Page, start: Point, end: Point, *, drop: bool = True
) -> None:
    await page.mouse.move(*await on_page(page, start))
    await page.mouse.down()
    await page.mouse.move(*await on_page(page, end), steps=5)
    if drop:
        await page.mouse.up()


async def drag_card(
    page: Page, start: Point, end: Point, *, drop: bool = True
) -> None:
    points = [(x + HOLD[0], y + HOLD[1]) for x, y in (start, end)]
    await drag(page, *points, drop=drop)


@in_each_browser
def test_page(browser: str, url: str) -> None:
    """The page has the heading, the button and the frame."""

    async def check() -> None:
        async with blank_page(browser) as page:
            await show(page, url)
            button = page.get_by_role("button", name="Start over")
            await expect(button).to_be_visible()
            await expect(page.locator("iframe")).to_have_attribute(
                "title", "Canvas"
            )

    shared.run(check())


@in_each_browser
def test_canvas(browser: str, url: str) -> None:
    """The canvas has both nodes and draws them, and lets the user run them."""

    async def check() -> None:
        async with blank_page(browser) as page:
            await show(page, url)
            inside = canvas(page)
            await has_nodes(page, 2)
            await draws(page, CARDS)
            await expect(inside.locator("#run")).to_be_visible()
            await expect(inside.locator("#app-menu-button")).not_to_be_visible()
            await expect(inside.locator("#error")).not_to_be_visible()

    shared.run(check())


@in_each_browser
def test_edits(browser: str, url: str, data: Path) -> None:
    """Python keeps a drag and a new link, also after a reload."""

    async def check() -> None:
        async with blank_page(browser) as page:
            await show(page, url)
            await draws(page, CARDS)
            await drag(page, N1_OUT, N2_B)
            await keeps(data, LINKED)
            await drag_card(page, CARDS[0], (60, 340))
            await keeps(data, MOVED)
            await keeps(data, LINKED)
            await page.reload()
            await draws(page, [(60, 340), CARDS[1]])
            # Nothing is typed into a linked input, so it has no box.
            fields = canvas(page).locator("#fields input")
            await expect(fields).to_have_count(1)

    shared.run(check())


@in_each_browser
def test_refused(
    browser: str, url: str, data: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A move that Python refuses goes back, and only the page says why."""

    def refuse(_app: LocalApp, _text: str) -> None:
        message = "Not there."
        raise UserError(message)

    async def check() -> None:
        async with blank_page(browser) as page:
            await show(page, url)
            await draws(page, CARDS)
            await drag_card(page, CARDS[0], (60, 340))
            alert = page.get_by_role("alert")
            await expect(alert).to_contain_text("Not there.")
            await draws(page, CARDS)
            assert not saved(data)
            await expect(canvas(page).locator("#error")).not_to_be_visible()

    monkeypatch.setattr("graph.Editor.hear", refuse)
    shared.run(check())


@in_each_browser
def test_colours(browser: str, url: str) -> None:
    """The canvas has the theme's colours, and a wire the one of its type."""
    theme = Theme()

    async def check() -> None:
        async with blank_page(browser) as page:
            await show(page, url)
            await draws(page, CARDS)
            frame = await inner(page)
            header = (CARDS[0][0] + 150, CARDS[0][1] + 5)
            row = (CARDS[0][0] + 110, CARDS[0][1] + 54)
            points = [EMPTY, header, row, WIRE]
            colours = [await frame.evaluate(COLOUR, each) for each in points]
            assert colours == [
                theme.page_dark,
                theme.button_light,
                theme.page,
                FLOAT,
            ]

    shared.run(check())


@in_each_browser
def test_light(browser: str, url: str, data: Path) -> None:
    """The canvas changes its colours, and keeps its edits and selection."""
    points = [EMPTY, (CARDS[1][0] + 150, CARDS[1][1] + 5)]
    moved = (40, 340)

    async def check() -> None:
        async with blank_page(browser) as page:
            await show(page, url)
            await draws(page, CARDS)
            await drag_card(page, CARDS[0], moved)
            await keeps(data, '"x":40.0,"y":340.0')
            await click(page, (moved[0] + HOLD[0], moved[1] + HOLD[1]))
            frame = await inner(page)
            for theme in (Silver(), Theme()) * 2:
                if isinstance(theme, Silver):
                    await page.emulate_media(color_scheme="light")
                else:
                    await page.emulate_media(color_scheme="dark")
                for point, colour in zip(
                    points, [theme.page_dark, theme.button_light], strict=True
                ):
                    await frame.wait_for_function(
                        f"(at) => ({COLOUR})(at) === '{colour}'", arg=point
                    )
                # A part of the canvas's page that is not drawn.
                label = canvas(page).locator("#auto-run-label")
                await expect(label).to_have_css("--menu-text", theme.text)
            await draws(page, [moved, CARDS[1]])
            await page.keyboard.press("Delete")
            await has_nodes(page, 1)

    shared.run(check())


@in_each_browser
def test_nodes_and_values(browser: str, url: str, data: Path) -> None:
    """Nodes can be added and deleted, links deleted and values typed."""
    empty_spot = (40, 340)

    async def check() -> None:
        async with blank_page(browser) as page:
            await show(page, url)
            await draws(page, CARDS)
            inside = canvas(page)

            await click(page, empty_spot, right=True)
            await inside.locator("#menu-tree [data-node-type=number]").click()
            await keeps(data, '"id":"n3","node_type":"number"')
            await has_nodes(page, 3)

            field = inside.get_by_label("value of node n1")
            await field.fill("2.5")
            await field.press("Enter")
            await keeps(data, '"values":{"value":2.5}')

            await click(page, WIRE)
            await page.keyboard.press("Delete")
            await keeps(data, '"links":[]')

            await page.reload()
            await has_nodes(page, 3)
            await expect(field).to_have_value("2.5")
            await expect(inside.get_by_label("a of node n2")).to_be_visible()

            # Emptying the box takes the value away.
            await field.fill("")
            await field.press("Enter")
            await keeps(data, "2.5", times=0)

            # A node goes with its links.
            await drag(page, N1_OUT, N2_B)
            await keeps(data, LINKED)
            await click(page, (CARDS[0][0] + HOLD[0], CARDS[0][1] + HOLD[1]))
            await page.keyboard.press("Delete")
            await keeps(data, '"id":"n1"', times=0)
            await keeps(data, '"links":[]')
            await page.reload()
            await has_nodes(page, 2)

    shared.run(check())


@in_each_browser
def test_start_over(browser: str, url: str, data: Path) -> None:
    """Start over brings the first graph back, and Undo the changed one."""

    async def check() -> None:
        async with blank_page(browser) as page:
            await show(page, url)
            await draws(page, CARDS)
            moved = [(60, 340), CARDS[1]]
            await drag_card(page, CARDS[0], moved[0])
            await keeps(data, MOVED)
            await page.get_by_role("button", name="Start over").click()
            await draws(page, CARDS)
            await keeps(data, MOVED, times=0)
            await page.get_by_role("button", name="Undo").click()
            await draws(page, moved)
            await keeps(data, MOVED)
            await expect(page.get_by_role("status")).not_to_be_visible()
            # The canvas still works after it was redrawn.
            await drag_card(page, moved[0], CARDS[0])
            await keeps(data, MOVED, times=0)
            await draws(page, CARDS)

            # Undo does not drop what was changed after Start over.
            await page.get_by_role("button", name="Start over").click()
            await drag_card(page, CARDS[0], moved[0])
            await keeps(data, MOVED)
            await page.get_by_role("button", name="Undo").click()
            await expect(page.get_by_role("alert")).to_contain_text(
                "the graph has changed since."
            )
            await keeps(data, MOVED)
            await draws(page, moved)

    shared.run(check())


@in_each_browser
def test_two_tabs(browser: str, url: str, data: Path) -> None:
    """A change in another tab shows, and does not end a drag in this one."""

    async def check() -> None:
        async with blank_page(browser) as page:
            await show(page, url)
            await draws(page, CARDS)
            other = await page.context.new_page()
            await show(other, url)
            await draws(other, CARDS)

            await page.bring_to_front()
            await drag_card(page, CARDS[0], (60, 340), drop=False)
            await drag_card(other, CARDS[1], (600, 160))
            # The card follows the mouse while the other one jumps.
            await draws(page, [(60, 340), (600, 160)])
            await page.mouse.up()
            await keeps(data, MOVED)
            await keeps(data, '"x":600.0,"y":160.0')
            await draws(other, [(60, 340), (600, 160)])
            await expect(page.get_by_role("alert")).to_have_count(0)

    shared.run(check())


# Keeps the results of runs that the canvas gets.
LISTEN = """() => {
    window.results = [];
    addEventListener("message", ({ data }) => {
        const message = typeof data === "string" ? JSON.parse(data) : {};
        if (message.op === "run_result") window.results.push(message);
    });
}"""
# How each result came, as in "part n1=1 n2=skipped".
RESULTS = """() => window.results.map(({ outcomes, partial }) =>
    [partial ? "part" : "end", ...outcomes.map(
        (each) => `${each.node}=${each.outputs.out ?? each.status}`,
    )].join(" "))"""


@in_each_browser
def test_run(browser: str, url: str) -> None:
    """Results come one after the other, and the selected node stays so."""

    async def check() -> None:
        async with blank_page(browser) as page:
            await show(page, url)
            await draws(page, CARDS)
            frame = await inner(page)
            await frame.evaluate(LISTEN)
            await click(page, (CARDS[1][0] + HOLD[0], CARDS[1][1] + HOLD[1]))
            run = canvas(page).locator("#run")
            await run.click()
            await expect(run).to_have_text("Running")
            await frame.wait_for_function("() => window.results.length > 0")
            assert await frame.evaluate(RESULTS) == ["part n1=1"]
            await expect(run).to_have_text("Run")
            results = ["part n1=1", "part n2=1", "end n1=1 n2=1"]
            assert await frame.evaluate(RESULTS) == results

            # A second run with the same results ends too.
            await run.click()
            await expect(run).to_have_text("Running")
            await expect(run).to_have_text("Run")
            assert await frame.evaluate(RESULTS) == [*results, *results]

            await page.keyboard.press("Delete")
            await has_nodes(page, 1)
            left = canvas(page).locator("#graph-tree > [data-node=n1]")
            await expect(left).to_have_count(1)

    shared.run(check())


@in_each_browser
def test_edit_ends_run(
    browser: str, url: str, editor: LocalApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    """After an edit, no results of the old graph come in."""
    pause = f"{type(editor).__module__}.PAUSE"
    # On a busy computer, the edit may take longer than the usual pause.
    monkeypatch.setattr(pause, 3)

    async def check() -> None:
        async with blank_page(browser) as page:
            await show(page, url)
            await draws(page, CARDS)
            frame = await inner(page)
            await frame.evaluate(LISTEN)
            run = canvas(page).locator("#run")
            await run.click()
            await frame.wait_for_function("() => window.results.length > 0")
            field = canvas(page).get_by_label("value of node n1")
            await field.fill("2.5")
            await field.press("Enter")
            await expect(run).to_have_text("Run")
            await page.wait_for_timeout(4000)
            assert await frame.evaluate(RESULTS) == ["part n1=1", "end"]
            monkeypatch.setattr(pause, 0.5)

            # A node that fails says so.
            await field.fill("1e308")
            await field.press("Enter")
            await drag(page, N1_OUT, N2_B)
            await run.click()
            await expect(run).to_have_text("Running")
            await expect(run).to_have_text("Run")
            results = await frame.evaluate(RESULTS)
            assert results[-1] == "end n1=1e+308 n2=error"

    shared.run(check())


GONE = '{"node":"n9","port":"out"}'
OUT = '{"node":"n1","port":"out"}'
TAKEN = '{"node":"n2","port":"a"}'


@pytest.mark.parametrize(
    ("edit", "error"),
    [
        (
            '"add_node","id":"n1","node_type":"add","x":0,"y":0',
            "There already is a node n1.",
        ),
        ('"move_node","id":"n9","x":0,"y":0', "There is no node n9."),
        ('"delete_node","id":"n9"', "There is no node n9."),
        (
            f'"add_link","source":{GONE},"target":{TAKEN}',
            "There is no node n9.",
        ),
        (f'"add_link","source":{OUT},"target":{GONE}', "There is no node n9."),
        (
            f'"add_link","source":{OUT},"target":{TAKEN}',
            "n2.a is already linked.",
        ),
        (
            (
                '"add_link","source":{"node":"n2","port":"out"},'
                '"target":{"node":"n1","port":"value"}'
            ),
            "Nodes cannot need each other.",
        ),
        (
            f'"delete_link","source":{GONE},"target":{TAKEN}',
            "That link is already gone.",
        ),
        (
            '"set_value","node":"n9","port":"a","value":1',
            "There is no node n9.",
        ),
    ],
)
def test_impossible_edit(
    edit: str, error: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An edit that does not fit the graph is refused and changes nothing."""
    monkeypatch.syspath_prepend(APP.parent)
    editor = session.start("graph", None)
    before = json.loads(editor.reply())
    # Call 1 is the frame's, after the one of Start over.
    event = session.Event(call=1, text=f'{{"kind":{edit}}}')
    after = json.loads(editor.send(event.model_dump_json()))
    assert not after["accepted"]
    assert [message["text"] for message in after["messages"]] == [error]
    assert after["data"] == before["data"]
