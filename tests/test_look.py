"""Tests of the parts that look 237 is made of."""

import asyncio
import re
from functools import partial
from io import BytesIO
from itertools import pairwise
from pathlib import Path
from threading import Event

import pytest
from browsers import in_each_browser, open_tab, serve_app, shared, stop_clock
from PIL import Image
from playwright.async_api import Page as Tab
from playwright.async_api import ViewportSize, expect
from pydantic import ValidationError
from sample import Sample, run

from dreamland import (
    BarChart,
    Bullets,
    Button,
    Checkbox,
    Choice,
    Code,
    CropBox,
    Dropdown,
    Fold,
    Heading,
    LineChart,
    Link,
    LinkGroup,
    LocalApp,
    Menu,
    Number,
    NumberBox,
    Page,
    Panel,
    Part,
    Plot,
    PlotLine,
    ProgressBar,
    Question,
    Search,
    Section,
    Sidebar,
    Slider,
    Status,
    Table,
    Text,
    TextBox,
    UserError,
    session,
)

EXAMPLE = Path(__file__).parents[1] / "examples" / "look.py"
TABLET: ViewportSize = {"width": 800, "height": 900}
DESK: ViewportSize = {"width": 1400, "height": 1000}
# How long a number box waits after an arrow was last let go, in ms.
SETTLE = 300
# Shorter than that, so it passes between presses that count as one row.
MOMENT = 200
# Longer than the time after which an arrow that is held goes on, in ms.
HOLD = 600
MOST = 10
# Shorter than the time in which the app drops a second press, in ms.
SOON = 400
# On a busy Mac, two quick presses of a key can come far apart. With this, their
# time only passes when the test calls `later`. The listeners come before those
# of the page.
TIMES = """
    let now = 1000;
    window.later = (time) => now += time;
    for (const kind of ["keydown", "click"]) addEventListener(kind, (e) =>
        Object.defineProperty(e, "timeStamp", { value: now }), true);
"""
# The limit of the sidebar's width.
WIDEST = 300
# The width of the folded one.
FOLDED = "67px"
PHONE: ViewportSize = {"width": 390, "height": 844}
# The least width and height of what a finger taps.
FINGER = 44
FITS = "width => document.documentElement.scrollWidth === width"


@in_each_browser
def test_cards(browser: str, tmp_path: Path) -> None:
    """Cards take turns with the colours, whatever is in them."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [
            (Number("Left", "3", icon="check"), Number("Right", "x")),
            Text("in no section"),
            (
                Section("A", Number("Inside", "7"), wide=True),
                Section("B", kind="read"),
            ),
            *(Section(f"C{number}") for number in range(3)),
        ]

    async def check(tab: Tab, _: Sample) -> None:
        await tab.set_viewport_size(DESK)
        looks = [
            "number read small card blue",
            "number read small card emerald",
            "card purple",
            "card use blue wide",
            "card read gold small",
            "card use emerald",
            "card use ruby",
            "card use purple",
        ]
        await expect(tab.locator(".card")).to_have_class(looks)
        right = tab.get_by_role("group", name="Right")
        await expect(right.locator("svg")).to_have_count(0)
        # Each card has another colour.
        colours = await tab.locator("h2").evaluate_all(
            "all => all.map(h => getComputedStyle(h.parentElement)"
            ".getPropertyValue('--jewel'))"
        )
        assert len(set(colours)) == len(colours)
        tops = await tab.locator(".row .card").evaluate_all(
            "all => all.map(card => card.getBoundingClientRect().top)"
        )
        assert tops[0] == tops[1] < tops[2] == tops[3]

    run(browser, tmp_path, build, check)


@in_each_browser
def test_new_card(browser: str, tmp_path: Path) -> None:
    """What the user typed stays when a card comes above it."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        new = [Section(text) for text in app.heard]
        row = (
            Section("A", TextBox("In A", on_enter=app.hear, button="Go")),
            Section("B"),
        )
        box = Section("C", TextBox("In C", on_enter=app.hear, button="Go"))
        return [
            *new,
            tuple(new),
            row,
            box,
            Button("Add", lambda: app.hear("x")),
        ]

    async def check(tab: Tab, _: Sample) -> None:
        boxes = [tab.get_by_role("textbox", name=f"In {at}") for at in "AC"]
        for box in boxes:
            await box.fill("typed")
        await tab.get_by_role("button", name="Add").click()
        new = tab.get_by_role("heading", name="x")
        await expect(new).to_have_count(2)
        for box in boxes:
            await expect(box).to_have_value("typed")

    run(browser, tmp_path, build, check)


