"""Tests of the theme."""

import re

from dreamland.bundle import PACKAGE
from dreamland.theme import Theme


def test_css() -> None:
    """The theme sets every variable that the look uses, and no other."""
    # The page sets these for each picture, number and bar chart.
    of_a_part = {"--wide", "--shape", "--longest"}
    look = (PACKAGE / "web" / "dreamland.css").read_text()
    own = set(re.findall(r"(--[a-z-]+):", look))
    used = set(re.findall(r"var\((--[a-z-]+)\)", look))
    theme = Theme().css()
    assert set(re.findall(r"(--[a-z-]+):", theme)) == (used - own - of_a_part)
    assert "--error:#ffa9b4;" in theme
