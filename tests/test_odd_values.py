"""Tests of numbers, names and texts that are easy to show wrongly."""

from functools import partial
from pathlib import Path
from typing import Literal

import pytest
from browsers import in_each_browser, open_tab, serve_app, shared
from playwright.async_api import FloatRect, Locator, ViewportSize, expect
from playwright.async_api import Page as Tab
from sample import Sample, run

from dreamland import (
    Branch,
    Bullets,
    Button,
    Checkbox,
    Choice,
    Fold,
    Link,
    LocalApp,
    Number,
    NumberBox,
    Page,
    Part,
    Post,
    Question,
    Section,
    Sidebar,
    Slider,
    Table,
    Text,
    TextBox,
    Tree,
    session,
)

EXAMPLES = Path(__file__).parents[1] / "examples"
FILE = "IMG_20250914_183022_HDR_portrait_edited_edited.HEIC"
SUM = 0.1 + 0.2
CODE = "The `code` in **stars**"
WINDOW: ViewportSize = {"width": 1280, "height": 800}
PHONE: ViewportSize = {"width": 390, "height": 844}
# What a long link in a table may take, and the width of a link of one letter.
LEAST = 200
MOST_LINES = 4
MOST_LETTER = 20
FITS = "document.documentElement.scrollWidth <= innerWidth"
# Whether the first two number cards stand next to each other.
SIDE_BY_SIDE = """() => {
    const [first, second] = document.querySelectorAll(".number");
    return first.getBoundingClientRect().y === second.getBoundingClientRect().y;
}"""
# Whether the last number card is as wide as the page, give or take a pixel.
LAST_FILLS_ROW = """() => {
    const last = [...document.querySelectorAll(".number")].at(-1);
    const page = document.querySelector("main > div");
    const [card, row] = [last, page].map(
        each => each.getBoundingClientRect().width
    );
    return Math.abs(card - row) <= 1;
}"""
# How many lines a text has.
LINES = """text => {
    const range = document.createRange();
    range.selectNodeContents(text);
    // Firefox also gives the place where a line may break, which has no width.
    const pieces = [...range.getClientRects()].filter(each => each.width > 0);
    return new Set(pieces.map(each => each.top)).size;
}"""
# How far the text of a circle is from its centre, in parts of its radius.
REACH = """text => {
    const circle = text.closest(".circle").getBoundingClientRect();
    const radius = circle.width / 2;
    const [x, y] = [circle.left + radius, circle.top + radius];
    const range = document.createRange();
    range.selectNodeContents(text);
    return Math.max(...[...range.getClientRects()].flatMap(each =>
        [each.left, each.right].flatMap(side => [each.top, each.bottom].map(
            end => Math.hypot(side - x, end - y) / radius
        ))
    ));
}"""

# Whether a title is the top thing at its own place and at the edge above it.
COVERS = """title => {
    const card = title.parentElement.getBoundingClientRect();
    const { left, top, height } = title.getBoundingClientRect();
    const middle = left + 40;
    return [card.top + 4, top + height / 2].every(
        y => document.elementFromPoint(middle, y) === title
    );
}"""


async def box(found: Locator) -> FloatRect:
    place = await found.bounding_box()
    assert place is not None
    return place


@in_each_browser
def test_sum(browser: str, tmp_path: Path) -> None:
    """A computer's 0.1 + 0.2 is 0.3 for a person, and big numbers stay."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        step = {"low": 0, "high": 1, "step": 0.1}
        big = 9_007_199_254_740_991
        return [
            Slider("Share", SUM, on_change=print, **step),
            NumberBox("Weight", SUM, on_change=print, **step),
            NumberBox("Big", big, low=0, high=big, on_change=print),
        ]

    async def check(tab: Tab, _: Sample) -> None:
        await expect(tab.locator("output")).to_have_text("0.3")
        await expect(tab.get_by_label("Weight", exact=True)).to_have_value(
            "0.3"
        )
        await expect(tab.get_by_label("Big", exact=True)).to_have_value(
            "9007199254740991"
        )

    run(browser, tmp_path, build, check)


@in_each_browser
def test_commas(browser: str, tmp_path: Path) -> None:
    """A long count has commas, wherever a part shows one."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        branch = Branch("Pages", Text("a"), done=1284, total=1_000_000)
        return [
            Choice(
                "Show",
                {"all": "All", "new": "New"},
                chosen="all",
                on_choose=print,
                counts={"all": 1_000_000, "new": 12},
            ),
            Fold("Old", Text("inside"), count=1284),
            Tree("Goal", {"a": branch}),
        ]

    async def check(tab: Tab, _: Sample) -> None:
        counts = tab.locator(".choice .status")
        await expect(counts).to_have_text(["1,000,000", "12"])
        await expect(tab.locator("summary")).to_have_text("Old (1,284)")
        count = tab.locator(".tile .count")
        await expect(count).to_have_text("1,284/1,000,000")

    run(browser, tmp_path, build, check)