@in_each_browser
def test_controls(browser: str, tmp_path: Path) -> None:
    """The app hears what the user chooses, and can refuse it."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        def slide(value: float) -> None:
            app.hear(str(value))
            if value == MOST:
                message = "Too much."
                raise UserError(message)
            app.text = str(value)

        chosen = app.heard[-1] if app.heard[-1:] in (["a"], ["b"]) else "a"
        value = float(app.text) if app.text != "old" else 2.0
        return [
            Text(f"heard {len(app.heard)}"),
            Choice(
                "Tabs", "ab", chosen=chosen, on_choose=app.hear, kind="tabs"
            ),
            Choice(
                "List",
                {"a": "Ay", "b": "Bee"},
                chosen=chosen,
                on_choose=app.hear,
            ),
            Slider("Rate", value, high=10, step=0.5, on_change=slide),
            Slider("Stuck", 1, low=1, high=1, on_change=slide),
            Checkbox(
                "Auto",
                checked=False,
                on_change=lambda on: app.hear(f"auto {on}"),
                kind="switch",
            ),
            Button("Off", lambda: app.hear("off"), enabled=False, key="o"),
            Button("On", lambda: app.hear("on"), key="Mod+j"),
            Menu(
                "More",
                Button("Copy", lambda: app.hear("copy"), key="Shift+Mod+c"),
                Button("Throw", lambda: app.hear("throw"), kind="delete"),
            ),
        ]

    async def check(tab: Tab, app: Sample) -> None:
        tabs = tab.get_by_role("radiogroup", name="Tabs")
        await tabs.get_by_role("radio", name="b").click()
        bee = tab.get_by_role("radio", name="Bee")
        await expect(bee).to_be_checked()
        # It says nothing to the app when it cannot be pressed.
        await tab.keyboard.press("o")
        await tab.keyboard.press("ControlOrMeta+j")
        await tab.get_by_role("switch", name="Auto").click()
        rate = tab.get_by_role("slider", name="Rate")
        await rate.focus()
        await rate.press("ArrowRight")
        await expect(tab.locator("output").first).to_have_text("2.5")
        await rate.press("End")
        await expect(tab.get_by_role("alert")).to_contain_text("Too much.")
        await expect(rate).to_have_value("2.5")
        # Every error has its own Copy button, which would hide the menu's.
        alert = tab.get_by_role("alert")
        await expect(alert.get_by_role("button", name="Copy")).to_be_visible()
        await alert.get_by_role("button", name="Dismiss").click()
        copy = tab.get_by_role("button", name="Copy")
        await expect(copy).to_be_hidden()
        await tab.get_by_role("button", name="More").click()
        await expect(copy).to_have_text(re.compile(r"Shift\+(Cmd|Ctrl)\+C"))
        await tab.keyboard.press("Escape")
        await expect(copy).to_be_hidden()
        await tab.get_by_role("button", name="More").click()
        await tab.get_by_role("button", name="Throw").click()
        await expect(copy).to_be_hidden()
        await tab.keyboard.press("Shift+ControlOrMeta+c")
        await expect(tab.get_by_text("heard 7")).to_be_visible()
        assert app.heard == [
            "b",
            "on",
            "auto True",
            "2.5",
            "10.0",
            "throw",
            "copy",
        ]

    run(browser, tmp_path, build, check)


@in_each_browser
def test_number_box(browser: str, tmp_path: Path) -> None:
    """The app gets each number once, within the limits and on a step."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        def change(value: float) -> None:
            app.hear(str(value))
            if value == MOST:
                message = "Too much."
                raise UserError(message)
            app.text = str(value)

        value = float(app.text) if app.text != "old" else 2.0
        return [
            Text(f"heard {len(app.heard)}"),
            NumberBox("Rate", value, high=10, step=0.1, on_change=change),
            Button("Off", lambda: app.hear("off"), key="o"),
        ]

    async def check(tab: Tab, app: Sample) -> None:
        rate = tab.get_by_role("spinbutton", name="Rate")
        higher = tab.get_by_role("button", name="Raise Rate")
        lower = tab.get_by_role("button", name="Lower Rate")
        await expect(rate).to_have_value("2")
        await stop_clock(tab)
        # Enter, and then leaving the box, says it once.
        await rate.fill("3.14")
        await rate.press("Enter")
        await expect(tab.get_by_text("heard 1")).to_be_visible()
        await expect(rate).to_have_value("3.1")
        await rate.blur()
        # A row of presses gives only the last number.
        for arrow in (higher, higher, higher, lower):
            await arrow.click()
            await tab.clock.run_for(MOMENT)
        await expect(rate).to_have_value("3.3")
        await tab.clock.run_for(SETTLE)
        await expect(tab.get_by_text("heard 2")).to_be_visible()
        for key in ("ArrowDown", "ArrowUp", "ArrowUp"):
            await rate.press(key)
            await tab.clock.run_for(MOMENT)
        await tab.clock.run_for(SETTLE)
        await expect(tab.get_by_text("heard 3")).to_be_visible()
        # An empty box and an unchanged number say nothing.
        await rate.fill("")
        await rate.blur()
        await expect(rate).to_have_value("3.4")
        await rate.fill("3.4")
        await rate.blur()
        await rate.fill("-5")
        await rate.blur()
        await expect(tab.get_by_text("heard 4")).to_be_visible()
        await expect(rate).to_have_value("0")
        await expect(lower).to_be_disabled()
        # The app refuses this one, and the box shows the old number again.
        await rate.fill("99")
        await rate.press("Enter")
        await expect(tab.get_by_role("alert")).to_contain_text("Too much.")
        await expect(rate).to_have_value("0")
        await tab.get_by_role("button", name="Dismiss").click()
        assert app.heard == ["3.1", "3.3", "3.4", "0.0", "10.0"]

    run(browser, tmp_path, build, check)


@in_each_browser
def test_number_box_order(browser: str, tmp_path: Path) -> None:
    """What the user does next comes after the number, also in a slow app."""
    free = Event()

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        numbers = {"A": 7.0, "B": 7.0}
        for each in app.heard:
            name, _, value = each.partition(" ")
            if value:
                numbers[name] = float(value)

        def change(name: str, value: float) -> None:
            assert free.wait(60)
            app.hear(f"{name} {value}")

        return [
            Text(f"heard {len(app.heard)}"),
            *(
                NumberBox(
                    name,
                    value,
                    high=10,
                    step=3,
                    on_change=partial(change, name),
                )
                for name, value in numbers.items()
            ),
            Button("Save", lambda: app.hear("save")),
        ]

    async def check(tab: Tab, app: Sample) -> None:
        one = tab.get_by_role("spinbutton", name="A")
        two = tab.get_by_role("spinbutton", name="B")
        save = tab.get_by_role("button", name="Save")
        higher = tab.get_by_role("button", name="Raise A")
        await stop_clock(tab)
        # The app is busy with the 10, so going back to the 7 is a change.
        await one.fill("10")
        await one.press("Enter")
        await one.fill("7")
        await one.press("Enter")
        free.set()
        await expect(tab.get_by_text("heard 2")).to_be_visible()
        await expect(one).to_have_value("7")
        # Save comes after the arrow.
        await higher.click()
        await save.click()
        await higher.click()
        await save.click()
        await expect(one).to_have_value("10")
        # From a limit that is on no step, it goes to the step beside it.
        await tab.get_by_role("button", name="Lower A").click()
        await expect(one).to_have_value("9")
        # The arrow of one box finishes the other.
        await one.fill("3")
        await tab.get_by_role("button", name="Lower B").click()
        await expect(two).to_be_focused()
        await expect(two).to_have_value("6")
        await save.click()
        # It goes on while the user holds it, and the app gets the last number.
        await tab.get_by_role("button", name="Lower B").hover()
        await tab.mouse.down()
        await tab.clock.run_for(HOLD)
        await expect(two).to_have_value("0")
        await tab.mouse.up()
        await save.click()
        # Control and a press open a menu on a Mac, so nothing goes on.
        await tab.get_by_role("button", name="Raise B").dispatch_event(
            "pointerdown", {"button": 0, "ctrlKey": True, "pointerId": 1}
        )
        await tab.clock.run_for(HOLD)
        await expect(two).to_have_value("0")
        # The page draws no answer during a press, whose end a timer tells it.
        await tab.clock.resume()
        await expect(tab.get_by_text("heard 11")).to_be_visible()
        assert app.heard == [
            "A 10.0",
            "A 7.0",
            "A 9.0",
            "save",
            "A 10.0",
            "save",
            "A 3.0",
            "B 6.0",
            "save",
            "B 0.0",
            "save",
        ]

    run(browser, tmp_path, build, check)


