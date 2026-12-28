"""Make docs/parts.md, and its pictures, from examples/gallery.py.

Run `parts_page.write(Path("docs"))` from the root of the repo, with
PYTHONPATH=tests:examples.
"""

import ast
import asyncio
import inspect
import textwrap
from pathlib import Path
from tempfile import TemporaryDirectory

from browsers import serve_app
from playwright.async_api import Locator, async_playwright, expect

import dreamland
from dreamland import LocalApp, session
from dreamland.model import Model

REPO = Path(__file__).parents[1]
GALLERY = REPO / "examples" / "gallery.py"
BOOK = REPO / "examples" / "book.py"
PICTURES = "gallery"

INTRO = """\
# Parts

<!-- tests/parts_page.py makes this file from examples/gallery.py. -->

An app's page is made of parts, such as buttons and charts. Each part has an
example and a picture below. To try them all, run
`uv run dreamland run examples/gallery.py` in a copy of dreamland's repository.

To add a part to your app, import it from `dreamland` and put it in the `Page`
that your app's `page()` returns. The app's fields, such as `chapters` below,
are the data that it keeps. This app has a progress bar and a button:

```python
{book}
```

Save it as `book.py`, in a project where dreamland is installed (see the
[README](https://github.com/Jacopo-DM/dreamland#installation)), and run
`uv run dreamland run book.py`.
The app opens in your browser. Each press of the button calls `read`. After
that, dreamland calls `page()` again by itself, and the bar shows the new
number.

On a page, each part is below the one before. The parts in a tuple are next to
each other, as in `Page("My book", (Button(...), Button(...)))`.

In the examples below, `self` is the app: `self.title` is one of its fields,
and `self.save` one of its functions.
"""

# These fill the window.
WHOLE = ("Page", "Question", "Search")
# How much of the page is around a part in its picture.
AROUND = 12
# Milliseconds until the window, or a file in it, is there.
LOAD = 1000

# These parts only work inside another one, whose example shows them.
INSIDE = {
    "Sidebar": "Page",
    "LinkGroup": "Page",
    "Twig": "Outline",
    "Branch": "Tree",
    "PlotLine": "Plot",
}


class Example(Model):
    """The code that makes one part."""

    part: str
    code: str


def groups() -> dict[str, list[Example]]:
    source = GALLERY.read_text()
    found: dict[str, list[Example]] = {}
    for node in ast.walk(ast.parse(source)):
        match node:
            case ast.FunctionDef(
                name=name, body=[ast.Return(value=ast.Tuple(elts=parts))]
            ):
                found[name.removeprefix("_").capitalize()] = [
                    Example(
                        part=ast.unparse(part).partition("(")[0],
                        code=_code(source, part),
                    )
                    for part in parts
                ]
            case _:
                pass
    return found


def _code(source: str, part: ast.expr) -> str:
    code = ast.get_source_segment(source, part, padded=True)
    assert code is not None
    return textwrap.dedent(code)


def write(folder: Path) -> None:
    _, _, book = BOOK.read_text().split('"""', 2)
    found = groups()
    index = [
        f"- {group}: {', '.join(_link(each.part) for each in examples)}"
        for group, examples in found.items()
    ]
    blocks = [INTRO.format(book=book.strip()).strip(), "\n".join(index)]
    for group, examples in found.items():
        blocks.append(f"## {group}")
        for part, code in ((each.part, each.code) for each in examples):
            blocks += (
                _describe(part),
                f"```python\n{code}\n```",
                f'<img src="{PICTURES}/{part}.png" alt="{part}" width="600">',
            )
            for name, outer in INSIDE.items():
                if outer == part:
                    blocks += (
                        _describe(name),
                        f"The example of {_link(part)} has one.",
                    )
    (folder / "parts.md").write_text("\n\n".join(blocks) + "\n")
    (folder / PICTURES).mkdir(exist_ok=True)
    asyncio.run(_draw(found, folder / PICTURES))


def _link(part: str) -> str:
    return f"[{part}](#{part.lower()})"


def _describe(part: str) -> str:
    return f"### {part}\n\n{inspect.getdoc(getattr(dreamland, part))}"


async def _draw(found: dict[str, list[Example]], folder: Path) -> None:
    app = session.find(GALLERY.stem)
    assert issubclass(app, LocalApp)
    with (
        TemporaryDirectory() as name,
        serve_app(app(), Path(name), GALLERY) as url,
    ):
        async with async_playwright() as playwright:
            browser = await playwright.webkit.launch()
            tab = await browser.new_page(
                color_scheme="dark", device_scale_factor=2
            )
            for group, examples in found.items():
                for index, example in enumerate(examples):
                    await tab.goto(f"{url}#{group}")
                    title = tab.get_by_role("heading", level=1)
                    await expect(title).to_have_text(group)
                    card = tab.locator(".card").nth(index)
                    path = folder / f"{example.part}.png"
                    await _draw_part(example.part, card, path)
            await browser.close()


async def _draw_part(part: str, card: Locator, path: Path) -> None:
    tab = card.page
    if part in WHOLE:
        await tab.set_viewport_size({"width": 1000, "height": 500})
        await card.get_by_text("Show it").click()
        await tab.wait_for_timeout(LOAD)
        await tab.screenshot(path=path, animations="disabled")
        await tab.keyboard.press("Escape")
        await expect(tab.locator(".over")).to_have_count(0)
        return
    # A frame is as high as the window.
    height = 700 if part == "Frame" else 1600
    await tab.set_viewport_size({"width": 1000, "height": height})
    await tab.wait_for_timeout(
        LOAD if part in {"Frame", "Pdf", "Picture"} else 0
    )
    if part == "Frame":
        # The cards above it fill the window.
        await card.evaluate(
            "(card, around) => "
            "scrollBy(0, card.getBoundingClientRect().top - around)",
            AROUND,
        )
    box = await card.bounding_box()
    assert box is not None
    # A card can end below the window, such as the plot at the end of a long
    # page, so the clip is on the whole page. A frame is as high as the
    # window, and its picture shows only the top of it.
    await tab.screenshot(
        path=path,
        animations="disabled",
        full_page=part != "Frame",
        clip={
            "x": box["x"] - AROUND,
            "y": box["y"] - AROUND,
            "width": box["width"] + 2 * AROUND,
            "height": box["height"] + 2 * AROUND,
        },
    )
