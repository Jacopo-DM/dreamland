"""Take a picture of each screen, in each look and at four widths.

Run it with: PYTHONPATH=tests:examples uv run python tools/screens/capture.py
FOLDER, where FOLDER gets the pictures and `numbers.json`. A second argument
keeps only the screens whose name starts with it. axe-core, which checks the
accessibility, comes from `npm --prefix web ci --ignore-scripts`.
"""

import asyncio
import sys
from collections import Counter
from collections.abc import (
    AsyncGenerator,
    Awaitable,
    Callable,
    Generator,
)
from concurrent.futures import ProcessPoolExecutor
from contextlib import asynccontextmanager, contextmanager
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

from bibliography import Bibliography
from browsers import serve
from contrast import measure
from gallery import Gallery
from grid import Greenhouse
from look import Look
from outline import Outline
from paint import Paint
from playwright.async_api import (
    Browser,
    async_playwright,
    expect,
)
from playwright.async_api import Page as Tab
from progress import Progress
from pydantic import TypeAdapter
from quiz import Quiz
from rich.console import Console
from rich.traceback import install
from states import MESSAGE_KINDS, States
from videos import Videos

from dreamland import LocalApp, testing
from dreamland.model import Model

install(show_locals=False)
console = Console(highlight=False, soft_wrap=True)
print = console.print  # ruff: ignore[builtin-variable-shadowing]

ROOT = Path(__file__).parents[2]
BUILT = ROOT / "src" / "dreamland" / "web"
WIDTHS = (375, 768, 1280, 1920)
LOOKS = ("dark", "silver", "ivory")
# The width at which the contrast of the texts is measured.
MEASURED = 1280
# The widths at which axe-core looks for mistakes: the phone and the computer.
CHECKED = (375, 1280)
AXE = ROOT / "web" / "node_modules" / "axe-core" / "axe.min.js"
# Runs the rules of WCAG 2.2 A and AA, and gives the parts that break each.
RULES = """
async () => {
    const tags = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];
    const { violations } = await axe.run({
        runOnly: { type: "tag", values: tags },
    });
    return Object.fromEntries(violations.map(
        (each) => [each.id, each.nodes.map((node) => node.html)],
    ));
}
"""
# The least contrast that WCAG AA asks of a text of normal size.
ENOUGH = 4.5
# The tallest page that a picture shows whole, in pixels.
TALLEST = 5000
# The most milliseconds until a page is there. Pyodide is the slowest.
START = 30_000
# How many programs share the work.
WORKERS = 3
# How many pages each of them has open.
AT_ONCE = 2
# How often a picture is tried, because a busy Mac can drop a request.
TRIES = 3
# The picture that `states.py` leaves out on purpose.
MISSING = "no-such-file.png"
# Milliseconds for a frame, a picture or a menu to settle.
SETTLE = 250

SHIFTS = """
window.shifted = 0;
new PerformanceObserver((list) => {
    for (const each of list.getEntries()) {
        if (!each.hadRecentInput) window.shifted += each.value;
    }
}).observe({ type: "layout-shift", buffered: true });
"""

# The parts that `force` changes: what can be pressed, and a table's rows.
FORCED = (
    ":is(main, nav) "
    ":is(button, a, input, select, textarea, label, summary, tbody tr)"
)
# What appears after a press: a menu, a message, and a question or a search.
OPEN_MENU = ".menu:popover-open"
MESSAGE = ".messages .message"
OVER = ".over"

type Step = Callable[[Tab], Awaitable[None]]


class LostError(Exception):
    """A page could not load all its files."""


class Arguments(Model):
    """What the command line asks for."""

    into: Path
    start: str = ""


class Screen(Model):
    """One screen in one state."""

    name: str
    app: str
    place: str = ""
    step: Step | None = None


class Shot(Model):
    """One picture to take."""

    screen: Screen
    look: str
    width: int


class Numbers(Model):
    """What was measured on one picture."""

    picture: str
    shift: float
    faint: dict[str, float]
    # The HTML of the parts that break each rule of axe-core.
    broken: dict[str, list[str]]


def press(name: str, shows: str) -> Step:
    # Python answers a press, so the picture waits for what it `shows`.
    async def step(tab: Tab) -> None:
        await tab.get_by_role("button", name=name, exact=True).first.click()
        await tab.locator(shows).first.wait_for()

    return step


def force(state: str) -> Step:
    # Show each control as if the mouse or the keyboard were on it.
    async def step(tab: Tab) -> None:
        session = await tab.context.new_cdp_session(tab)
        await session.send("DOM.enable")
        await session.send("CSS.enable")
        # Once, because each call makes the numbers of the nodes invalid.
        root = await session.send("DOM.getDocument", {"depth": 0})
        found = await session.send(
            "DOM.querySelectorAll",
            {
                "nodeId": root["root"]["nodeId"],
                "selector": FORCED,
            },
        )
        for node in found["nodeIds"]:
            await session.send(
                "CSS.forcePseudoState",
                {"nodeId": node, "forcedPseudoClasses": state.split()},
            )

    return step


