"""Tests of the parts that `examples/progress.py` uses."""

import re
from functools import partial
from pathlib import Path

import pytest
from browsers import in_each_browser, open_tab, serve_app, shared
from playwright.async_api import Page as Tab
from playwright.async_api import ViewportSize, expect
from pydantic import ValidationError
from sample import Sample, run

from dreamland import (
    AreaChart,
    Branch,
    Button,
    LocalApp,
    Panel,
    Part,
    ProgressRing,
    Status,
    Table,
    Text,
    Tree,
    session,
)

EXAMPLE = Path(__file__).parents[1] / "examples" / "progress.py"
PHONE: ViewportSize = {"width": 390, "height": 844}


@in_each_browser
def test_read(browser: str, tmp_path: Path) -> None:
    """Panels, labels, rings and charts show what they are given."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [
            (
                Panel("Next", Text("build it")),
                Panel("Waiting", Status("now", kind="warning"), kind="warning"),
            ),
            (
                ProgressRing("Goal", done=199, total=200),
                ProgressRing("Nothing yet", done=0, total=0),
            ),
            AreaChart("Per day", [0, 0.25, 1]),
            AreaChart("One", [2]),
            AreaChart("None", []),
            AreaChart("Flat", [0, 0]),
        ]

    async def check(tab: Tab, _: Sample) -> None:
        panel = tab.get_by_role("group", name="Next")
        await expect(panel).to_contain_text("build it")
        panel = tab.get_by_role("group", name="Waiting")
        await expect(panel.get_by_text("now")).to_be_visible()
        ring = tab.get_by_role("progressbar", name="Goal")
        await expect(ring).to_have_text("99%")
        await expect(ring).to_have_attribute("aria-valuenow", "199")
        ring = tab.get_by_role("progressbar", name="Nothing yet")
        await expect(ring).to_have_text("0%")
        points = {
            "Per day: 0, 0.25, 1": "0,44 90,34 180,4",
            "One: 2": "0,4 180,4",
            "None:": "",
            "Flat: 0, 0": "0,44 180,44",
        }
        for name, expected in points.items():
            line = tab.get_by_role("img", name=name).locator("polyline")
            await expect(line).to_have_attribute("points", expected)

    run(browser, tmp_path, build, check)


@in_each_browser
def test_tree(browser: str, tmp_path: Path) -> None:
    """A selected tile shows its rows, and stays selected."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        count = len(app.heard)
        branches = {
            "a": Branch("First", Text(f"a{count}"), done=1, total=2),
            "b": Branch("Second", (Text("b"), Text("2")), done=0, total=0),
            "c": Branch(
                "Third",
                Button("Press", partial(app.hear, "c")),
                done=0,
                total=1,
            ),
        }
        if "gone" in app.heard:
            del branches["c"]
        return [
            Tree(
                "Goal",
                branches,
                text="1/3",
                note="done",
                done=1,
                total=3,
                selected="a",
            ),
            (Text("beside"), Tree("Empty", {})),
        ]

    async def check(tab: Tab, app: Sample) -> None:
        tree = tab.get_by_role("group", name="Goal")
        tile = partial(tree.get_by_role, "button")
        rows = tree.locator("li")
        ring = tree.get_by_role("progressbar", name="Goal")
        await expect(ring).to_contain_text("1/3")
        await expect(ring).to_have_attribute("aria-valuenow", "1")
        await expect(ring).to_have_attribute("aria-valuemax", "3")
        await expect(tile(name="First")).to_have_attribute(
            "aria-pressed", "true"
        )
        await expect(rows).to_have_text(["a0"])
        # From the circle to the tiles and from the tile to its row.
        await expect(tree.locator("path").first).to_have_attribute(
            "d", re.compile(r"^(M[^M]+){3}$")
        )
        await tile(name="Third").click()
        # The app changes the page, and the tile stays selected.
        await tile(name="Press").click()
        with app.change():
            app.hear("more")
        await expect(tile(name="Press")).to_be_visible()
        with app.change():
            app.hear("gone")
        await expect(rows).to_have_text(["a3"])
        await tile(name="Second").click()
        await expect(rows).to_have_text(["b2"])
        empty = tab.get_by_role("group", name="Empty")
        await expect(empty.get_by_role("button")).to_have_count(0)
        await expect(empty.get_by_role("progressbar")).to_have_count(0)

    run(browser, tmp_path, build, check)


