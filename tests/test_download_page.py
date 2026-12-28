"""Tests of the parts that `examples/videos.py` uses."""

import re
import signal
from collections.abc import Awaitable, Callable
from functools import partial
from pathlib import Path

import pytest
from browsers import in_each_browser, open_tab, serve_app, shared
from playwright.async_api import Page as Tab
from playwright.async_api import ViewportSize, expect
from sample import Sample, run

from dreamland import (
    Button,
    Checkbox,
    DateBox,
    Dropdown,
    Field,
    Fold,
    Heading,
    List,
    LocalApp,
    NumberBox,
    Part,
    ProgressBar,
    Section,
    Text,
    TextBox,
    session,
)

EXAMPLE = Path(__file__).parents[1] / "examples" / "videos.py"
PHONE: ViewportSize = {"width": 390, "height": 844}

# A number that is not 0.
STARTED = re.compile(r"[1-9]")


def count(app: Sample) -> Text:
    return Text(f"heard {len(app.heard)}")


async def heard(tab: Tab, app: Sample, *texts: str) -> None:
    """Wait until the app has heard these texts, and no others.

    The page must show `count(app)`.
    """
    counted = tab.get_by_text(f"heard {len(texts)}", exact=True)
    await expect(counted).to_be_visible()
    # One more may come by mistake.
    await tab.wait_for_timeout(200)
    assert app.heard == list(texts)


@in_each_browser
def test_read(browser: str, tmp_path: Path) -> None:
    """Texts, headings and sections show, and a fold opens and stays open."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        return [
            (Heading("Top"), Text("plain"), Text("odd", kind="error")),
            Section("Second", Text("<b>1</b>\n2", kind="code")),
            Text("loose", kind="quiet"),
            Fold(
                "More",
                Text(f"heard {len(app.heard)}"),
                Text("inside"),
                count=len(app.heard),
            ),
            Button("Go", partial(app.hear, "go"), kind="main"),
        ]

    async def check(tab: Tab, _: Sample) -> None:
        await expect(tab.get_by_role("heading", level=2)).to_have_text("Second")
        await expect(tab.get_by_role("heading", level=3)).to_have_text("Top")
        await expect(tab.locator(".card")).to_have_count(3)
        await expect(tab.get_by_text("<b>1</b>")).to_be_visible()
        inside = tab.get_by_text("inside")
        await expect(inside).to_be_hidden()
        await tab.get_by_text("More (0)").click()
        await expect(inside).to_be_visible()
        await tab.get_by_role("button", name="Go").click()
        await expect(tab.get_by_text("More (1)")).to_be_visible()
        await expect(tab.get_by_text("heard 1")).to_be_visible()

    run(browser, tmp_path, build, check)


@in_each_browser
def test_dropdown(browser: str, tmp_path: Path) -> None:
    """A dropdown shows what is chosen, and tells the app of a choice."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        return [
            count(app),
            Dropdown(
                "Age",
                {"old": "Old", "new": "New"},
                chosen=app.text,
                on_choose=app.take,
            ),
        ]

    async def check(tab: Tab, app: Sample) -> None:
        box = tab.get_by_role("combobox", name="Age")
        await expect(box).to_have_value("old")
        await box.select_option(label="New")
        await heard(tab, app, "new")
        await expect(box).to_have_value("new")
        with app.change():
            app.text = "old"
        await expect(box).to_have_value("old")

    run(browser, tmp_path, build, check)


