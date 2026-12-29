"""Measures how well the text on a page stands out from what is behind it.

What is behind a text may be a colour fade, a shadow or a see-through card, so
it is read from a screenshot in which the text is invisible. Only the pixels
that differ from the normal screenshot are behind a letter.
"""

from collections.abc import Iterator
from functools import cache
from io import BytesIO
from itertools import starmap
from math import ceil
from pathlib import Path

from PIL import Image
from playwright.async_api import Locator
from playwright.async_api import Page as Tab
from pydantic import TypeAdapter

from dreamland.model import Model

FIND = Path(__file__).with_suffix(".js").read_text()
# The other colours of a part, such as its border, stay as they are.
HIDE = """
*, *::before, *::after, ::placeholder {
    -webkit-text-fill-color: transparent !important;
    text-decoration-color: transparent !important;
    caret-color: transparent !important;
}
svg text { fill: transparent !important; }
"""

# Up to here, WCAG takes a colour as it is, without a curve.
DARKEST = 0.04045

type Colour = tuple[int, int, int]


class Found(Model):
    """One text on the page, and the places of its lines."""

    text: str
    colour: Colour
    opacity: float
    boxes: tuple[tuple[float, float, float, float], ...]


FOUND = TypeAdapter(list[Found])


def contrast(one: Colour, other: Colour) -> float:
    # As WCAG does it: from 1 to 21.
    dark, light = sorted((_brightness(one), _brightness(other)))
    return (light + 0.05) / (dark + 0.05)


@cache
def _brightness(colour: Colour) -> float:
    red, green, blue = (
        part / 12.92 if part <= DARKEST else ((part + 0.055) / 1.055) ** 2.4
        for part in (each / 255 for each in colour)
    )
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


async def measure(tab: Tab, place: str = "body") -> dict[str, float]:
    # The lowest contrast of each text in one place of the page.
    texts = FOUND.validate_python(await tab.evaluate(FIND, place))
    shown = await _look(tab)
    hidden = await tab.add_style_tag(content=HIDE)
    behind = await _look(tab)
    await hidden.evaluate("style => style.remove()")
    result: dict[str, float] = {}
    for found in texts:
        # A text that changes nothing on the screen is invisible.
        worst = min(
            (
                contrast(_mix(found, under), under)
                for left, top, right, bottom in found.boxes
                for box in [(int(left), int(top), ceil(right), ceil(bottom))]
                for under in _under(shown.crop(box), behind.crop(box))
            ),
            default=1.0,
        )
        result[found.text] = min(worst, result.get(found.text, worst))
    return result


async def measure_border(tab: Tab, part: Locator) -> float:
    # The lowest contrast of a part's border with what is on either side of it,
    # in the middle of each edge.
    await part.scroll_into_view_if_needed()
    box = await part.bounding_box()
    assert box is not None
    left, top = round(box["x"]), round(box["y"])
    right = round(box["x"] + box["width"]) - 1
    bottom = round(box["y"] + box["height"]) - 1
    middle, centre = (left + right) // 2, (top + bottom) // 2
    picture = await _look(tab)

    def look(x: int, y: int) -> Colour:
        ((red, green, blue),) = _pixels(picture.crop((x, y, x + 1, y + 1)))
        return red, green, blue

    return min(
        contrast(look(x, y), look(x + across * step, y + down * step))
        for x, y, across, down in (
            (left, centre, 1, 0),
            (right, centre, -1, 0),
            (middle, top, 0, 1),
            (middle, bottom, 0, -1),
        )
        # Outside, and inside next to the shadow at the edge.
        for step in (-2, 8)
    )


async def _look(tab: Tab) -> Image.Image:
    picture = await tab.screenshot(animations="disabled")
    return Image.open(BytesIO(picture)).convert("RGB")


def _under(shown: Image.Image, behind: Image.Image) -> set[Colour]:
    # The colours that are right behind the letters.
    pairs = zip(_pixels(shown), _pixels(behind), strict=True)
    return {below for over, below in pairs if over != below}


def _pixels(picture: Image.Image) -> Iterator[Colour]:
    data = picture.tobytes()
    return zip(data[::3], data[1::3], data[2::3], strict=True)


def _mix(found: Found, under: Colour) -> Colour:
    # The colour that a see-through text has on the page.
    def blend(over: int, below: int) -> int:
        return round(over * found.opacity + below * (1 - found.opacity))

    red, green, blue = starmap(blend, zip(found.colour, under, strict=True))
    return red, green, blue
