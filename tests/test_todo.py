"""Tests of the to-do app in real browsers."""

import re
from collections.abc import Iterator
from pathlib import Path
from shutil import copyfile

import pytest
from browsers import (
    TIMEOUT,
    blank_page,
    in_each_browser,
    press_copy,
    serve,
    shared,
)
from playwright.async_api import Locator, Page, ViewportSize, expect

APP = Path(__file__).parents[1] / "examples" / "todo.py"
PHONE: ViewportSize = {"width": 390, "height": 844}


@pytest.fixture(scope="module")
def url() -> Iterator[str]:
    with serve(APP) as port:
        yield f"http://localhost:{port}"


@in_each_browser
def test_start(browser: str, url: str) -> None:
    """The app starts and shows its title."""

    async def check() -> None:
        async with blank_page(browser) as page:
            await page.goto(url)
            heading = page.get_by_role("heading", name="To do")
            await expect(heading).to_be_visible(timeout=TIMEOUT)

    shared.run(check())


async def start(page: Page, url: str) -> None:
    await page.goto(url)
    await page.get_by_role("textbox").wait_for(timeout=TIMEOUT)


async def add(page: Page, *tasks: str) -> None:
    for task in tasks:
        await page.get_by_role("textbox").fill(task)
        await page.get_by_role("textbox").press("Enter")


def rows(page: Page) -> Locator:
    return page.locator("li label")


@in_each_browser
def test_add(browser: str, url: str) -> None:
    """Enter and Add each add a task, and the next one can be typed at once."""

    async def check() -> None:
        async with blank_page(browser) as page:
            await start(page, url)
            box = page.get_by_role("textbox", name="New task")
            await box.fill("Buy milk")
            await box.press("Enter")
            await page.keyboard.type("Read a book")
            await page.get_by_role("button", name="Add").click()
            await expect(rows(page)).to_have_text(["Buy milk", "Read a book"])
            await expect(box).to_have_value("")
            await expect(box).to_be_focused()

    shared.run(check())


@in_each_browser
def test_quick_presses(browser: str, url: str) -> None:
    """Presses in quick succession all arrive."""

    async def check() -> None:
        async with blank_page(browser) as page:
            await start(page, url)
            await page.get_by_role("textbox").evaluate("""box => {
                for (let i = 0; i < 20; i++) {
                    box.value = `${i}`;
                    box.form.requestSubmit();
                }
            }""")
            await expect(rows(page)).to_have_count(20)

    shared.run(check())


@in_each_browser
def test_keep(browser: str, tmp_path: Path) -> None:
    """An app finds its tasks again, and not those of another app."""
    other = tmp_path / "other.py"
    copyfile(APP, other)

    async def check() -> None:
        async with blank_page(browser) as first:
            with serve(APP) as port:
                url = f"http://localhost:{port}"
                await start(first, url)
                await add(first, "Buy milk")
            await first.close()
            page = await first.context.new_page()
            with serve(other, port):
                await start(page, url)
                await expect(rows(page)).to_have_count(0)
            with serve(APP, port):
                await start(page, url)
                await expect(rows(page)).to_have_text(["Buy milk"])

    shared.run(check())


@in_each_browser
def test_tick(browser: str, url: str) -> None:
    """A ticked task moves to the bottom, until it is unticked."""

    async def check() -> None:
        async with blank_page(browser) as page:
            await start(page, url)
            # The same text twice, so that the wrong one could be ticked.
            await add(page, "one", "same", "same")
            await page.get_by_role("checkbox").nth(1).click()
            await expect(rows(page)).to_have_text(["one", "same", "same"])
            boxes = page.get_by_role("checkbox")
            await expect(boxes.nth(1)).not_to_be_checked()
            await expect(boxes.nth(2)).to_be_checked()
            await boxes.nth(0).click()
            await expect(rows(page)).to_have_text(["same", "one", "same"])
            await page.reload()
            await expect(rows(page)).to_have_text(
                ["same", "one", "same"], timeout=TIMEOUT
            )
            struck = page.get_by_text("one")
            await expect(struck).to_have_css(
                "text-decoration-line", "line-through"
            )
            await boxes.nth(1).click()
            await expect(rows(page)).to_have_text(["one", "same", "same"])
            await expect(boxes.nth(0)).not_to_be_checked()

    shared.run(check())


