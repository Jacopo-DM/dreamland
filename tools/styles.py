"""Count the different values that the CSS writes out, by kind.

Run it with: uv run python tools/styles.py

A value that stands in a custom property, such as `--corner: 9px`, has a name
and does not count, and neither does 0. The sizes of boxes, borders
and outlines, and how far a part is moved, do not count either, because most
belong to one part.
"""

import re
from collections import Counter
from pathlib import Path

from rich.console import Console
from rich.traceback import install

install(show_locals=False)
console = Console(highlight=False, soft_wrap=True)
print = console.print  # ruff: ignore[builtin-variable-shadowing]

LOOK = Path(__file__).parents[1] / "web" / "src" / "look"
NUMBER = r"-?(?:\d*\.)?\d+(?:px|em|rem|ms|s|%|vh|dvh|vw|ch|deg)?"
COLOUR = (
    r"#[0-9a-fA-F]{3,8}\b|(?:rgb|hsl|oklch)a?\([^()]*(?:\([^()]*\)[^()]*)*\)"
)
SPACE = r"(?:margin|padding|gap|row-gap|column-gap|inset)(?:-[a-z-]+)?"
# What to look at in a rule: the names of its properties, and its values.
KINDS = {
    "colours": (r"[a-z-]+", COLOUR),
    "font sizes": (r"font-size|font", r"-?(?:\d*\.)?\d+(?:px|em|rem)"),
    "font weights": (r"font-weight", r"\d+|bold|normal"),
    "line heights": (r"line-height", NUMBER),
    "spacing": (SPACE, r"-?(?:\d*\.)?\d+(?:px|em|rem)"),
    "corners": (r"border(?:-[a-z]+)*-radius", NUMBER),
    "shadows": (r"box-shadow|filter|text-shadow", r"[^;]+"),
    "strokes": (r"stroke-width", NUMBER),
    "layers": (r"z-index", r"-?\d+"),
    "motion": (r"transition|animation", r"[\d.]+m?s\b"),
}
COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
RULE = re.compile(r"(?<![\w-])(-{0,2}[a-z][\w-]*)\s*:\s*([^;{}]+)[;}]")
EDGE = re.compile(r"@(?:media|container)[^{]*?((?:min|max)-width:\s*\d+px)")


def count(css: str) -> dict[str, Counter[str]]:
    css = COMMENT.sub("", css)
    found = {kind: Counter[str]() for kind in KINDS}
    for name, value in RULE.findall(css):
        if name.startswith("--"):
            continue
        for kind, (names, values) in KINDS.items():
            if re.fullmatch(names, name):
                found[kind].update(
                    each.strip()
                    for each in re.findall(values, value)
                    if not re.fullmatch(r"0(?:px)?|none", each.strip())
                )
    found["shadows"] = Counter({
        value: times
        for value, times in found["shadows"].items()
        if not re.fullmatch(r"var\(--[\w-]+\)", value)
    })
    found["breakpoints"] = Counter(EDGE.findall(css))
    return found


def main() -> None:
    """Print each kind with its values."""
    css = "\n".join(
        file.read_text(encoding="utf-8") for file in sorted(LOOK.glob("*.css"))
    )
    found = count(css)
    for kind, values in found.items():
        print(f"{kind}: {len(values)} different, {values.total()} in all")
        for value, times in values.most_common():
            print(f"    {times:3} {value}")
    print(f"different values: {sum(map(len, found.values()))}")


if __name__ == "__main__":
    main()