async def work(tab: Tab) -> None:
    # As while its function runs, but for as long as the picture takes.
    await tab.locator("main section button").evaluate_all(
        "(all) => all.forEach((one) => one.setAttribute('aria-busy', 'true'))"
    )


async def add_tasks(tab: Tab) -> None:
    box = tab.get_by_role("textbox")
    for title in "Buy milk", "Aleksandra Wiśniewska-Kowalczyk", "J" * 90:
        await box.fill(title)
        await box.press("Enter")
    boxes = tab.get_by_role("checkbox")
    await expect(boxes).to_have_count(3)
    await boxes.first.click()


async def damage(tab: Tab) -> None:
    # An app that cannot read what it saved shows only its error.
    await add_tasks(tab)
    await tab.evaluate(
        "Object.keys(localStorage)"
        ".forEach((key) => localStorage.setItem(key, '{'))"
    )
    await tab.reload()
    await tab.get_by_role("button", name="Try again").wait_for(timeout=START)


async def find(tab: Tab) -> None:
    await tab.keyboard.press("ControlOrMeta+k")
    await tab.locator(OVER).wait_for()


async def press_line(tab: Tab) -> None:
    await tab.locator(".lines-of-code button").first.click()
    await tab.get_by_role("button", name="Next question").wait_for()


async def look_up(tab: Tab) -> None:
    # The app looks for the records as soon as it opens.
    await expect(tab.get_by_text("Looking up records")).to_have_count(0)


async def open_sidebar(tab: Tab) -> None:
    # A phone has tabs in its place, and no button.
    button = tab.get_by_role("button", name="Sidebar")
    if await button.is_visible():
        await button.click()


async def ask(tab: Tab) -> None:
    await press("Node", shows=OPEN_MENU)(tab)
    await press("Delete", shows=OVER)(tab)


SCREENS = (
    Screen(name="todo-empty", app="todo"),
    Screen(name="todo-tasks", app="todo", step=add_tasks),
    Screen(name="todo-damaged", app="todo", step=damage),
    *(
        Screen(name=each, app=each)
        for each in ("note", "book", "photo", "paint")
    ),
    Screen(name="look", app="look"),
    Screen(name="look-question", app="look", step=ask),
    Screen(
        name="look-message", app="look", step=press("Export", shows=MESSAGE)
    ),
    Screen(name="look-sidebar", app="look", step=open_sidebar),
    Screen(name="progress", app="progress"),
    Screen(name="videos", app="videos"),
    Screen(name="bibliography", app="bibliography", step=look_up),
    Screen(name="quiz", app="quiz"),
    Screen(name="quiz-answered", app="quiz", step=press_line),
    Screen(name="grid", app="grid"),
    Screen(name="outline", app="outline"),
    Screen(name="outline-search", app="outline", step=find),
    *(
        Screen(name=f"gallery-{each.lower()}", app="gallery", place=each)
        for each in (
            "Pages",
            "Buttons",
            "Forms",
            "Texts",
            "Numbers",
            "Rows",
            "Files",
            "Books",
        )
    ),
    Screen(name="gallery-no-page", app="gallery", place="Nowhere"),
    Screen(name="states-controls", app="states"),
    Screen(name="states-hover", app="states", step=force("hover")),
    Screen(
        name="states-focus", app="states", step=force("focus focus-visible")
    ),
    Screen(name="states-active", app="states", step=force("hover active")),
    Screen(
        name="states-rows-hover",
        app="states",
        place="Texts",
        step=force("hover"),
    ),
    Screen(name="states-working", app="states", place="Waiting", step=work),
    Screen(
        name="states-menu", app="states", step=press("Menu", shows=OPEN_MENU)
    ),
    *(
        Screen(
            name=f"states-{kind}",
            app="states",
            step=press(f"Say {kind}", shows=MESSAGE),
        )
        for kind in MESSAGE_KINDS
    ),
    *(
        Screen(name=f"states-{each.lower()}", app="states", place=each)
        for each in ("Texts", "Waiting", "Many", "Pictures", "Nothing")
    ),
)

APPS: dict[str, type[LocalApp]] = {
    "look": Look,
    "progress": Progress,
    "videos": Videos,
    "bibliography": Bibliography,
    "quiz": Quiz,
    "grid": Greenhouse,
    "outline": Outline,
    "paint": Paint,
    "gallery": Gallery,
    "states": States,
}


@contextmanager
def _served(name: str) -> Generator[str]:
    if name not in APPS:
        with serve(ROOT / "examples" / f"{name}.py") as port:
            yield f"http://localhost:{port}"
        return
    with (
        TemporaryDirectory() as folder,
        testing.serving(APPS[name](), data=Path(folder) / "data.json") as url,
    ):
        yield url


def _height(width: int) -> int:
    return 812 if width == min(WIDTHS) else 900