@in_each_browser
@pytest.mark.parametrize("text", ["", "   "])
def test_empty_task(browser: str, text: str, url: str) -> None:
    """An empty task gives an error, which no other action takes away."""

    async def check() -> None:
        async with blank_page(browser) as page:
            await start(page, url)
            await page.clock.install()
            await add(page, "Buy milk")
            await add(page, text)
            alert = page.get_by_role("alert")
            await expect(alert).to_contain_text("Type a task first.")
            await expect(page.get_by_role("textbox")).to_have_value(text)
            await page.get_by_role("checkbox").click()
            await expect(page.get_by_role("checkbox")).to_be_checked()
            await page.clock.fast_forward(60_000)
            await expect(alert).to_be_visible()
            await alert.get_by_role("button", name="Dismiss").click()
            await expect(alert).to_have_count(0)

    shared.run(check())


@in_each_browser
def test_stale_message(browser: str, url: str) -> None:
    """The error about an empty task goes once a task is added."""

    async def check() -> None:
        async with blank_page(browser) as page:
            await start(page, url)
            await add(page, "")
            alert = page.get_by_role("alert")
            await expect(alert).to_contain_text("Type a task first.")
            await add(page, "Buy milk")
            await expect(rows(page)).to_have_text(["Buy milk"])
            await expect(alert).to_have_count(0)

    shared.run(check())


@in_each_browser
def test_double_click(browser: str, url: str) -> None:
    """A double-click ticks or deletes one task, not the next one too."""

    async def check() -> None:
        async with blank_page(browser) as page:
            await start(page, url)
            await add(page, "one", "two", "three", "four")
            boxes = page.get_by_role("checkbox")
            await rows(page).first.dblclick()
            await expect(rows(page)).to_have_text([
                "two",
                "three",
                "four",
                "one",
            ])
            await expect(boxes.nth(0)).not_to_be_checked()
            await expect(boxes.nth(3)).to_be_checked()
            await page.get_by_role("button", name="Delete").first.dblclick()
            await expect(rows(page)).to_have_text(["three", "four", "one"])
            # Quick clicks in two places are no double-click, and neither are
            # quick presses of a key.
            await rows(page).nth(0).click()
            await rows(page).nth(1).click()
            await expect(rows(page)).to_have_text(["one", "four", "three"])
            await expect(boxes.nth(1)).not_to_be_checked()
            await boxes.nth(1).press("Space")
            await boxes.nth(0).press("Space")
            await expect(rows(page)).to_have_text(["one", "three", "four"])
            for box in await boxes.all():
                await expect(box).to_be_checked()

    shared.run(check())


@in_each_browser
def test_steady_clicks(browser: str, url: str) -> None:
    """Clicks go on after a dropped one, also if all of them are quick."""

    async def check() -> None:
        async with blank_page(browser) as page:
            await start(page, url)
            await add(page, "one", "two", "three")
            await expect(rows(page)).to_have_count(3)
            # The browser would stamp real presses with times of its own.
            await page.evaluate("""() => {
                const { x, y } = document.querySelector("li .remove")
                    .getBoundingClientRect();
                const at = { bubbles: true, cancelable: true, detail: 1,
                    clientX: x + 4, clientY: y + 4 };
                window.pressAt = (time) => {
                    const button = document.querySelector("li .remove");
                    const down = new PointerEvent("pointerdown", at);
                    Object.defineProperty(down, "timeStamp", { value: time });
                    button.dispatchEvent(down);
                    button.dispatchEvent(new MouseEvent("click", at));
                };
            }""")
            for time, left in ((1000, 2), (1400, 2), (1800, 1)):
                await page.evaluate("time => pressAt(time)", time)
                await expect(rows(page)).to_have_count(left)

    shared.run(check())