@in_each_browser
def test_face(browser: str, tmp_path: Path) -> None:
    """The square beside a post shows whole characters that fit in it."""
    faces = {
        "🦊 Fox": "🦊",
        "👩🏽‍💻 Priya": "👩🏽‍💻",
        "👩🏽‍💻": "👩🏽‍💻",
        "王秀英": "王",
        "王秀": "王秀",
        "Đặng": "Đ",
        "You": "You",
        "": "",
    }

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [Post(name, Text("hi"), time="now") for name in faces]

    async def check(tab: Tab, _: Sample) -> None:
        found = tab.locator(".face")
        await expect(found).to_have_text(list(faces.values()))
        for face in await found.all():
            assert await face.evaluate(LINES) <= 1

    run(browser, tmp_path, build, check)


@in_each_browser
def test_circle(browser: str, tmp_path: Path) -> None:
    """A long number stays inside the circle of a tree."""
    branches = {"a": Branch("A", Text("a"), done=1, total=2)}
    texts = ("1,284/1,000,000", "1,000,000,000", "12/20")

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [Tree("Goal", branches, text=text) for text in texts]

    async def check(tab: Tab, _: Sample) -> None:
        found = tab.locator(".circle b")
        await expect(found).to_have_text(list(texts))
        for text in await found.all():
            assert await text.evaluate(REACH) < 1
        split, long, short = await found.all()
        assert await split.evaluate(LINES) == len(texts[0].split("/"))
        assert await long.evaluate(LINES) == 1
        await expect(short).to_have_css("font-size", "18px")

    run(browser, tmp_path, build, check)


def test_word_in_a_circle(tmp_path: Path) -> None:
    """A word in the circle of a tree keeps its size."""
    branches = {"a": Branch("A", Text("a"), done=1, total=2)}

    async def check(tab: Tab, _: Sample) -> None:
        word = tab.locator(".circle b")
        await expect(word).to_have_css("font-size", "18px")
        assert await word.evaluate(REACH) < 1
        assert await word.evaluate(LINES) == 1

    run(
        "chromium",
        tmp_path,
        lambda _: [Tree("Goal", branches, text="Complete")],
        check,
    )


@in_each_browser
def test_folded_sidebar(browser: str, tmp_path: Path) -> None:
    """A folded link shows a whole emoji, also one of several signs."""

    def pages(_: Sample) -> dict[str, Page]:
        links = [Link("👩🏽\u200d💻 Team", "one"), Link("🇳🇴 Norway", "one")]
        return {"one": Page("One", sidebar=Sidebar("Teams", *links))}

    async def check(tab: Tab, _: Sample) -> None:
        await tab.set_viewport_size({"width": 800, "height": 800})
        await tab.evaluate("location.hash = 'one'")
        letters = tab.locator("nav .letter")
        await expect(letters).to_have_text(["👩🏽\u200d💻", "🇳🇴"])

    run(browser, tmp_path, lambda _: [], check, pages)


