"""Tests of the Xcode project of an installed app."""

from pathlib import Path

import pytest
from pydantic import BaseModel, Field

from dreamland import project
from dreamland.theme import Ivory, Silver, Theme


class _Components(BaseModel):
    red: str
    green: str
    blue: str


class _Colour(BaseModel):
    components: _Components


class _Shade(BaseModel):
    color: _Colour
    appearances: list[dict[str, str]] = Field(default_factory=list)


class _Colours(BaseModel):
    colors: list[_Shade]


@pytest.mark.parametrize(
    ("name", "light"), [("Page", Silver()), ("Ivory", Ivory())]
)
def test_colours(name: str, light: Theme, tmp_path: Path) -> None:
    """A window has the colour of the page, on a light and a dark device."""
    project.draw_assets(tmp_path, with_icon=False)
    file = tmp_path / "Assets.xcassets" / f"{name}.colorset" / "Contents.json"
    first, second = _Colours.model_validate_json(file.read_text()).colors

    def digits(shade: _Shade) -> str:
        parts = shade.color.components
        return "#" + "".join(
            part.removeprefix("0x")
            for part in (parts.red, parts.green, parts.blue)
        )

    assert digits(first) == light.page
    assert first.appearances == []
    assert digits(second) == Theme().page
    assert second.appearances == [{"appearance": "luminosity", "value": "dark"}]