@in_each_browser
def test_table_in_a_tree(browser: str, tmp_path: Path) -> None:
    """A table stays inside its tree, and shows all its columns."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        table = Table(
            "Tasks",
            {"Status": "text", "ID": "text", "Task": "wide", "Cost": "number"},
            [
                (
                    Status("approved", kind="info"),
                    Text("T-1234"),
                    Text("paint the garden fence green"),
                    Text("counted as T-1233"),
                )
            ],
        )
        branches = {
            "a": Branch("A", table, done=0, total=1),
            "b": Branch("B", Text("No tasks"), done=0, total=1),
        }
        return [Tree("Goal", branches, selected="a")]

    async def check(tab: Tab, _: Sample) -> None:
        tree = tab.locator(".tree")
        table = tree.locator(".table")
        # On a phone, the table scrolls.
        for width, may_scroll in [
            (390, True),
            *((width, False) for width in range(600, 1300, 20)),
        ]:
            await tab.set_viewport_size({"width": width, "height": 800})
            outer, inner = await tree.bounding_box(), await table.bounding_box()
            assert outer is not None
            assert inner is not None
            right = outer["x"] + outer["width"]
            assert inner["x"] + inner["width"] <= right + 1, width
            hidden = "node => node.scrollWidth - node.clientWidth"
            assert may_scroll or await table.evaluate(hidden) == 0, width
        # The tree keeps its layout when a branch without a table is chosen.
        await tab.set_viewport_size({"width": 850, "height": 800})
        tiles = tab.locator(".tiles")
        before = await tiles.bounding_box()
        await tab.get_by_role("button", name="B").click()
        await expect(tab.get_by_text("No tasks")).to_be_visible()
        assert await tiles.bounding_box() == before

    run(browser, tmp_path, build, check)


@in_each_browser
def test_tree_without_a_table(browser: str, tmp_path: Path) -> None:
    """Its rows stand beside its tiles, also where a table has no room."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        branch = Branch("A", Text("A row"), done=0, total=1)
        return [Tree("Goal", {"a": branch}, selected="a")]

    async def check(tab: Tab, _: Sample) -> None:
        await tab.set_viewport_size({"width": 850, "height": 800})
        tile = await tab.locator(".tile").bounding_box()
        row = await tab.locator(".tree > ul").bounding_box()
        assert tile is not None
        assert row is not None
        assert row["x"] > tile["x"] + tile["width"]

    run(browser, tmp_path, build, check)


def test_mistakes() -> None:
    """What a part cannot show is refused."""
    with pytest.raises(ValueError, match="ring 'Goal' cannot show 2 of 1"):
        ProgressRing("Goal", done=2, total=1)
    with pytest.raises(ValueError, match="branch 'A' cannot show -1 of 1"):
        Branch("A", done=-1, total=1)
    with pytest.raises(ValueError, match="tree 'Goal' cannot show 2 of 1"):
        Tree("Goal", {}, done=2, total=1)
    with pytest.raises(ValueError, match="tree 'Goal' has a total but no done"):
        Tree("Goal", {}, total=3)
    with pytest.raises(ValueError, match="'Goal' has no branch 'b'"):
        Tree("Goal", {}, selected="b")
    for value in (-1, float("inf")):
        with pytest.raises(ValidationError):
            AreaChart("Odd", [value])


@in_each_browser
def test_example(
    browser: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The example shows the facts of its data file."""
    monkeypatch.syspath_prepend(EXAMPLE.parent)
    app = session.find("progress")
    assert issubclass(app, LocalApp)

    async def check() -> None:
        async with open_tab(browser, url) as tab:
            goals = tab.get_by_role("group", name="G1", exact=True)
            await expect(goals).to_have_count(2)
            rows = goals.first.locator("tbody tr")
            await expect(rows).to_have_count(6)
            await goals.first.get_by_text("G1S5").click()
            await expect(rows).to_have_count(2)
            ring = goals.first.get_by_role("progressbar", name="G1")
            await expect(ring).to_contain_text("2/21")
            await tab.set_viewport_size(PHONE)
            width = await tab.evaluate("document.documentElement.scrollWidth")
            assert width == PHONE["width"]
            await tab.get_by_role("link", name="All folders").click()
            await expect(tab.locator("li")).to_have_count(4)
            await tab.get_by_role("link", name="Progress").click()
            await expect(goals).to_have_count(2)

    with serve_app(app(), tmp_path) as url:
        shared.run(check())


def test_large_numbers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The numbers of the example have commas."""
    text = (EXAMPLE.with_suffix("") / "data.json").read_text("utf-8")
    many = re.sub(r'"(total|chats|open)": \d+', r'"\1": 12840', text)
    (tmp_path / "large").mkdir()
    (tmp_path / "large" / "data.json").write_text(many, "utf-8")
    (tmp_path / "large.py").write_text(EXAMPLE.read_text("utf-8"), "utf-8")
    monkeypatch.syspath_prepend(tmp_path)
    app = session.find("large")
    assert issubclass(app, LocalApp)

    async def check() -> None:
        async with open_tab("chromium", url) as tab:
            values = tab.locator(".number.card .value")
            await expect(values.first).to_have_text(re.compile(r"of \d+,\d+$"))
            await expect(values.nth(2)).to_have_text(re.compile(r"^\d+,\d+$"))
            await expect(tab.get_by_text("12,840 chats").first).to_be_visible()
            await tab.get_by_role("link", name="All folders").click()
            await expect(tab.get_by_text("12,840 open").first).to_be_visible()

    with serve_app(app(), tmp_path) as url:
        shared.run(check())