@in_each_browser
@pytest.mark.parametrize("size", [WINDOW, PHONE], ids=["window", "phone"])
def test_long_question(
    browser: str, tmp_path: Path, size: ViewportSize
) -> None:
    """The title and the buttons of a question stay, and its text scrolls."""

    def pages(app: Sample) -> dict[str, Page]:
        ask = partial(app.hear, "ask")
        over = Question(
            "Rename it?",
            Text("Call the landlord about the damp. " * 60),
            TextBox("Name", button="Rename", on_enter=print),
            Button("Cancel", ask),
            on_cancel=ask,
        )
        few = Question("Sure?", Text("Yes?"), Button("No", ask), on_cancel=ask)
        overs = {"many": over, "few": few}
        return {name: Page(name, over=each) for name, each in overs.items()}

    async def check(tab: Tab, _: Sample) -> None:
        await tab.set_viewport_size(size)
        await tab.evaluate("location.hash = 'many'")
        await expect(tab.get_by_role("textbox")).to_be_focused()
        title = tab.get_by_role("heading", name="Rename it?")
        await expect(title).to_be_in_viewport(ratio=1)
        cancel = tab.get_by_role("button", name="Cancel")
        await expect(cancel).to_be_in_viewport(ratio=1)
        text = tab.get_by_role("dialog").locator(".text")
        # The keyboard can scroll it.
        await text.focus()
        await expect(text).to_be_focused()
        await tab.keyboard.press("End")
        await tab.wait_for_function(
            "() => document.activeElement.scrollTop > 0"
        )
        await tab.evaluate("location.hash = 'few'")
        text = tab.get_by_role("dialog").locator(".text")
        await expect(text).to_have_text("Yes?")
        await expect(text).not_to_have_attribute("tabindex", "0")

    run(browser, tmp_path, lambda _: [], check, pages)


@in_each_browser
def test_as_typed(browser: str, tmp_path: Path) -> None:
    """A text of the user keeps its backticks, and one of the app has code."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [Text(CODE, as_typed=True), Text(CODE)]

    async def check(tab: Tab, _: Sample) -> None:
        typed, coded = await tab.locator("p.text").all()
        await expect(typed).to_have_text(CODE)
        await expect(coded).to_have_text(CODE.replace("`", ""))
        await expect(coded.locator("code")).to_have_text("code")

    run(browser, tmp_path, build, check)


@in_each_browser
def test_title_as_typed(browser: str, tmp_path: Path) -> None:
    """A section title of the user keeps its backticks too."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [Section(CODE, as_typed=True), Section(CODE)]

    async def check(tab: Tab, _: Sample) -> None:
        await expect(tab.locator("h2")).to_have_count(2)
        typed, coded = await tab.locator("h2").all()
        await expect(typed).to_have_text(CODE)
        await expect(coded).to_have_text(CODE.replace("`", ""))
        await expect(coded.locator("code")).to_have_text("code")

    run(browser, tmp_path, build, check)