def test_number_box_on_a_phone(tmp_path: Path) -> None:
    """A tap on an arrow is one step, and does not open the keyboard."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        value = float(app.heard[-1]) if app.heard else 5
        return [
            NumberBox("Rate", value, on_change=lambda new: app.hear(str(new))),
            NumberBox("Other", 5, on_change=print),
        ]

    async def check(tab: Tab, app: Sample) -> None:
        phone = await (await shared.browser("chromium")).new_context(
            viewport=PHONE, is_mobile=True, has_touch=True
        )
        async with phone:
            page = await phone.new_page()
            await page.goto(tab.url)
            other = page.get_by_role("spinbutton", name="Other")
            await other.tap()
            await expect(other).to_be_focused()
            higher = page.get_by_role("button", name="Raise Rate")
            await stop_clock(page)
            box = await higher.bounding_box()
            assert box
            assert min(box["width"], box["height"]) >= FINGER
            await higher.tap()
            await expect(other).not_to_be_focused()
            rate = page.get_by_role("spinbutton", name="Rate")
            await expect(rate).not_to_be_focused()
            await page.clock.run_for(MOMENT)
            await higher.tap()
            await expect(rate).to_have_value("7")
            await page.clock.run_for(SETTLE)
            await expect(tab.get_by_label("Rate").first).to_have_value("7")
        assert app.heard == ["7.0"]

    run("chromium", tmp_path, build, check)


def test_finger_sizes(tmp_path: Path) -> None:
    """On a phone, a finger can hit the colours of a plot and a crop's frame."""
    file = BytesIO()
    Image.new("RGB", (300, 300), "teal").save(file, "PNG")
    picture = file.getvalue()
    large, small = (20, 20, 280, 280), (100, 100, 160, 160)

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [
            Plot("Loss", [0, 1, 2], [PlotLine("train", [3, 2, 1])]),
            *(
                CropBox(
                    name, picture, size=(300, 300), crop=crop, on_change=print
                )
                for name, crop in [("Large", large), ("Small", small)]
            ),
        ]

    async def check(tab: Tab, _: Sample) -> None:
        phone = await (await shared.browser("chromium")).new_context(
            viewport=PHONE, is_mobile=True, has_touch=True
        )
        async with phone:
            page = await phone.new_page()
            await page.goto(tab.url)
            await page.get_by_role("button", name="Settings of Loss").tap()
            menu = page.get_by_role("group", name="Settings of Loss")
            named = menu.locator(".swatch")
            await expect(named).to_have_count(5)
            for colour in [
                *await named.all(),
                menu.get_by_label("Any colour for train"),
            ]:
                box = await colour.bounding_box()
                assert box
                assert min(box["width"], box["height"]) >= FINGER

            # In a small frame, a third of it leaves room to drag the frame.
            for name, size in [("Large", FINGER), ("Small", 20)]:
                crop = page.get_by_role("group", name=name)
                handles = crop.locator(".crop-handle")
                await expect(handles).to_have_count(8)
                boxes = []
                for handle in await handles.all():
                    box = await handle.bounding_box()
                    assert box
                    least = min(box["width"], box["height"])
                    assert least == pytest.approx(size, abs=0.1)
                    boxes.append(box)
                # They go clockwise from the top left corner. A side lies
                # between two corners and covers neither.
                for one, after in pairwise(boxes[:3]):
                    end = one["x"] + one["width"]
                    assert after["x"] == pytest.approx(end, abs=0.1)
                for one, after in pairwise(boxes[2:5]):
                    end = one["y"] + one["height"]
                    assert after["y"] == pytest.approx(end, abs=0.1)

    run("chromium", tmp_path, build, check)


@in_each_browser
def test_boxes(browser: str, tmp_path: Path) -> None:
    """A choice of boxes stands in no card, and its boxes have one width."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        options = [f"{'long' * i}{i}" for i in range(7)] + ["constructor"]
        return [
            Choice(
                "Boxes",
                options,
                chosen=app.heard[-1] if app.heard else "0",
                on_choose=app.hear,
                kind="boxes",
                counts={"0": 12},
            ),
            Section("Card", Text("text")),
        ]

    async def check(tab: Tab, app: Sample) -> None:
        boxes = tab.get_by_role("radiogroup", name="Boxes")
        await expect(tab.locator(".card", has=boxes)).to_have_count(0)
        # The boxes are not a card, so they take no colour.
        await expect(tab.locator("section.card")).to_contain_class("purple")
        labels = boxes.locator("label")
        await expect(labels.first).to_have_text("012")
        await expect(boxes.locator(".status")).to_have_count(1)
        sizes = [await each.bounding_box() for each in await labels.all()]
        assert len({round(size["width"]) for size in sizes if size}) == 1
        # A pressed box keeps its colour, on which its letters may be white.
        chosen = labels.first
        colour = "box => getComputedStyle(box).backgroundColor"
        before: str = await chosen.evaluate(colour)
        await chosen.hover()
        await tab.mouse.down()
        assert await chosen.evaluate(colour) == before
        await tab.mouse.up()
        assert len({size["y"] for size in sizes if size}) > 1
        await labels.nth(1).click()
        await expect(labels.nth(1).locator("input")).to_be_checked()
        assert app.heard == ["long1"]

    run(browser, tmp_path, build, check)


@in_each_browser
def test_rows_of_choices(browser: str, tmp_path: Path) -> None:
    """Checkboxes and round choices are equally far apart."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        ticks = [
            Checkbox(text, checked=False, on_change=lambda _: None)
            for text in "abc"
        ]
        return [
            Section("Ticks", *ticks),
            Section(
                "Pick", Choice("Pick", "abc", chosen="a", on_choose=app.hear)
            ),
        ]

    async def check(tab: Tab, _: Sample) -> None:
        for name in ("Ticks", "Pick"):
            labels = tab.locator(".card", has_text=name).locator("label")
            boxes = [await each.bounding_box() for each in await labels.all()]
            tops = [box["y"] for box in boxes if box]
            assert [b - a for a, b in pairwise(tops)] == [34, 34]

    run(browser, tmp_path, build, check)


@in_each_browser
def test_backticks(browser: str, tmp_path: Path) -> None:
    """Words between backticks are code, but not those in a code text."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [
            Section(
                "Title `a`",
                Text("Run `b c` or `d`, not ` alone"),
                Text("`e`", kind="code"),
                Bullets("One `f`"),
                Heading("Head `g`"),
                Fold("Fold `h`", Text("inside")),
                Panel("Panel `i`", Text("``")),
            )
        ]

    async def check(tab: Tab, _: Sample) -> None:
        await expect(tab.locator("main code")).to_have_text([
            "a",
            "b c",
            "d",
            "f",
            "g",
            "h",
            "i",
        ])
        await expect(tab.locator("h2")).to_have_text("Title a")
        panel = tab.get_by_role("group", name="Panel i", exact=True)
        await expect(panel).to_be_visible()
        await expect(tab.locator("p.text").first).to_have_text(
            "Run b c or d, not ` alone"
        )
        await expect(tab.locator("p.text.code")).to_have_text("`e`")
        await expect(tab.locator("main code").first).to_have_css(
            "font-family", re.compile(r"monospace")
        )

    run(browser, tmp_path, build, check)


@in_each_browser
def test_read(browser: str, tmp_path: Path) -> None:
    """Charts, tables and code show what they are given."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [
            LineChart("Two", {"A": [0, 5], "B": [12, 1]}, marks=["x", "y"]),
            LineChart("One", {"A": [1]}, marks=["x"]),
            LineChart("None", {}, marks=[]),
            BarChart("Bars", {"a": 1500, "b": 0}),
            BarChart("No bars", {}),
            Table(
                "Runs",
                {"Task": "text", "Tokens": "number"},
                [("Read", "12"), (Text("Draw", kind="quiet"), "3")],
            ),
            Table(
                "Wide",
                {"State": "text", "Task": "wide", "Cost": "number"},
                [("done", "Read", "12"), ("started", "Draw " * 30, "")],
            ),
            Table("Nothing", ["Task"], []),
            Code("f(\"# no\", 'x\\'y', 0x1f)  # yes\ndef rest"),
            Code("if x", language="other"),
        ]

    async def check(tab: Tab, _: Sample) -> None:
        chart = tab.get_by_role("img", name="Two: A 0, 5; B 12, 1")
        # 12 fits below 15, which three steps of 5 divide.
        await expect(chart.locator("text")).to_have_text([
            "0",
            "5",
            "10",
            "15",
            "x",
            "y",
        ])
        lines = chart.locator("polyline")
        await expect(lines.nth(0)).to_have_attribute("points", "34,252 630,172")
        await expect(lines.nth(1)).to_have_attribute("points", "34,60 630,236")
        chart = tab.get_by_role("img", name="One: A 1")
        await expect(chart.locator("circle")).to_have_count(1)
        chart = tab.get_by_role("img", name=re.compile(r"^None"))
        await expect(chart.locator("polyline")).to_have_count(0)
        bars = tab.get_by_role("img", name="Bars: a 1500, b 0", exact=True)
        await expect(bars).to_have_text("1.5Ka0b")
        cells = tab.get_by_role("table", name="Runs").get_by_role("cell")
        await expect(cells).to_have_text(["Read", "12", "Draw", "3"])
        await expect(cells.nth(1)).to_have_css("text-align", "right")
        cells = tab.get_by_role("table", name="Wide").get_by_role("cell")
        first, task, _cost, _other, long, _none = [
            await each.bounding_box() for each in await cells.all()
        ]
        assert first
        assert task
        assert long
        assert (task["x"], task["width"]) == (long["x"], long["width"])
        assert task["width"] > 2 * first["width"]
        code = tab.locator("pre").first
        await expect(code).to_have_text(
            "f(\"# no\", 'x\\'y', 0x1f)  # yes\ndef rest"
        )
        await expect(code.locator(".string")).to_have_text([
            '"# no"',
            "'x\\'y'",
        ])
        await expect(code.locator(".number")).to_have_text(["0x1f"])
        await expect(code.locator(".comment")).to_have_text(["# yes"])
        await expect(code.locator(".keyword")).to_have_text(["def"])
        await expect(tab.locator("pre").last.locator("span")).to_have_count(0)

    run(browser, tmp_path, build, check)