@in_each_browser
def test_checkbox(browser: str, tmp_path: Path) -> None:
    """A ticked choice is not struck through, and has a note."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        return [
            count(app),
            Checkbox(
                "Cats",
                note="1:05",
                checked=True,
                on_change=lambda ticked: app.hear(f"{ticked}"),
                kind="choice",
            ),
        ]

    async def check(tab: Tab, app: Sample) -> None:
        text = tab.get_by_text("Cats")
        await expect(text).to_have_css("text-decoration-line", "none")
        await expect(tab.get_by_text("1:05")).to_be_visible()
        await text.click()
        await heard(tab, app, "False")

    run(browser, tmp_path, build, check)


@in_each_browser
def test_progress(browser: str, tmp_path: Path) -> None:
    """A bar has segments that match its total."""

    def build(_: Sample) -> list[Part | tuple[Part, ...]]:
        return [
            ProgressBar("tasks", done=18, total=24),
            ProgressBar("steps", done=70.5, total=282),
            ProgressBar("unknown", done=None, total=100),
        ]

    async def check(tab: Tab, _: Sample) -> None:
        async def widths(name: str) -> list[str]:
            bar = tab.get_by_role("progressbar", name=name)
            found: list[str] = await bar.locator("b").evaluate_all(
                "parts => parts.map(part => part.style.width)"
            )
            return found

        assert await widths("tasks") == ["100%"] * 18 + ["0%"] * 6
        assert await widths("steps") == ["100%", "50%"] + ["0%"] * 4
        assert await widths("unknown") == ["0%"] * 20
        bar = tab.get_by_role("progressbar", name="tasks")
        await expect(bar).to_have_attribute("aria-valuenow", "18")
        bar = tab.get_by_role("progressbar", name="unknown")
        assert await bar.get_attribute("aria-valuenow") is None

    run(browser, tmp_path, build, check)


@in_each_browser
def test_field(browser: str, tmp_path: Path) -> None:
    """A box with a text keeps what is typed until the app has it."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        return [count(app), TextBox("Name", text=app.text, on_enter=app.take)]

    async def check(tab: Tab, app: Sample) -> None:
        box = tab.get_by_role("textbox", name="Name")
        await expect(box).to_have_value("old")
        with app.change():
            app.text = "newer"
        await expect(box).to_have_value("newer")
        # A change by the app does not disturb the user.
        await box.fill(" mine ")
        with app.change():
            app.text = "other"
        await tab.wait_for_timeout(300)
        await expect(box).to_have_value(" mine ")
        # Enter, then leaving the box, sends it once.
        await box.press("Enter")
        await expect(box).to_have_value("mine")
        await box.blur()
        await heard(tab, app, " mine ")
        await box.fill("left")
        await box.blur()
        await heard(tab, app, " mine ", "left")
        # What the app refuses stays, so that the user can change it.
        await box.fill("bad")
        await box.blur()
        await expect(tab.get_by_role("alert")).to_contain_text("Not this")
        await expect(box).to_have_value("bad")
        await box.focus()
        await box.blur()
        # It gets another try.
        await heard(tab, app, " mine ", "left", "bad", "bad")

    run(browser, tmp_path, build, check)


@in_each_browser
def test_field_error(browser: str, tmp_path: Path) -> None:
    """A screen reader reads what is wrong in a field with its box."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        boxes = (
            TextBox("Name", on_enter=app.take),
            NumberBox("Count", 1, on_change=lambda _: None),
            DateBox("Day", None, on_change=lambda _: None),
            Dropdown("Kind", {"a": "A"}, chosen="a", on_choose=app.take),
        )
        return [Field("Title", box, error=app.text) for box in boxes]

    async def check(tab: Tab, app: Sample) -> None:
        boxes = [
            tab.get_by_label(label, exact=True)
            for label in ("Name", "Count", "Day", "Kind")
        ]
        await expect(tab.get_by_role("alert")).to_have_text(["old"] * 4)
        for box in boxes:
            await expect(box).to_have_accessible_description("old")
            await expect(box).to_have_attribute("aria-invalid", "true")
        with app.change():
            app.text = ""
        await expect(tab.get_by_role("alert")).to_have_count(0)
        for box in boxes:
            await expect(box).to_have_accessible_description("")
            await expect(box).not_to_have_attribute("aria-invalid", "true")

    run(browser, tmp_path, build, check)


@in_each_browser
def test_equal_messages(browser: str, tmp_path: Path) -> None:
    """The user can dismiss two messages that say the same."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        def fail() -> None:
            app.show("Not this one.", kind="error")
            app.take("bad")

        return [Button("Fail", fail)]

    async def check(tab: Tab, _: Sample) -> None:
        messages = tab.get_by_role("alert")
        await tab.get_by_role("button", name="Fail").click()
        for count in (2, 1):
            await expect(messages).to_have_count(count)
            await tab.get_by_role("button", name="Dismiss").first.click()
        await expect(messages).to_have_count(0)

    run(browser, tmp_path, build, check)