@in_each_browser
def test_line_breaks(browser: str, tmp_path: Path) -> None:
    """A checkbox and a bullet keep the line breaks of their text."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        text = "Milk\nEggs\nBread"
        return [
            Checkbox(text, checked=False, on_change=print),
            Bullets(text),
            Bullets(text, mark="good"),
        ]

    async def check(tab: Tab, _: Sample) -> None:
        await expect(tab.locator("li")).to_have_count(2)
        texts = [tab.locator("label span"), *await tab.locator("li").all()]
        for text in texts:
            assert "Milk\nEggs\nBread" in await text.inner_text()

    run(browser, tmp_path, build, check)


@in_each_browser
def test_question_buttons(browser: str, tmp_path: Path) -> None:
    """Only the last text box shares the line of its button with Cancel."""
    word = "Donaudampfschifffahrtsgesellschaftskapitän"

    def pages(app: Sample) -> dict[str, Page]:
        ask = partial(app.hear, "ask")
        over = Question(
            "Name them",
            Button("Help", ask),
            TextBox("First", button="Set", on_enter=print),
            TextBox("Last", button=word, on_enter=print),
            Button("Cancel", ask),
            on_cancel=ask,
        )
        return {"ask": Page("Ask", over=over)}

    async def check(tab: Tab, _: Sample) -> None:
        await tab.set_viewport_size(PHONE)
        await tab.evaluate("location.hash = 'ask'")
        dialog = tab.get_by_role("dialog")
        await expect(dialog).to_be_visible()

        async def place(
            role: Literal["button", "textbox"], name: str
        ) -> FloatRect:
            box = await dialog.get_by_role(role, name=name).bounding_box()
            assert box is not None
            return box

        first = await place("textbox", "First")
        last = await place("textbox", "Last")
        assert last["width"] > first["width"]
        right = last["x"] + last["width"]
        helps = await place("button", "Help")
        assert helps["x"] + helps["width"] == pytest.approx(right, abs=1)
        beside = await place("button", "Set")
        assert beside["y"] == pytest.approx(first["y"], abs=1)
        # The long word breaks, so that the question does not scroll sideways.
        save = await place("button", word)
        cancel = await place("button", "Cancel")
        assert save["x"] + save["width"] == pytest.approx(right, abs=1)
        assert cancel["y"] == pytest.approx(save["y"], abs=1)
        assert cancel["x"] >= last["x"] - 1
        assert not await dialog.evaluate("""
            (card) => card.scrollWidth > card.clientWidth
        """)

    run(browser, tmp_path, lambda _: [], check, pages)


@in_each_browser
@pytest.mark.parametrize("size", [WINDOW, PHONE], ids=["window", "phone"])
def test_question_of_many_parts(
    browser: str, tmp_path: Path, size: ViewportSize
) -> None:
    """The title stays in sight above a question with a long list."""

    def pages(app: Sample) -> dict[str, Page]:
        ask = partial(app.hear, "ask")
        over = Question(
            "Delete them?",
            Bullets(*(f"Song {each}" for each in range(60))),
            TextBox("Name", button="Delete", on_enter=print),
            on_cancel=ask,
        )
        return {"ask": Page("Ask", over=over)}

    async def check(tab: Tab, _: Sample) -> None:
        await tab.set_viewport_size(size)
        await tab.evaluate("location.hash = 'ask'")
        await expect(tab.get_by_role("textbox")).to_be_focused()
        title = tab.get_by_role("heading", name="Delete them?")
        await expect(title).to_be_in_viewport(ratio=1)
        # Nothing of the list shows above the title or through it.
        assert await title.evaluate(COVERS)

    run(browser, tmp_path, lambda _: [], check, pages)


@in_each_browser
def test_lower_window(browser: str, tmp_path: Path) -> None:
    """The keyboard can scroll a text that no longer fits after a resize."""

    def pages(app: Sample) -> dict[str, Page]:
        ask = partial(app.hear, "ask")
        text = Text("Call the landlord about the damp. " * 10)
        over = Question("Sure?", text, Button("No", ask), on_cancel=ask)
        return {"ask": Page("Ask", over=over)}

    async def check(tab: Tab, _: Sample) -> None:
        await tab.evaluate("location.hash = 'ask'")
        text = tab.get_by_role("dialog").locator(".text")
        await expect(text).to_be_visible()
        await expect(text).not_to_have_attribute("tabindex", "0")
        await tab.set_viewport_size({"width": 720, "height": 200})
        await expect(text).to_have_attribute("tabindex", "0")
        await tab.set_viewport_size({"width": 720, "height": 800})
        await expect(text).not_to_have_attribute("tabindex", "0")

    run(browser, tmp_path, lambda _: [], check, pages)


@in_each_browser
def test_beside_a_wide_column(browser: str, tmp_path: Path) -> None:
    """A wide column does not squeeze a checkbox or bullets beside it."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        name = "Call the landlord\nToday"
        box = Checkbox(name, checked=False, on_change=print)
        notes = Text("The damp in the bathroom is back. " * 9)
        return [
            Table(
                "Tasks",
                {"Task": "text", "Steps": "text", "Notes": "wide"},
                [(box, Bullets(name), notes)],
            )
        ]

    async def check(tab: Tab, _: Sample) -> None:
        for look in ("td label span", "td li"):
            text = tab.locator(look)
            await expect(text).to_be_visible()
            assert await text.evaluate(LINES) == len(("Call", "Today"))

    run(browser, tmp_path, build, check)