def test_mistakes() -> None:
    """What a part cannot show is refused."""
    with pytest.raises(ValueError, match="choice 'A' has no option 'c'"):
        Choice("A", "ab", chosen="c", on_choose=print)
    with pytest.raises(ValueError, match="'A' counts an option that it lacks"):
        Choice("A", "ab", chosen="a", on_choose=print, counts={"c": 1})
    for value, step in ((11, 1), (5, 0)):
        with pytest.raises(ValueError, match=f"'A' cannot show {value}"):
            Slider("A", value, high=10, step=step, on_change=print)
        with pytest.raises(ValueError, match=f"'A' cannot show {value}"):
            NumberBox("A", value, high=10, step=step, on_change=print)
    with pytest.raises(ValueError, match="'A' cannot show 1"):
        NumberBox("A", 1, high=float("inf"), on_change=print)
    with pytest.raises(ValueError, match="more than 3 lines"):
        LineChart("A", dict.fromkeys("abcd", (1,)), marks="x")
    with pytest.raises(ValueError, match="one mark for each value"):
        LineChart("A", {"a": [1, 2]}, marks="x")
    with pytest.raises(ValidationError):
        LineChart("A", {"a": [-1]}, marks="x")
    with pytest.raises(ValidationError):
        BarChart("A", {"a": float("nan")})
    with pytest.raises(ValueError, match="needs 2 cells in a row"):
        Table("A", "ab", [("only one",)])


@in_each_browser
def test_example(
    browser: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The example has the sidebar, the header and a form that work."""
    monkeypatch.syspath_prepend(EXAMPLE.parent)
    app = session.find("look")
    assert issubclass(app, LocalApp)

    async def check() -> None:
        async with open_tab(browser, url) as tab:
            await tab.set_viewport_size(DESK)
            lit = tab.locator("nav [aria-current=page]")
            await expect(lit).to_have_text("Today2")
            await tab.get_by_role("link", name="Canvas").click()
            await expect(lit).to_have_text("Canvas")
            title = tab.get_by_role("heading", level=1)
            await expect(title).to_have_text("Canvas")
            await tab.get_by_role("link", name="Today").click()
            await expect(title).to_have_text("Today")
            await tab.keyboard.press("/")
            await tab.keyboard.type("anna")
            rows = tab.get_by_role("checkbox")
            await expect(rows).to_have_count(1)
            port = tab.get_by_role("group", name="Port")
            await expect(port).to_contain_text("A port is a number")
            await port.get_by_role("textbox").fill("80")
            await port.get_by_role("textbox").press("Enter")
            await expect(port).not_to_contain_text("A port is a number")
            twig = tab.get_by_role("button", name="Monthly chart")
            await twig.click()
            await expect(twig).to_have_attribute("aria-pressed", "true")
            await tab.get_by_role("button", name="Export", exact=True).click()
            good = tab.locator(".message.good")
            await expect(good).to_contain_text("Exported.")
            for size in (PHONE, TABLET):
                await tab.set_viewport_size(size)
                # The page picks its columns only once a ResizeObserver has
                # reported the new width. Playwright does not wait for that.
                await tab.wait_for_function(FITS, arg=size["width"])
            await tab.get_by_role("button", name="Delete").first.click()
            keep = tab.get_by_role("button", name="Keep them")
            await expect(keep).to_be_visible()
            await expect(tab.locator("nav")).to_have_attribute("inert", "")

    with serve_app(app(), tmp_path) as url:
        shared.run(check())


@pytest.mark.parametrize("name", ["downloads.py", "todo.py"])
@in_each_browser
def test_icon_in_the_browser_tab(
    browser: str, tmp_path: Path, name: str
) -> None:
    """The icon is the app's own, if it has one, and the browser can draw it."""
    app = Sample()
    app._build = lambda _: []  # ruff: ignore[private-member-access]  # no field
    file = EXAMPLE.with_name(name)

    async def check() -> None:
        async with open_tab(browser, url) as tab:
            icon = tab.locator("link[rel=icon]")
            own = await icon.get_attribute("href") == "files/icon.png"
            assert own == (name == "todo.py")
            drawn = await icon.evaluate(
                "async link => { const image = new Image();"
                " image.src = link.href; await image.decode();"
                " return image.naturalWidth === image.naturalHeight; }"
            )
            assert drawn

    with serve_app(app, tmp_path, file) as url:
        shared.run(check())


@in_each_browser
def test_blue_status(browser: str, tmp_path: Path) -> None:
    """A label can be blue."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [Status("approved", kind="info"), Status("proposed")]

    async def check(tab: Tab, _: Sample) -> None:
        blue = "rgb(112, 155, 255)"
        label = tab.get_by_text("approved")
        await expect(label).to_have_css("color", blue)
        await expect(label).to_have_css("border-left-color", blue)
        other = tab.get_by_text("proposed")
        await expect(other).not_to_have_css("color", blue)

    run(browser, tmp_path, build, check)


@in_each_browser
def test_sidebar(browser: str, tmp_path: Path) -> None:
    """The links are as wide as the sidebar, and can have a picture."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [
            Link("Open", "one", picture="logo.png"),
            Link("Other", "one", icon="folder"),
        ]

    def pages(_: Sample) -> dict[str, Page]:
        links = [
            Link("one", "one", note="1", icon="folder"),
            Link("other", "", icon="folder", picture="a b/logo.png"),
        ]
        groups = (LinkGroup("A", *links), LinkGroup("B", links[1]))
        return {
            "one": Page("One", sidebar=Sidebar("Sample", *groups)),
            "two": Page("Two", sidebar=Sidebar("Sample", *groups, lit="one")),
        }

    async def check(tab: Tab, _: Sample) -> None:
        await tab.set_viewport_size(DESK)
        await tab.evaluate("location.hash = 'two'")
        lit = tab.locator("nav [aria-current=page]")
        await expect(lit).to_have_text("one1")
        await tab.evaluate("location.hash = ''")
        link = tab.get_by_role("link", name="Open")
        await expect(link.locator("img")).to_have_css("width", "22px")
        other = tab.get_by_role("link", name="Other")
        await expect(other.locator("svg")).to_have_css("width", "18px")
        await link.click()
        links = tab.locator("nav a")
        await expect(links).to_have_text(["one1", "other", "other"])
        sizes = [await each.bounding_box() for each in await links.all()]
        assert len({size["width"] for size in sizes if size}) == 1
        await expect(tab.locator("nav a svg")).to_have_count(1)
        picture = tab.locator("nav img").first
        await expect(picture).to_have_attribute("src", "files/a%20b/logo.png")
        await expect(picture).to_have_css("width", "22px")
        bars = await links.evaluate_all(
            "links => links.map(a => getComputedStyle(a, '::before').content)"
        )
        assert bars == ['""', "none", "none"]

    run(browser, tmp_path, build, check, pages)