@in_each_browser
def test_focus_after_undo(browser: str, url: str) -> None:
    """With the keyboard, the focus stays at the task's place in the list."""

    async def check() -> None:
        async with blank_page(browser) as page:
            await start(page, url)
            await add(page, "one", "two", "three")
            delete = page.get_by_role("button", name="Delete")
            items = page.get_by_role("listitem")
            undo = page.get_by_role("button", name="Undo")
            dismiss = page.get_by_role("button", name="Dismiss")

            await delete.nth(1).press("Enter")
            await expect(items.nth(1)).to_be_focused()
            # Another Enter deletes nothing.
            await page.keyboard.press("Enter")
            await expect(rows(page)).to_have_text(["one", "three"])
            await undo.press("Enter")
            await expect(rows(page)).to_have_text(["one", "two", "three"])
            await expect(items.nth(1)).to_be_focused()

            # The last row has no row after it.
            await delete.nth(2).press("Enter")
            await expect(items.nth(1)).to_be_focused()
            await dismiss.press("Enter")
            await expect(items.nth(1)).to_be_focused()

            # On its way to a message, Tab passes the last Delete button.
            await add(page, "")
            await delete.nth(1).focus()
            await dismiss.press("Enter")
            await expect(dismiss).to_have_count(0)
            await expect(items.nth(1)).to_be_focused()
            await add(page, "")
            await dismiss.press("Enter")
            await expect(page.get_by_role("textbox")).to_be_focused()

            await delete.nth(0).press("Enter")
            await expect(rows(page)).to_have_count(1)
            await delete.nth(0).press("Enter")
            await expect(rows(page)).to_have_count(0)
            heading = page.get_by_role("heading", name="To do")
            await expect(heading).to_be_focused()
            await undo.press("Enter")
            await expect(items.nth(0)).to_be_focused()

            # A ticked task moves, and keeps the focus.
            await add(page, "four")
            box = page.get_by_role("checkbox", name="two")
            await box.press("Space")
            await expect(rows(page)).to_have_text(["four", "two"])
            await expect(box).to_be_focused()

    shared.run(check())


@in_each_browser
def test_delete(browser: str, url: str) -> None:
    """A deleted task comes back with Undo, as long as its message is there."""

    async def check() -> None:
        async with blank_page(browser) as page:
            await start(page, url)
            await page.clock.install()
            await add(page, "one", "two", "three")
            delete = page.get_by_role("button", name="Delete")
            message = page.get_by_role("status")

            await delete.nth(1).click()
            await expect(rows(page)).to_have_text(["one", "three"])
            await page.clock.fast_forward(60_000)
            # An error does not replace the message.
            await add(page, "")
            await message.get_by_role("button", name="Undo").click()
            await expect(rows(page)).to_have_text(["one", "two", "three"])
            await expect(message).to_have_count(0)

            await delete.nth(1).click()
            await message.get_by_role("button", name="Dismiss").click()
            await expect(message).to_have_count(0)
            await expect(rows(page)).to_have_text(["one", "three"])

            await delete.nth(1).click()
            await delete.nth(0).click()
            await expect(message).to_have_count(1)
            await expect(message).to_contain_text("one")

            await page.reload()
            await page.get_by_role("textbox").wait_for(timeout=TIMEOUT)
            await expect(message).to_have_count(0)
            await expect(rows(page)).to_have_count(0)

    shared.run(check())


@in_each_browser
def test_edit_task(browser: str, url: str) -> None:
    """Save changes the text of a task, which keeps its place and its tick."""

    async def check() -> None:
        async with blank_page(browser) as page:
            await start(page, url)
            await add(page, "one", "two", "three")
            await page.get_by_role("checkbox", name="two").click()
            await expect(rows(page)).to_have_text(["one", "three", "two"])
            edit = page.get_by_role("button", name="Edit")
            box = page.get_by_role("dialog").get_by_role("textbox")

            await edit.nth(0).click()
            await expect(box).to_have_value("one")
            await expect(box).to_be_focused()
            await box.fill("first")
            await page.get_by_role("button", name="Save").click()
            await expect(box).to_have_count(0)
            await expect(rows(page)).to_have_text(["first", "three", "two"])

            await edit.nth(2).press("Enter")
            await box.fill("second")
            await box.press("Enter")
            await expect(rows(page)).to_have_text(["first", "three", "second"])
            await expect(edit.nth(2)).to_be_focused()
            await expect(
                page.get_by_role("checkbox", name="second")
            ).to_be_checked()

            await page.reload()
            await expect(rows(page)).to_have_text(
                ["first", "three", "second"], timeout=TIMEOUT
            )

    shared.run(check())


@in_each_browser
def test_edit_task_cancel(browser: str, url: str) -> None:
    """Cancel and Escape leave the text as it was."""

    async def check() -> None:
        async with blank_page(browser) as page:
            await start(page, url)
            await add(page, "one")
            edit = page.get_by_role("button", name="Edit")
            box = page.get_by_role("dialog").get_by_role("textbox")
            cancel = page.get_by_role("button", name="Cancel")
            for leave in (cancel.click(), page.keyboard.press("Escape")):
                await edit.click()
                await expect(box).to_have_value("one")
                await box.fill("other")
                await leave
                await expect(box).to_have_count(0)
                await expect(rows(page)).to_have_text(["one"])

    shared.run(check())