@in_each_browser
@pytest.mark.parametrize("kind", ["text", "number", "wide"])
def test_line_break_in_a_cell(browser: str, tmp_path: Path, kind: str) -> None:
    """A text in a table keeps its line breaks, as it does elsewhere."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        rows = [("Milk\nEggs\nBread", "Bring a bag. " * 20)]
        return [Table("List", {"Buy": kind, "Notes": "wide"}, rows)]

    async def check(tab: Tab, _: Sample) -> None:
        text = tab.locator("td .text").first
        await expect(text).to_be_visible()
        assert await text.evaluate(LINES) == len(("Milk", "Eggs", "Bread"))

    run(browser, tmp_path, build, check)


@in_each_browser
@pytest.mark.parametrize("spacing", ["compact", "roomy"])
def test_narrow_window(browser: str, tmp_path: Path, spacing: str) -> None:
    """Number cards do not make a narrow window scroll sideways."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        numbers = tuple(Number(str(each), "1,284") for each in range(4))
        return [numbers, Section("Card", Text("Some text"))]

    async def check(tab: Tab, _: Sample) -> None:
        await tab.evaluate(
            "spacing => document.documentElement.dataset.spacing = spacing",
            spacing,
        )
        for width in (253, 320, 390, 1280):
            await tab.set_viewport_size({"width": width, "height": 800})
            await tab.wait_for_function(FITS)
        for card in (await tab.locator(".number").all())[:2]:
            await expect(card).to_be_visible()
        # The page puts the cards side by side a moment after the window grows.
        await tab.wait_for_function(SIDE_BY_SIDE)

    run(browser, tmp_path, build, check)


@in_each_browser
@pytest.mark.parametrize("width", [360, 375, 390])
def test_last_of_three(browser: str, tmp_path: Path, width: int) -> None:
    """The last of three number cards covers a whole row on a phone."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [tuple(Number(str(each), "1,284") for each in range(3))]

    async def check(tab: Tab, _: Sample) -> None:
        await expect(tab.locator(".number")).to_have_count(3)
        await tab.set_viewport_size({"width": width, "height": 800})
        await tab.evaluate("document.documentElement.dataset.spacing = 'roomy'")
        # The page counts its columns again a moment after the spacing grows.
        await tab.wait_for_function(LAST_FILLS_ROW)

    run(browser, tmp_path, build, check)


@in_each_browser
def test_link_in_a_table(browser: str, tmp_path: Path) -> None:
    """A long link has the width of a text, and a short one its own."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        name = "Q3 Board Deck, FINAL (revised) v12 [approved by legal].pdf"
        rows = [
            (FILE, FILE, Link(name, "one")),
            ("J", "Jo", Link("J", "one")),
        ]
        return [Table("Files", ["Name", "Owner", "Link"], rows)]

    async def check(tab: Tab, _: Sample) -> None:
        await tab.set_viewport_size({"width": 720, "height": 800})
        long, short = await tab.locator("td a").all()
        assert (await box(long))["width"] > LEAST
        assert await long.evaluate(LINES) < MOST_LINES
        assert (await box(short))["width"] < MOST_LETTER

    run(browser, tmp_path, build, check)


def test_no_references(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The bibliography says that it has nothing to check."""
    monkeypatch.syspath_prepend(EXAMPLES)
    app = session.find("bibliography")
    assert issubclass(app, LocalApp)
    monkeypatch.setattr("bibliography.ENTRIES", {})

    async def check() -> None:
        async with open_tab("chromium", url) as tab:
            await expect(tab.get_by_text("No references")).to_be_visible()

    with serve_app(app(), tmp_path, EXAMPLES / "bibliography.py") as url:
        shared.run(check())


def test_no_picture(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Videos shows a video that it has no picture of."""
    monkeypatch.syspath_prepend(EXAMPLES)
    app = session.find("videos")
    assert issubclass(app, LocalApp)
    videos = [{"title": name, "length": "1:05"} for name in ("Cats", "Birds")]
    downloads = [{"video": videos[1], "state": "finished"}]
    data = {"found": "link", "videos": videos, "downloads": downloads}

    async def check() -> None:
        async with open_tab("chromium", url) as tab:
            await expect(tab.get_by_label("Birds")).to_be_visible()
            await expect(tab.get_by_text("Birds", exact=True)).to_have_count(2)
            await expect(tab.locator("main img")).to_have_count(1)

    file = EXAMPLES / "videos.py"
    with serve_app(app.model_validate(data), tmp_path, file) as url:
        shared.run(check())