@in_each_browser
def test_long_name_in_the_sidebar(browser: str, tmp_path: Path) -> None:
    """The sidebar grows for a long name with a count, up to a limit."""
    # With Linux's narrow font, a shorter name needs no wider sidebar.
    long = "weekend_shopping_list"

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [Link(page, page) for page in ("Short", long, long * 9)]

    def pages(_: Sample) -> dict[str, Page]:
        def show(name: str) -> Page:
            group = LinkGroup("Projects", Link(name, name, note="12"))
            return Page("Named", sidebar=Sidebar("Sample", group))

        return {name: show(name) for name in ("Short", long, long * 9)}

    async def check(tab: Tab, _: Sample) -> None:
        await tab.set_viewport_size(DESK)
        sizes: list[tuple[int, int]] = []
        for name in ("Short", long, long * 9):
            await tab.get_by_role("link", name=name, exact=True).click()
            link = tab.locator("nav a")
            await expect(link).to_contain_text(name)
            assert await link.evaluate("a => a.scrollWidth === a.clientWidth")
            width, height = await link.evaluate(
                "a => [a.closest('nav').offsetWidth, a.offsetHeight]"
            )
            sizes.append((width, height))
            await tab.go_back()
        short, whole, endless = sizes
        # The long name is on one line, as the short one is.
        assert whole[1] == short[1]
        assert short[0] < whole[0] < endless[0]
        assert endless[0] == WIDEST

    run(browser, tmp_path, build, check, pages)


def test_unknown_lit() -> None:
    """A sidebar lights only a link that it has."""
    links = (Link("Home"), LinkGroup("More", Link("One", "one")))
    for page in ("", "one", None):
        assert Sidebar("Sample", *links, lit=page).lit == page
    with pytest.raises(ValueError, match="'Sample' has no link to 'two'"):
        Sidebar("Sample", *links, lit="two")


@in_each_browser
def test_badges(browser: str, tmp_path: Path) -> None:
    """Badges have one size, and the font is the one that the page brings."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        words = ("done", "working", "needs you")
        return [tuple(Status(word, kind="main") for word in words)]

    async def check(tab: Tab, _: Sample) -> None:
        badges = tab.locator(".status")
        await expect(badges).to_have_count(3)
        boxes = [await each.bounding_box() for each in await badges.all()]
        sizes = {(round(b["width"]), round(b["height"])) for b in boxes if b}
        assert len(sizes) == 1
        await expect(badges.first).to_have_css(
            "font-family", re.compile(r"^Monaco")
        )
        loaded = "document.fonts.check(\"13px 'Atkinson Hyperlegible Next'\")"
        await tab.wait_for_function(
            f"[...document.fonts].some(f => f.status === 'loaded') && {loaded}"
        )

    run(browser, tmp_path, build, check)


def grouped(_: Sample) -> dict[str, Page]:
    sidebar = Sidebar(
        "Sample",
        Link("First", note="6", icon="folder"),
        LinkGroup(
            "More", Link("Plain", "two", note="190"), Link("Tick", mark="good")
        ),
    )
    return {
        "one": Page("One", sidebar=sidebar),
        "two": Page("Two", sidebar=sidebar),
    }


# How far the middle of an element's content is from its own, in pixels.
OFF_CENTRE = """box => {
    const range = document.createRange();
    range.selectNodeContents(box);
    const [inner, outer] = [range, box].map(x => x.getBoundingClientRect());
    return inner.x + inner.width / 2 - outer.x - outer.width / 2;
}"""

# Whether the look switch ends above the line below the title "One".
SWITCH_ABOVE_LINE = """() => {
    const look = document.querySelector(".look");
    const title = [...document.querySelectorAll("h1")]
        .find(h => h.textContent === "One");
    if (!look || !title) return false;
    const [a, b] = [look, title].map(x => x.getBoundingClientRect());
    return a.bottom < b.bottom - 1;
}"""


@in_each_browser
def test_folded_sidebar(browser: str, tmp_path: Path) -> None:
    """The sidebar folds into icons, and the app remembers that."""

    async def check(tab: Tab, _: Sample) -> None:
        await tab.set_viewport_size(DESK)
        await tab.evaluate("location.hash = 'one'")
        button = tab.get_by_role("button", name="Sidebar")
        await expect(button).to_have_attribute("aria-expanded", "true")
        counts = tab.locator("nav .count")
        boxes = [await each.bounding_box() for each in await counts.all()]
        assert len({(box["x"], box["width"]) for box in boxes if box}) == 1
        clear = "rgba(0, 0, 0, 0)"
        await expect(counts.nth(0)).not_to_have_css("border-color", clear)
        await expect(counts.nth(2)).to_have_css("border-color", clear)
        tick = await counts.nth(2).locator("svg").bounding_box()
        assert tick
        assert boxes[2]
        middle = boxes[2]["x"] + boxes[2]["width"] / 2
        assert abs(tick["x"] + tick["width"] / 2 - middle) < 1
        for count in await counts.all():
            assert abs(await count.evaluate(OFF_CENTRE)) < 1
        await button.click()
        nav = tab.locator("nav")
        await expect(nav).to_have_css("width", FOLDED)
        plain = tab.get_by_role("link", name="Plain")
        await expect(plain.locator(".letter")).to_be_visible()
        await expect(plain).to_have_attribute("title", "Plain")
        await plain.click()
        await expect(tab.get_by_role("heading", level=1)).to_have_text("Two")
        await expect(nav).to_have_css("width", FOLDED)
        await tab.reload()
        await expect(nav).to_have_css("width", FOLDED)
        await button.click()
        await expect(button).to_have_attribute("aria-expanded", "true")
        await tab.reload()
        await expect(button).to_have_attribute("aria-expanded", "true")

    run(browser, tmp_path, lambda _: [], check, grouped)


@in_each_browser
def test_shadow_of_a_wide_table(browser: str, tmp_path: Path) -> None:
    """A table has a shadow at each side where more columns wait."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        names = [f"A long name for column {n}" for n in range(6)]
        return [Table("Wide", names, [tuple(names)])]

    async def check(tab: Tab, _: Sample) -> None:
        await tab.set_viewport_size(PHONE)
        table = tab.get_by_role("group", name="Wide")
        clear = "rgba(0, 0, 0, 0)"
        for place, before, after in (
            ("0", False, True),
            ("50", True, True),
            ("box.scrollWidth", True, False),
        ):
            await table.evaluate(f"box => box.scrollLeft = {place}")
            for side, waits in (("before", before), ("after", after)):
                marked = tab.locator(f".table[data-{side}]")
                await expect(marked).to_have_count(int(waits))
            shadow = await table.evaluate("x => getComputedStyle(x).boxShadow")
            assert shadow.count(clear) == [before, after].count(False)

    run(browser, tmp_path, build, check)