@in_each_browser
def test_edit_task_empty(browser: str, url: str) -> None:
    """An empty text gives an error, which goes once a text is saved."""

    async def check() -> None:
        async with blank_page(browser) as page:
            await start(page, url)
            await add(page, "one")
            await page.get_by_role("button", name="Edit").click()
            box = page.get_by_role("dialog").get_by_role("textbox")
            alert = page.get_by_role("alert")
            await box.fill("  ")
            await box.press("Enter")
            await expect(alert).to_contain_text("A task needs a text.")
            await expect(box).to_have_value("  ")
            await box.fill("two")
            await box.press("Enter")
            await expect(rows(page)).to_have_text(["two"])
            await expect(alert).to_have_count(0)

    shared.run(check())


@in_each_browser
@pytest.mark.parametrize("width", [390, 1280])
def test_edit_task_layout(browser: str, url: str, width: int) -> None:
    """Cancel and Save share the line below the text box, on the right."""

    async def check() -> None:
        async with blank_page(browser) as page:
            await page.set_viewport_size({"width": width, "height": 800})
            await start(page, url)
            await add(page, "one")
            await page.get_by_role("button", name="Edit").click()
            dialog = page.get_by_role("dialog")
            box = await dialog.get_by_role("textbox").bounding_box()
            save = await dialog.get_by_role(
                "button", name="Save"
            ).bounding_box()
            cancel = await dialog.get_by_role(
                "button", name="Cancel"
            ).bounding_box()
            title = await dialog.get_by_role("heading").bounding_box()
            assert box is not None
            assert save is not None
            assert cancel is not None
            assert title is not None

            assert box["width"] == pytest.approx(title["width"], abs=1)
            assert save["y"] == pytest.approx(
                box["y"] + box["height"] + 8, abs=1
            )
            assert cancel["y"] == pytest.approx(save["y"], abs=1)
            assert cancel["height"] == pytest.approx(save["height"], abs=1)
            assert save["x"] + save["width"] == pytest.approx(
                box["x"] + box["width"], abs=1
            )
            assert cancel["x"] + cancel["width"] + 8 == pytest.approx(
                save["x"], abs=1
            )

    shared.run(check())


@in_each_browser
def test_edit_task_double_click(browser: str, url: str) -> None:
    """A double-click on Edit opens the box, and presses nothing in it."""

    async def check() -> None:
        async with blank_page(browser) as page:
            # A busy Mac can take too long between the clicks. This listener
            # comes before that of the page.
            await page.add_init_script("""
                addEventListener("pointerdown", (e) => Object.defineProperty(
                    e, "timeStamp", { value: 1000 }), true);
            """)
            # On a phone, the box covers the first row.
            await page.set_viewport_size(PHONE)
            await start(page, url)
            await add(page, "one")
            box = page.get_by_role("dialog").get_by_role("textbox")
            cancel = page.get_by_role("button", name="Cancel")
            await page.get_by_role("button", name="Edit").hover()
            for count in (1, 2):
                await page.mouse.down(click_count=count)
                await page.mouse.up(click_count=count)
                await expect(box).to_have_value("one")
            # A press on Cancel would close it a little later.
            await page.wait_for_timeout(500)
            await expect(box).to_be_focused()
            await cancel.press("Enter")
            await expect(box).to_have_count(0)

    shared.run(check())


@in_each_browser
def test_edit_task_two_tabs(browser: str, url: str) -> None:
    """Another tab can change the list while a task is being edited."""

    async def check() -> None:
        async with blank_page(browser) as first:
            await start(first, url)
            await add(first, "one", "two")
            second = await first.context.new_page()
            await start(second, url)
            box = first.get_by_role("dialog").get_by_role("textbox")
            edit = first.get_by_role("button", name="Edit")

            await edit.nth(1).click()
            await box.fill("second")
            await second.get_by_role("button", name="Delete").first.click()
            await expect(first.locator("li")).to_have_count(1)
            await expect(box).to_have_value("second")
            await box.press("Enter")
            for page in (first, second):
                await expect(rows(page)).to_have_text(["second"])

            # The box goes if its task does.
            await edit.click()
            await expect(box).to_be_visible()
            # With a key, because a quick second click there would be dropped.
            await second.get_by_role("button", name="Delete").press("Enter")
            await expect(box).to_have_count(0)
            await expect(rows(first)).to_have_count(0)
            # It stays away when the task comes back.
            await second.get_by_role("button", name="Undo").click()
            await expect(rows(first)).to_have_text(["second"])
            await expect(box).to_have_count(0)

    shared.run(check())


