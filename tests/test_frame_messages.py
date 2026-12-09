"""Tests of the single messages from Python to the page in a frame."""

import socket
from pathlib import Path

from browsers import blank_page, in_each_browser, open_tab, shared
from framed import INNER, Framed, serve_framed
from playwright.async_api import Page as Tab
from playwright.async_api import Route, expect


@in_each_browser
def test_messages(browser: str, tmp_path: Path) -> None:
    """Only a new or changed message goes to the frame."""
    app = Framed()
    heard = ["one"]

    async def send(tab: Tab, messages: dict[str, str], *new: str) -> None:
        with app.change():
            app.messages = messages
        heard.extend(new)
        out = tab.frame_locator("iframe").locator("#out")
        await expect(out).to_have_text("|".join(heard))

    async def check() -> None:
        async with open_tab(browser, url) as tab:
            await send(tab, {})
            await send(tab, {"a": "A"}, "A")
            await send(tab, {"a": "A", "b": "B", "c": "C"}, "B", "C")
            await send(tab, {"a": "A2", "b": "B", "c": "C"}, "A2")
            # What left and came back is new.
            await send(tab, {"b": "B", "c": "C"})
            await tab.get_by_role("button", name="Press").click()
            heading = tab.get_by_role("heading", name="Pressed")
            await expect(heading).to_be_visible()
            await send(tab, {"b": "B", "c": "C", "a": "A2"}, "A2")

    with serve_framed(app, tmp_path) as url:
        shared.run(check())


@in_each_browser
def test_after_text(browser: str, tmp_path: Path) -> None:
    """After each text, the frame gets all messages again."""
    app = Framed(messages={"a": "A", "b": "B"})

    async def check() -> None:
        async with open_tab(browser, url) as tab:
            out = tab.frame_locator("iframe").locator("#out")
            await expect(out).to_have_text("one|A|B")
            with app.change():
                app.text = "two"
                app.messages = {"b": "B2", "c": "C"}
            await expect(out).to_have_text("one|A|B|two|B2|C")
            # The frame already has the text that it sends itself.
            ask = "(_, text) => parent.postMessage(text)"
            await out.evaluate(ask, "three")
            await expect(out).to_have_text("one|A|B|two|B2|C|true")
            await out.evaluate(ask, "bad")
            await expect(out).to_have_text(
                "one|A|B|two|B2|C|true|false|three|B2|C"
            )
            await tab.reload()
            await expect(out).to_have_text("three|B2|C")

    with serve_framed(app, tmp_path) as url:
        shared.run(check())


@in_each_browser
def test_ids(browser: str, tmp_path: Path) -> None:
    """A message with an id gets its answer under that id."""
    app = Framed()

    async def check() -> None:
        async with open_tab(browser, url) as tab:
            out = tab.frame_locator("iframe").locator("#out")
            await expect(out).to_have_text("one")
            await out.evaluate("""() => {
                parent.postMessage({ id: "x", text: "bad" });
                parent.postMessage({ id: "y", text: "two" });
                // Neither a text nor a message with an id: left alone.
                parent.postMessage({ id: 1, text: "three" });
            }""")
            # After the refusal, the newest text waits for the other answer.
            answered = "one|[object Object]|[object Object]|two"
            await expect(out).to_have_text(answered)
            answers = await out.evaluate("""() => new Promise((done) => {
                const seen = [];
                addEventListener("message", ({ data }) => {
                    if (typeof data === "object") seen.push(data);
                    if (seen.length === 2) done(seen);
                });
                parent.postMessage({ id: "z", text: "bad" });
                parent.postMessage({ id: "w", text: "keep" });
            })""")
            assert answers == [
                {"id": "z", "accepted": False},
                {"id": "w", "accepted": True},
            ]

    with serve_framed(app, tmp_path) as url:
        shared.run(check())


@in_each_browser
def test_background(browser: str, tmp_path: Path) -> None:
    """A frame gets a change that comes between its message and the answer."""
    app = Framed()

    async def change_text(route: Route) -> None:
        with app.change():
            app.text = "two"
        await route.continue_()

    async def change_title(route: Route) -> None:
        with app.change():
            app.title = "Changed"
        await route.continue_()

    async def check() -> None:
        async with open_tab(browser, url) as tab:
            out = tab.frame_locator("iframe").locator("#out")
            await expect(out).to_have_text("one")
            # When the last route has run out, Playwright stops looking for
            # routes, and may do so only after the test has added the next one.
            await tab.route("**/send", lambda route: route.continue_())
            ask = "(_, text) => parent.postMessage(text)"
            await tab.route("**/send", change_text, times=1)
            await out.evaluate(ask, "keep")
            await expect(out).to_have_text("one|true|two")
            # This one has nothing to do with the frame's text.
            await tab.route("**/send", change_title, times=1)
            await out.evaluate(ask, "three")
            heading = tab.get_by_role("heading", name="Changed")
            await expect(heading).to_be_visible()
            with app.change():
                app.messages = {"a": "A"}
            await expect(out).to_have_text("one|true|two|true|A")
            # The text waits for the answers to all of the frame's messages.
            await tab.route("**/send", change_text, times=1)
            both = f"out => ['keep', 'four'].forEach(t => ({ask})(out, t))"
            await out.evaluate(both)
            await expect(out).to_have_text(
                "one|true|two|true|A|true|true|four|A"
            )

    with serve_framed(app, tmp_path) as url:
        shared.run(check())


@in_each_browser
def test_refused_first(browser: str, tmp_path: Path) -> None:
    """A refusal does not undo what the frame's next message asks for."""
    app = Framed(messages={"a": "A"})

    async def check() -> None:
        async with open_tab(browser, url) as tab:
            out = tab.frame_locator("iframe").locator("#out")
            await expect(out).to_have_text("one|A")
            await out.evaluate("""() => {
                for (const text of ["bad", "two"]) parent.postMessage(text);
            }""")
            await expect(out).to_have_text("one|A|false|true|two|A")

    with serve_framed(app, tmp_path) as url:
        shared.run(check())


@in_each_browser
def test_before_text(browser: str, tmp_path: Path) -> None:
    """A frame that talks before its load is over gets no message yet."""
    app = Framed(messages={"a": "A"})

    async def check() -> None:
        async with blank_page(browser) as tab:
            # The page's own load may wait for the frame's.
            await tab.goto(url, wait_until="commit")
            out = tab.frame_locator("iframe").locator("#out")
            await expect(out).to_have_text("true")
            with app.change():
                app.title = "Changed"
                app.messages = {"a": "A", "b": "B"}
            heading = tab.get_by_role("heading", name="Changed")
            await expect(heading).to_be_visible()
            await expect(out).to_have_text("true")

    # Nothing answers at this port, so the image never loads, nor the frame.
    with socket.create_server(("127.0.0.1", 0)) as silent:
        never = f"http://127.0.0.1:{silent.getsockname()[1]}/never.png"
        inner = (
            f"{INNER}<script>parent.postMessage('two')</script>"
            f"<img src='{never}'>"
        )
        with serve_framed(app, tmp_path, inner) as url:
            shared.run(check())