@in_each_browser
def test_same_letter(browser: str, tmp_path: Path) -> None:
    """Folded links with the same first letter show how they differ."""
    names = {
        "Today": "To",
        "task 1": "t1",
        "Task 2": "T2",
        "Reading": "R",
        "Same": "Sa",
        "same": "sa",
        "Letters": "Le",
        "Labels": "La",
        "Lists": "Li",
        "Cats": "Ca",
        "Coats": "Co",
        "Cots": "Ct",
    }

    def pages(_: Sample) -> dict[str, Page]:
        sidebar = Sidebar("App", *(Link(name, "one") for name in names))
        return {"one": Page("One", sidebar=sidebar)}

    async def check(tab: Tab, _: Sample) -> None:
        await tab.set_viewport_size(DESK)
        await tab.evaluate("location.hash = 'one'")
        await tab.get_by_role("button", name="Sidebar").click()
        letters = tab.locator("nav .letter")
        await expect(letters).to_have_text(list(names.values()))
        for box in [await each.bounding_box() for each in await letters.all()]:
            assert box
            assert box["width"] < float(FOLDED.removesuffix("px"))

    run(browser, tmp_path, lambda _: [], check, pages)


@in_each_browser
def test_folded_sidebar_of_an_installed_app(
    browser: str, tmp_path: Path
) -> None:
    """An installed app keeps the fold, not the browser, and keeps the look."""

    async def check(tab: Tab, _: Sample) -> None:
        # Stands in for the Swift program.
        await tab.add_init_script("""
            window.dreamlandLook = JSON.parse(
                sessionStorage.shell ?? '{"look": "ivory"}'
            );
            Object.defineProperty(window, "webkit", { value: {
                messageHandlers: { dreamlandLook: {
                    async postMessage(look) {
                        sessionStorage.shell = JSON.stringify(look);
                    },
                } },
            } });
        """)
        await tab.set_viewport_size(DESK)
        await tab.evaluate("location.hash = 'one'")
        await tab.reload()
        await tab.get_by_role("button", name="Sidebar").click()
        nav = tab.locator("nav")
        await expect(nav).to_have_css("width", FOLDED)
        await tab.reload()
        await expect(nav).to_have_css("width", FOLDED)
        await expect(tab.locator("html")).to_have_attribute(
            "data-look", "ivory"
        )
        assert await tab.evaluate("localStorage.length") == 0

    run(browser, tmp_path, lambda _: [], check, grouped)


@in_each_browser
def test_sidebar_of_a_narrow_window(browser: str, tmp_path: Path) -> None:
    """It opens over the page, and folds after a press elsewhere or Escape."""

    async def check(tab: Tab, _: Sample) -> None:
        await tab.set_viewport_size(PHONE)
        await tab.evaluate("location.hash = 'one'")
        button = tab.get_by_role("button", name="Sidebar")
        title = tab.get_by_role("heading", level=1)
        await expect(button).to_have_attribute("aria-expanded", "false")
        place = await title.bounding_box()
        plain = tab.get_by_role("link", name="Plain")
        for close in (
            lambda: tab.keyboard.press("Escape"),
            lambda: tab.mouse.click(PHONE["width"] - 10, PHONE["height"] - 10),
            lambda: tab.evaluate("dispatchEvent(new Event('blur'))"),
            plain.click,
        ):
            await button.click()
            await expect(button).to_have_attribute("aria-expanded", "true")
            assert await title.bounding_box() == place
            await close()
            await expect(button).to_have_attribute("aria-expanded", "false")
        await expect(title).to_have_text("Two")
        await tab.set_viewport_size(DESK)
        await expect(button).to_have_attribute("aria-expanded", "true")

    run(browser, tmp_path, lambda _: [], check, grouped)


def test_sidebar_of_a_phone(tmp_path: Path) -> None:
    """The links are tabs at the bottom."""

    async def check(tab: Tab, _: Sample) -> None:
        phone = await (await shared.browser("chromium")).new_context(
            viewport=PHONE, is_mobile=True, has_touch=True
        )
        async with phone:
            page = await phone.new_page()
            await page.goto(f"{tab.url}#one")
            button = page.get_by_role("button", name="Sidebar")
            await expect(button).to_be_hidden()
            await expect(page.get_by_text("Plain")).to_be_visible()
            box = await page.locator("nav").bounding_box()
            assert box
            assert box["width"] == PHONE["width"]
            assert box["y"] + box["height"] == PHONE["height"]

    run("chromium", tmp_path, lambda _: [], check, grouped)


@in_each_browser
def test_look_switch_of_a_narrow_window(browser: str, tmp_path: Path) -> None:
    """The switch is above the line below the title."""

    def pages(_: Sample) -> dict[str, Page]:
        return {"one": Page("One", top=(Text("updated"),))}

    async def check(tab: Tab, _: Sample) -> None:
        await tab.set_viewport_size(PHONE)
        await tab.evaluate("location.hash = 'one'")
        title = tab.get_by_role("heading", name="One")
        switch = tab.locator(".look")
        # The page draws the switch again after the size and the address
        # change. WebKit once found no box, likely because it measured too
        # early (G0T54).
        # The switch is visible in the wide place too, so the test waits until
        # it is above the line, and fails only if it never gets there.
        await expect(title).to_be_visible()
        await expect(switch).to_be_visible()
        await tab.wait_for_function(SWITCH_ABOVE_LINE)

    run(browser, tmp_path, lambda _: [], check, pages)