@asynccontextmanager
async def _tab(browser: Browser, look: str, width: int) -> AsyncGenerator[Tab]:
    phone = width == min(WIDTHS)
    async with await browser.new_context(
        viewport={"width": width, "height": _height(width)},
        color_scheme="dark" if look == "dark" else "light",
        has_touch=phone,
        is_mobile=phone,
        reduced_motion="reduce",
        locale="en-GB",
        timezone_id="Europe/London",
    ) as context:
        await context.add_init_script(
            f"window.dreamlandLook = {{ look: '{look}' }}; {SHIFTS}"
        )
        yield await context.new_page()


async def _take(
    browser: Browser, shot: Shot, url: str, folder: Path
) -> Numbers:
    screen, look, width = shot.screen, shot.look, shot.width
    async with _tab(browser, look, width) as tab:
        lost: list[str] = []
        tab.on("requestfailed", lambda request: lost.append(request.url))
        await tab.goto(f"{url}#{screen.place}")
        title = tab.get_by_role("heading", level=1)
        await expect(title).to_be_visible(timeout=START)
        await tab.evaluate("document.fonts.ready.then(() => null)")
        await tab.wait_for_timeout(SETTLE)
        if screen.step is not None:
            await screen.step(tab)
            await tab.wait_for_timeout(SETTLE)
        # After the step, because what it waits for can push the page down,
        # and before the window grows, because that moves parts too.
        shift = TypeAdapter(float).validate_python(
            await tab.evaluate("shifted")
        )
        picture = f"{screen.name}-{look}-{width}.png"
        height = TypeAdapter(int).validate_python(
            await tab.evaluate("document.documentElement.scrollHeight")
        )
        # The window becomes as high as the page, because the background
        # covers only the window.
        await tab.set_viewport_size({
            "width": width,
            "height": max(_height(width), min(height, TALLEST)),
        })
        await tab.wait_for_timeout(SETTLE)
        await tab.screenshot(path=folder / picture, animations="disabled")
        faint: dict[str, float] = {}
        if width == MEASURED:
            # What is behind a question is dimmed on purpose.
            over = await tab.locator(OVER).count()
            found = await measure(tab, OVER if over else "body")
            # A text that is not in the picture gets 1.
            faint = {k: v for k, v in found.items() if 1 < v < ENOUGH}
        broken: dict[str, list[str]] = {}
        if width in CHECKED:
            await tab.add_script_tag(path=AXE)
            broken = TypeAdapter(dict[str, list[str]]).validate_python(
                await tab.evaluate(RULES)
            )
        # Without a font or a picture, the page looks different.
        lost = [url for url in lost if not url.endswith(MISSING)]
        if lost:
            msg = f"{picture}: did not load {', '.join(lost)}"
            raise LostError(msg)
        return Numbers(picture=picture, shift=shift, faint=faint, broken=broken)


async def _take_each(name: str, folder: Path) -> list[Numbers]:
    # All pictures of one screen, a few at once, because each mostly waits.
    screen = next(each for each in SCREENS if each.name == name)
    shots = [
        Shot(screen=screen, look=look, width=width)
        for look, width in product(LOOKS, WIDTHS)
    ]
    free = asyncio.Semaphore(AT_ONCE)

    async def take(shot: Shot) -> Numbers:
        # A new app for each picture, because a step changes its data, and
        # because many pages at once overload one server.
        async with free:
            for left in reversed(range(TRIES)):
                with _served(screen.app) as url:
                    try:
                        return await _take(browser, shot, url, folder)
                    except LostError as error:
                        if left == 0:
                            raise
                        print(f"once more, {error}")
        raise AssertionError

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch()
        numbers = await asyncio.gather(*map(take, shots))
        await browser.close()
        return numbers


def _work(name: str, folder: Path) -> list[Numbers]:
    return asyncio.run(_take_each(name, folder))


def main() -> None:
    """Take the pictures, and print the numbers."""
    match sys.argv[1:]:
        case [into]:
            arguments = Arguments.model_validate({"into": into})
        case [into, start]:
            arguments = Arguments.model_validate({"into": into, "start": start})
        case _:
            sys.exit("Give a folder, and the start of a screen's name or not.")
    names = [
        each.name for each in SCREENS if each.name.startswith(arguments.start)
    ]
    if not names:
        sys.exit(f"No screen's name starts with {arguments.start!r}.")
    folder = arguments.into
    folder.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(WORKERS) as pool:
        # One screen at a time, because some take much longer than others.
        jobs = [pool.submit(_work, name, folder) for name in names]
        numbers = [each for job in jobs for each in job.result()]
    path = folder / "numbers.json"
    path.write_bytes(TypeAdapter(list[Numbers]).dump_json(numbers, indent=4))
    print(f"pictures: {len(numbers)}")
    print(f"most layout shift: {max(each.shift for each in numbers):.4f}")
    print(f"faint texts: {sum(len(each.faint) for each in numbers)}")
    rules = Counter(
        rule
        for each in numbers
        for rule, parts in each.broken.items()
        for _ in parts
    )
    print(f"accessibility mistakes: {rules.total()}")
    for rule, count in rules.most_common():
        print(f"  {rule}: {count}")
    for name in "dreamland.js", "dreamland.css":
        print(f"{name}: {(BUILT / name).stat().st_size} bytes")


if __name__ == "__main__":
    main()