@in_each_browser
def test_new(browser: str, tmp_path: Path) -> None:
    """A box for something new, without a button, is sent on leaving it."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        return [count(app), TextBox("Name", on_enter=app.take)]

    async def check(tab: Tab, app: Sample) -> None:
        box = tab.get_by_role("textbox", name="Name")
        await box.fill("one")
        await box.blur()
        await expect(box).to_have_value("")
        await box.fill("two")
        await box.press("Enter")
        await expect(box).to_have_value("")
        await box.blur()
        await heard(tab, app, "one", "two")

    run(browser, tmp_path, build, check)


@in_each_browser
def test_search(browser: str, tmp_path: Path) -> None:
    """The app hears each key, and its text shows after the user left."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        rows = (row for row in ("ab", "abc", "b") if app.text in row)
        return [
            count(app),
            TextBox("Find", text=app.text, on_type=app.take),
            List(Text(row) for row in rows),
        ]

    async def check(tab: Tab, app: Sample) -> None:
        box = tab.get_by_role("textbox", name="Find")
        await box.fill("")
        await box.press_sequentially("ab ")
        await expect(tab.locator("li")).to_have_text(["ab", "abc"])
        await heard(tab, app, "", "a", "ab", "ab ")
        await expect(box).to_have_value("ab ")
        await box.press("Enter")
        await box.blur()
        await expect(box).to_have_value("ab")
        await heard(tab, app, "", "a", "ab", "ab ")

    run(browser, tmp_path, build, check)


@in_each_browser
def test_kinds(browser: str, tmp_path: Path) -> None:
    """A password is hidden, and a box of lines takes Enter as a new line."""

    def build(app: Sample) -> list[Part | tuple[Part, ...]]:
        return [
            count(app),
            TextBox("Secret", on_enter=app.hear, kind="password"),
            TextBox("Lines", text=app.text, on_enter=app.take, kind="lines"),
        ]

    async def check(tab: Tab, app: Sample) -> None:
        secret = tab.get_by_label("Secret")
        await expect(secret).to_have_attribute("type", "password")
        box = tab.get_by_label("Lines")
        await box.fill("one")
        await box.press("End")
        await box.press("Enter")
        await box.press_sequentially("two")
        await box.blur()
        await heard(tab, app, "one\ntwo")

    run(browser, tmp_path, build, check)


def test_mistakes() -> None:
    """A part that cannot work says why."""
    with pytest.raises(ValueError, match="'Name' needs an on_enter"):
        TextBox("Name", button="Go", on_type=print)
    with pytest.raises(ValueError, match="'Name' needs an on_enter"):
        TextBox("Name")
    with pytest.raises(ValueError, match="'Age' has no option 'x'"):
        Dropdown("Age", ["a", "b"], chosen="x", on_choose=print)
    for done, total in ((1, 0), (-1, 5), (6, 5)):
        with pytest.raises(ValueError, match=f"show {done} of {total}"):
            ProgressBar("Bar", done=done, total=total)


def example(monkeypatch: pytest.MonkeyPatch) -> LocalApp:
    monkeypatch.syspath_prepend(EXAMPLE.parent)
    app = session.find(EXAMPLE.stem)
    assert issubclass(app, LocalApp)
    return app()


def run_example(
    browser: str,
    folder: Path,
    app: LocalApp,
    check: Callable[[Tab], Awaitable[None]],
) -> None:
    async def open_and_check() -> None:
        async with open_tab(browser, url) as tab:
            await check(tab)

    with serve_app(app, folder, EXAMPLE) as url:
        shared.run(open_and_check())