@in_each_browser
def test_marks(browser: str, tmp_path: Path) -> None:
    """A tick is green and a cross red, in a list and after a link."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [
            Section(
                "Choice",
                Bullets("fast", "`cheap`", mark="good"),
                Bullets("slow", mark="error"),
                Link("Done", mark="good"),
            )
        ]

    async def check(tab: Tab, _: Sample) -> None:
        good = tab.locator("main svg.mark.good")
        await expect(good).to_have_count(3)
        await expect(tab.locator("main li code")).to_have_text("cheap")
        green = await good.first.evaluate("e => getComputedStyle(e).stroke")
        red = await tab.locator("main svg.mark.error").evaluate(
            "e => getComputedStyle(e).stroke"
        )
        assert green != red
        bullets = tab.locator("main ul.bullets.marked").first
        await expect(bullets).to_have_css("list-style-type", "none")
        cross = tab.get_by_role("img", name="no")
        await expect(cross).to_be_visible()

    run(browser, tmp_path, build, check)


UNDER = {
    # The menu at the top right has a hidden button of the same name.
    "normal button": "button:text-is('Normal'):visible",
    "main button": "button:text-is('Main')",
    "quiet button": "button:text-is('Quiet')",
    "delete button": "button:text-is('Delete')",
    "remove button": "button.remove",
    "menu": "button.opener",
    "link": "main a",
    "checkbox": "label:has-text('Task')",
    "switch": "label:has-text('Switch')",
    "round choice": ".choice.list > label >> nth=1",
    "choice as buttons": ".choice.strip > label >> nth=1",
    "tab": ".choice.tabs > label >> nth=1",
    "box": ".choice.boxes > label >> nth=1",
    "text field": "input[aria-label=Name]",
    "dropdown": "select",
    "slider": ".slider",
    "number box": ".number-box",
    "fold": "summary",
    "row": "tbody tr",
}
# What sinks when it is pressed. So does a dropdown, but its list then opens
# outside the page, where a test cannot close it.
SINKS = (
    "normal button",
    "main button",
    "quiet button",
    "delete button",
    "menu",
    "checkbox",
    "switch",
    "round choice",
    "choice as buttons",
    "box",
    "slider",
)


def _every_control(app: Sample) -> list[Part | tuple[Part, ...]]:
    press = partial(app.hear, "pressed")
    return [
        Section(
            "Controls",
            Button("Normal", press),
            Button("Main", press, kind="main"),
            Button("Quiet", press, kind="quiet"),
            Button("Delete", press, kind="delete"),
            Button("Remove", press, kind="remove"),
            Button("Off", press, enabled=False),
            Menu("More", Button("Rename", press)),
            Link("Link", ""),
            Checkbox("Task", checked=False, on_change=lambda _: None),
            Checkbox(
                "Switch", checked=False, on_change=lambda _: None, kind="switch"
            ),
            *(
                Choice(
                    kind,
                    ("One", "Two"),
                    chosen="One",
                    on_choose=app.hear,
                    kind=kind,
                )
                for kind in ("list", "buttons", "tabs", "boxes")
            ),
            TextBox("Name", on_enter=app.hear),
            Dropdown(
                "Model", ("Soft", "Hard"), chosen="Soft", on_choose=app.hear
            ),
            Slider("Size", 50, on_change=lambda _: None),
            NumberBox("Count", 1, high=5, on_change=lambda _: None),
            Fold("More of it", Text("Text")),
            Table("Books", {"Title": "wide"}, [("Dune",), ("Emma",)]),
        )
    ]


@in_each_browser
def test_under_the_mouse(browser: str, tmp_path: Path) -> None:
    """Each part that can be pressed lights up, and sinks when pressed."""

    async def check(tab: Tab, app: Sample) -> None:
        await tab.set_viewport_size(DESK)
        title = tab.get_by_role("heading", name="Sample")
        for name, place in UNDER.items():
            part = tab.locator(place).first
            await title.hover()
            before = await part.screenshot()
            await part.hover()
            lit = await part.screenshot()
            assert lit != before, name
            if name in SINKS:
                await tab.mouse.down()
                assert await part.screenshot() not in {before, lit}, name
                # Away from the part, so that no button runs.
                await title.hover()
                await tab.mouse.up()
        assert "pressed" not in app.heard

    run(browser, tmp_path, _every_control, check)


@in_each_browser
def test_off_under_the_mouse(browser: str, tmp_path: Path) -> None:
    """A part that is turned off is faint, and does not light up."""

    async def check(tab: Tab, _: Sample) -> None:
        await tab.set_viewport_size(DESK)
        title = tab.get_by_role("heading", name="Sample")
        for place in (
            "button:text-is('Off')",
            "input[aria-label=Name]",
            "select",
        ):
            part = tab.locator(place)
            await part.evaluate("part => { part.disabled = true; }")
            await expect(part).to_have_css("opacity", "0.45")
            await title.hover()
            looks = """part => {
                const { boxShadow, borderColor } = getComputedStyle(part);
                return boxShadow + borderColor;
            }"""
            before: str = await part.evaluate(looks)
            await part.hover(force=True)
            assert await part.evaluate(looks) == before, place

    run(browser, tmp_path, _every_control, check)


@in_each_browser
def test_less_motion_under_the_mouse(browser: str, tmp_path: Path) -> None:
    """Nothing moves for a user who asked the computer for less motion."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        return [*_every_control(app), ProgressBar("Copied", done=None, total=8)]

    async def check(tab: Tab, _: Sample) -> None:
        button = tab.locator("button.main")
        bar = tab.locator(".progress.unknown")
        await tab.emulate_media(reduced_motion="no-preference")
        await expect(button).to_have_css("transition-duration", "0.1s")
        await expect(bar).to_have_css("animation-name", "unknown")
        await tab.emulate_media(reduced_motion="reduce")
        await expect(button).to_have_css("transition-duration", "0s")
        await expect(bar).to_have_css("animation-name", "none")

    run(browser, tmp_path, build, check)


@in_each_browser
def test_pressed_tick_with_less_motion(browser: str, tmp_path: Path) -> None:
    """A pressed tick shrinks, but not for a user who wants less motion."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [Checkbox("Task", checked=False, on_change=lambda _: None)]

    async def check(tab: Tab, _: Sample) -> None:
        tick = tab.get_by_role("checkbox")
        await tick.hover()
        await tab.mouse.down()
        await expect(tick).to_have_css("transform", "none")
        await tab.emulate_media(reduced_motion="no-preference")
        await expect(tick).to_have_css(
            "transform", "matrix(0.92, 0, 0, 0.92, 0, 0)"
        )

    run(browser, tmp_path, build, check)


# Whether the messages leave the part with the focus in sight.
IN_SIGHT = """() => document.activeElement.getBoundingClientRect().bottom
    <= document.querySelector(".message").getBoundingClientRect().top + 1"""

# Gives the focus to a part without a scroll, and says whether the page then
# stays where it is. Of several parts, it takes one as low as the messages.
STAYS = """async selector => {
    const { top } = document.querySelector(".message").getBoundingClientRect();
    const part = [...document.querySelectorAll(selector)].find(each => {
        const place = each.getBoundingClientRect();
        return place.top < innerHeight && place.bottom > top;
    });
    const before = scrollY;
    part.focus({ preventScroll: true });
    for (let frame = 0; frame < 3; frame += 1)
        await new Promise(requestAnimationFrame);
    return part.matches(":focus-visible") && scrollY === before;
}"""


@in_each_browser
def test_messages_beside_the_focus(browser: str, tmp_path: Path) -> None:
    """On a phone, no message covers the part that has the focus."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        return [TextBox(f"Box {n}", on_enter=app.take) for n in range(30)]

    async def check(tab: Tab, app: Sample) -> None:
        def show(text: str) -> None:
            with app.change():
                app.show(text, kind="error")

        await tab.set_viewport_size(PHONE)
        message = tab.get_by_role("alert")
        # Nothing brings back a part that is out of the window.
        last = tab.get_by_role("textbox", name="Box 29")
        await last.evaluate("box => box.focus({ preventScroll: true })")
        show("The first.")
        await expect(message).to_contain_text("first")
        assert await tab.evaluate(STAYS, ".message button")
        box = tab.get_by_role("textbox", name="Box 15")
        await box.focus()
        await box.evaluate("box => box.scrollIntoView({ block: 'end' })")
        show("The second. " * 20)
        await expect(message).to_contain_text("second")
        await expect(box).to_be_focused()
        await tab.wait_for_function(IN_SIGHT, timeout=5000)
        for number in range(16, 30):
            await tab.keyboard.press("Tab")
            box = tab.get_by_role("textbox", name=f"Box {number}")
            await expect(box).to_be_focused()
            await tab.wait_for_function(IN_SIGHT, timeout=5000)
        # The page has room for a message that is as tall as it can be.
        show("The third. " * 200)
        await expect(message).to_contain_text("third")
        await expect(last).to_be_focused()
        await tab.wait_for_function(IN_SIGHT, timeout=5000)

    run(browser, tmp_path, build, check)