@in_each_browser
def test_two_tabs(browser: str, url: str) -> None:
    """A change in one tab shows in the other, and Undo still works."""

    async def check() -> None:
        async with blank_page(browser) as first:
            await start(first, url)
            second = await first.context.new_page()
            await start(second, url)
            await add(first, "one")
            await expect(rows(second)).to_have_text(["one"])
            await add(second, "two")
            await expect(rows(first)).to_have_text(["one", "two"])
            await first.get_by_role("button", name="Delete").first.click()
            await expect(rows(second)).to_have_text(["two"])
            await add(second, "three")
            await expect(rows(first)).to_have_text(["two", "three"])
            await first.get_by_role("button", name="Undo").click()
            for page in (first, second):
                await expect(rows(page)).to_have_text(["one", "two", "three"])

    shared.run(check())


@in_each_browser
def test_missed_change(browser: str, url: str) -> None:
    """A tab that missed a change does not save its old tasks over it."""

    async def check() -> None:
        async with blank_page(browser) as first:
            await start(first, url)
            second = await first.context.new_page()
            await second.add_init_script(
                "addEventListener('storage', e => e.stopImmediatePropagation())"
            )
            await start(second, url)
            await add(first, "one")
            await expect(rows(first)).to_have_text(["one"])
            await add(second, "two")
            await expect(rows(second)).to_have_text(["one"])
            box = second.get_by_role("textbox")
            await expect(box).to_have_value("two")
            await box.press("Enter")
            for page in (first, second):
                await expect(rows(page)).to_have_text(["one", "two"])

    shared.run(check())


def test_app_names_no_style() -> None:
    """The app leaves all colours and fonts to the theme."""
    styles = r"#[0-9a-f]{3}|rgb|hsl|colou?r|font|style|css|px\b"
    assert re.search(styles, APP.read_text(), re.IGNORECASE) is None


@in_each_browser
def test_phone(browser: str, url: str) -> None:
    """On an iPhone, all can be tapped and nothing sticks out."""

    async def check() -> None:
        async with blank_page(browser) as page:
            await page.set_viewport_size(PHONE)
            await start(page, url)
            await add(page, "one", "long" * 50)
            await page.get_by_role("button", name="Delete").first.click()
            await add(page, "")
            # A closed menu's lines have no size.
            await page.get_by_role("button", name="Light or dark").click()
            small = await page.locator(
                "button, input:not([type]), label"
            ).evaluate_all("""all => all.filter(each => {
                    const { width, height } = each.getBoundingClientRect();
                    return width < 44 || height < 44;
                }).map(each => each.outerHTML)""")
            assert small == []
            assert await page.locator("button").count() > 0
            wide = await page.evaluate("document.body.scrollWidth")
            assert wide == PHONE["width"]

    shared.run(check())


@in_each_browser
def test_damaged_data(browser: str, url: str) -> None:
    """Data that the app cannot read gives an error and is left alone."""

    async def check() -> None:
        async with blank_page(browser) as page:
            await start(page, url)
            await add(page, "Buy milk")
            await page.evaluate("localStorage['dreamland:todo'] = '{\"task'")
            await page.reload()
            alert = page.get_by_role("alert")
            await expect(alert).to_contain_text("damaged", timeout=TIMEOUT)
            await expect(alert).not_to_contain_text("Traceback")
            await expect(page.get_by_role("textbox")).to_have_count(0)
            data = await page.evaluate("localStorage['dreamland:todo']")
            assert data == '{"task'

    shared.run(check())


@in_each_browser
@pytest.mark.parametrize(
    "file", ["pyodide.asm.wasm", "pydantic_core-*", "python.zip"]
)
def test_failed_start(browser: str, file: str, url: str) -> None:
    """A file that does not load gives an error, not an endless wait."""

    async def check() -> None:
        async with blank_page(browser) as page:
            await page.route(f"**/{file}", lambda route: route.abort())
            await page.goto(url)
            alert = page.get_by_role("alert")
            await expect(alert).to_be_visible(timeout=TIMEOUT)
            buttons = alert.get_by_role("button")
            await expect(buttons).to_have_text(["Copy", "Try again"])
            said = await alert.locator("p").first.text_content()
            assert await press_copy(buttons.first) == said

    shared.run(check())