@in_each_browser
def test_example_choices(
    browser: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The user can change the choices, and a password is not saved."""

    async def check(tab: Tab) -> None:
        button = partial(tab.get_by_role, "button")
        await tab.get_by_role("combobox", name="Quality").select_option(
            "Sound only"
        )
        await tab.get_by_text("Subtitles", exact=True).click()
        await button(name="Change…").click()
        await expect(tab.get_by_text("~/Movies")).to_be_visible()
        languages = tab.get_by_role("textbox", name="Languages")
        await languages.fill("")
        await languages.blur()
        await expect(tab.get_by_role("alert")).to_contain_text("Type a")
        await button(name="Dismiss").click()
        await tab.get_by_text("All options").click()
        await tab.get_by_label("Search").fill("password")
        await expect(tab.locator("li")).to_have_count(2)
        await tab.get_by_label("--password").fill("secret")
        await tab.get_by_label("Search").fill("playlist")
        await tab.get_by_label("--no-playlist").click()
        await expect(button(name="Unset")).to_have_count(2)
        await button(name="Unset --no-playlist").click()
        await expect(
            tab.get_by_role("checkbox", name="--no")
        ).not_to_be_checked()
        await expect(button(name="Unset")).to_have_count(1)

    run_example(browser, tmp_path, example(monkeypatch), check)
    assert "secret" not in (tmp_path / "data.json").read_text()


@in_each_browser
def test_example_phone(
    browser: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """On a phone, the open fold of the preset is as wide as its card."""

    async def check(tab: Tab) -> None:
        await tab.set_viewport_size(PHONE)
        await tab.get_by_text("Change this preset").click()
        fold = await tab.locator("details").first.bounding_box()
        preset = await tab.get_by_role("combobox", name="Preset").bounding_box()
        assert fold is not None
        assert preset is not None
        assert fold["width"] > PHONE["width"] * 0.8
        assert fold["y"] >= preset["y"] + preset["height"]

    run_example(browser, tmp_path, example(monkeypatch), check)


@in_each_browser
def test_example_presets(
    browser: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The user can add, rename, save and delete presets."""

    async def check(tab: Tab) -> None:
        button = partial(tab.get_by_role, "button")
        preset = tab.get_by_role("combobox", name="Preset")
        name = tab.get_by_role("textbox", name="Name of the preset")
        languages = tab.get_by_role("textbox", name="Languages")
        await languages.fill("nl")
        await tab.get_by_text("Change this preset").click()
        await button(name="Delete it").click()
        await expect(tab.get_by_role("alert")).to_contain_text("only preset")
        await button(name="Dismiss").click()
        await name.fill("Mine")
        await button(name="Save as a new preset").click()
        await expect(preset).to_have_value("Mine")
        await expect(name).to_have_value("")
        await preset.select_option("Standard (default)")
        await expect(languages).to_have_value("en")
        await preset.select_option("Mine")
        await expect(languages).to_have_value("nl")
        await languages.fill("it")
        await button(name="Save the choices in it").click()
        await name.fill("Ours")
        await button(name="Rename it").click()
        await expect(preset).to_have_value("Ours")
        await button(name="Make it the default").click()
        await preset.select_option("Standard")
        await expect(languages).to_have_value("en")
        await button(name="Delete it").click()
        await expect(preset.locator("option")).to_have_text(["Ours (default)"])
        await button(name="Undo").click()
        await expect(preset).to_have_value("Standard")
        await expect(languages).to_have_value("en")
        await languages.fill("fr")
        await preset.focus()
        await preset.select_option("Ours (default)")
        await expect(languages).to_have_value("it")
        await button(name="Undo").click()
        await expect(languages).to_have_value("fr")
        await button(name="Delete it").click()
        await expect(preset.locator("option")).to_have_text(["Ours (default)"])
        await expect(languages).to_have_value("it")
        # Undo brings back the deleted preset and keeps the newer one.
        await name.fill("New")
        await button(name="Save as a new preset").click()
        await expect(preset).to_have_value("New")
        await button(name="Undo").click()
        await expect(preset).to_have_value("Standard")
        await expect(languages).to_have_value("fr")
        await expect(preset.locator("option")).to_have_text([
            "Ours (default)",
            "New",
            "Standard",
        ])

    run_example(browser, tmp_path, example(monkeypatch), check)


@in_each_browser
def test_example_links(
    browser: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The answer for a link does not count once there is another link."""

    async def check(tab: Tab) -> None:
        link = tab.get_by_role("textbox", name="Link")
        for text in ("private", "cats"):
            await link.fill(text)
            await link.press("Enter")
        await expect(tab.get_by_role("img")).to_have_count(3)
        await expect(link).to_have_accessible_description("")

    run_example(browser, tmp_path, example(monkeypatch), check)


@in_each_browser
def test_example_focus(
    browser: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """With the keyboard, the focus stays near a button that goes away."""

    async def check(tab: Tab) -> None:
        link = tab.get_by_role("textbox", name="Link")
        await link.fill("private")
        await link.press("Enter")
        again = tab.get_by_role("button", name="Try again, signed in")
        await again.press("Enter")
        await expect(again).to_have_count(0)
        card = tab.locator(".card").filter(has=link)
        await expect(card).to_be_focused()

    run_example(browser, tmp_path, example(monkeypatch), check)


@in_each_browser
def test_example_downloads(
    browser: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The user can look up, pick, download, pause and remove videos."""

    async def look_up(tab: Tab) -> None:
        button = partial(tab.get_by_role, "button")
        link = tab.get_by_role("textbox", name="Link")
        await button(name="Look up").click()
        await expect(link).to_have_accessible_description("Paste a link first.")
        await link.fill("private")
        await button(name="Look up").click()
        await expect(link).to_have_accessible_description(
            "The website asks for a sign-in."
        )
        await tab.get_by_label("Browser").select_option("Safari")
        await button(name="Try again, signed in").click()
        await expect(link).to_have_accessible_description("")
        pictures = tab.get_by_role("img")
        await expect(pictures).to_have_count(3)
        for picture in await pictures.all():
            await expect(picture).to_have_js_property("naturalWidth", 320)
        everything = tab.get_by_label("All videos")
        await expect(everything).to_be_checked()
        await everything.click()
        await button(name="Download 0").click()
        await expect(tab.get_by_role("alert")).to_contain_text("Tick a video")
        await button(name="Dismiss").click()
        await tab.get_by_text("Cats").click()
        await button(name="Download 1").click()
        # A second click does not download it again.
        await button(name="Download 0").click()
        await expect(tab.get_by_role("alert")).to_contain_text("Tick a video")
        await button(name="Dismiss").click()

    async def check(tab: Tab) -> None:
        button = partial(tab.get_by_role, "button")
        await look_up(tab)
        bar = tab.get_by_role("progressbar", name="Cats")
        await expect(bar).to_have_attribute("aria-valuenow", STARTED)
        await button(name="Pause").click()
        await button(name="Resume all").click()
        await button(name="Pause").click()
        await button(name="Resume", exact=True).click()
        # It moves Cancel, and a click on a button that moves can be lost.
        await expect(button(name="Pause")).to_be_visible()
        await button(name="Cancel").click()
        await button(name="Retry").click()
        await expect(bar).to_have_attribute("aria-valuenow", STARTED)
        # Nothing is wider than the screen of a phone.
        await tab.set_viewport_size(PHONE)
        width = await tab.evaluate("document.documentElement.scrollWidth")
        assert width == PHONE["width"]
        await button(name="Cancel").click()
        await button(name="Remove").click()
        await expect(tab.get_by_role("heading", level=2)).to_have_count(2)

    run_example(browser, tmp_path, example(monkeypatch), check)


def test_example_quit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Quit stops Python as Control+C does."""
    app = example(monkeypatch)
    signals: list[int] = []
    monkeypatch.setattr(signal, "raise_signal", signals.append)

    async def check() -> None:
        async with open_tab("chromium", url) as tab:
            await tab.get_by_role("button", name="Quit").click()
            await tab.wait_for_timeout(1500)

    with serve_app(app, tmp_path) as url:
        shared.run(check())
    assert signals == [signal.SIGINT]