@in_each_browser
def test_page_stays_under_messages(browser: str, tmp_path: Path) -> None:
    """The page moves only for a part that a message covers."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        names = [f"Button {n}" for n in range(60)]
        buttons = [Button(name, partial(app.hear, name)) for name in names]
        left = Section("Left", Menu("More", *buttons), *buttons)
        return [(left, Section("Right", Bullets(*names)))]

    async def check(tab: Tab, app: Sample) -> None:
        with app.change():
            app.show("Done.")
        await expect(tab.get_by_role("status")).to_be_visible()
        await tab.set_viewport_size(DESK)
        await tab.evaluate("scrollTo(0, 100)")
        assert await tab.evaluate(STAYS, ".card button")
        await tab.set_viewport_size(PHONE)
        await tab.evaluate("scrollTo(0, 0)")
        await tab.get_by_role("button", name="More").press("Enter")
        await expect(tab.get_by_role("group", name="More")).to_be_visible()
        assert await tab.evaluate(STAYS, ".menu > button")

    run(browser, tmp_path, build, check)


@in_each_browser
def test_focus_of_a_part_that_goes(browser: str, tmp_path: Path) -> None:
    """Its card has the focus next, or the one that took the card's place."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        def button(name: str) -> Button | None:
            if name in app.heard:
                return None
            return Button(name, partial(app.hear, name))

        if "Last" in app.heard:
            return []
        left = [name for name in ("Three", "Last") if name not in app.heard]
        return [
            Section("Stays", Text("Text"), button("One")),
            Section("Also stays", Text("Text"), button("Two")),
            *(Section(f"Has {name}", button(name)) for name in left),
        ]

    async def check(tab: Tab, _: Sample) -> None:
        cards = tab.locator(".card")
        # After a press of the mouse, nobody looks for the focus.
        two = tab.get_by_role("button", name="Two", exact=True)
        await two.click()
        await expect(two).to_have_count(0)
        await expect(tab.locator(":is(.card, h1):focus")).to_have_count(0)
        # Firefox shows the focus only once a key was pressed last.
        await tab.keyboard.press("Tab")
        for name, place in (
            ("One", cards.filter(has_text="Stays").first),
            ("Three", cards.filter(has_text="Has Last")),
            # No card is left.
            ("Last", tab.get_by_role("heading", name="Sample")),
        ):
            button = tab.get_by_role("button", name=name, exact=True)
            await button.press("Enter")
            await expect(button).to_have_count(0)
            await expect(place).to_be_focused()

    run(browser, tmp_path, build, check)


async def set_times(tab: Tab) -> None:
    """Load the page again, with the times of the test."""
    await tab.add_init_script(TIMES)
    await tab.reload()


async def press_again(tab: Tab) -> None:
    """Press Enter so soon after the press before it that it is quick."""
    await tab.evaluate("time => later(time)", SOON)
    await tab.keyboard.press("Enter")


async def hold(tab: Tab, app: Sample, *heard: str) -> None:
    """Let the next press not be quick, and check what the app heard."""
    # A press that should do nothing gets the time to do something. This first
    # wait is in the loop, because a quick app never needs a second one, and
    # the coverage would then miss the body of the loop.
    wait = HOLD
    async with asyncio.timeout(20):
        while wait == HOLD or len(app.heard) < len(heard):
            await tab.wait_for_timeout(wait)
            wait = MOMENT
    assert app.heard == [*heard]
    await tab.evaluate("time => later(time)", HOLD)


@in_each_browser
def test_second_enter(browser: str, tmp_path: Path) -> None:
    """It does not press a button that took the place of the first."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        names = [name for name in ("One", "Two") if name not in app.heard]
        buttons = [Button(name, partial(app.hear, name)) for name in names]
        again = Button("Again", partial(app.hear, "Again"))
        return [Section("Goes", *buttons), Section("Stays", again)]

    async def check(tab: Tab, app: Sample) -> None:
        two = tab.get_by_role("button", name="Two", exact=True)
        again = tab.get_by_role("button", name="Again")
        await set_times(tab)
        await tab.get_by_role("button", name="One", exact=True).focus()
        await tab.keyboard.press("Enter")
        await expect(two).to_be_focused()
        await press_again(tab)
        # A press that is not quick counts.
        await hold(tab, app, "One")
        await tab.keyboard.press("Enter")
        await expect(two).to_have_count(0)
        # So do two quick ones of a button that stays.
        await again.focus()
        await tab.keyboard.press("Enter")
        await press_again(tab)
        await hold(tab, app, "One", "Two", "Again", "Again")

    run(browser, tmp_path, build, check)


@in_each_browser
def test_second_enter_after_a_question(browser: str, tmp_path: Path) -> None:
    """It presses nothing in the question, nor what gets the focus after it."""

    def pages(app: Sample) -> dict[str, Page]:
        # "Delete" goes once the user has answered.
        gone = "Delete" if "Yes" in app.heard else None
        buttons = [
            Button(name, partial(app.hear, name))
            for name in ("Delete", "Export")
            if name != gone
        ]
        sure = Question("Sure?", Button("Yes", partial(app.hear, "Yes")))
        over = sure if app.heard == ["Delete"] else None
        return {"data": Page("Data", Section("Rows", *buttons), over=over)}

    async def check(tab: Tab, app: Sample) -> None:
        await set_times(tab)
        await tab.evaluate("location.hash = 'data'")
        await tab.get_by_role("button", name="Delete").focus()
        for done, name in (["Delete"], "Yes"), (["Delete", "Yes"], "Export"):
            await tab.keyboard.press("Enter")
            button = tab.get_by_role("button", name=name)
            await expect(button).to_be_focused()
            await press_again(tab)
            # A press that is not quick counts.
            await hold(tab, app, *done)
        await tab.keyboard.press("Enter")
        await hold(tab, app, "Delete", "Yes", "Export")

    run(browser, tmp_path, lambda _: [], check, pages)


@in_each_browser
def test_second_enter_opens_a_question(browser: str, tmp_path: Path) -> None:
    """It neither answers the question nor sends the text box in it."""

    def pages(app: Sample) -> dict[str, Page]:
        yes = Question("Sure?", Button("Yes", partial(app.hear, "yes")))
        box = TextBox("Name", text="old", on_enter=app.hear, button="Save")
        find = Search(
            "Find", {"found": "It"}, on_choose=app.hear, on_cancel=print
        )
        overs: dict[str, Question | Search] = {
            "look": find,
            "found": yes,
            "name": Question("Name?", box),
        }
        over = overs.get(app.heard[-1]) if app.heard else None
        buttons = [Button(name, partial(app.hear, name)) for name in overs]
        return {"data": Page("Data", *buttons, over=over)}

    async def check(tab: Tab, app: Sample) -> None:
        press = tab.keyboard.press
        await set_times(tab)
        await tab.evaluate("location.hash = 'data'")
        await tab.get_by_role("button", name="look").focus()
        await press("Enter")
        await expect(tab.get_by_role("combobox")).to_be_focused()
        await hold(tab, app, "look")
        await press("Enter")
        await expect(tab.get_by_role("button", name="Yes")).to_be_focused()
        await press_again(tab)
        await hold(tab, app, "look", "found")
        await press("Enter")
        await hold(tab, app, "look", "found", "yes")
        app.heard.clear()
        await tab.reload()

        await tab.get_by_role("button", name="name").focus()
        await press("Enter")
        await expect(tab.get_by_role("textbox", name="Name")).to_be_focused()
        await press_again(tab)
        await hold(tab, app, "name")
        # What the user typed is sent, however quick.
        await tab.keyboard.type("new")
        await press("Enter")
        await hold(tab, app, "name", "new")

    run(browser, tmp_path, lambda _: [], check, pages)
