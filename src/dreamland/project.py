"""The files of the Xcode project that becomes an installed app."""

import json
import shutil
from itertools import product
from pathlib import Path

from dreamland.theme import Ivory, Silver, Theme

SHELL = Path(__file__).parent / "shell"
# The icons of a Mac app: their sizes, each for two screen types.
MAC_ICONS = tuple(product((16, 32, 128, 256, 512), (1, 2)))
ICON_SIZE = 1024


def write(folder: Path, title: str, stem: str, *, local: bool) -> None:
    """Write the Swift program, and what xcodegen makes the project from.

    Parameters
    ----------
    folder : Path
        The folder of the project.
    title : str
        The app's name.
    stem : str
        The name of the app's Python file, without `.py`.
    local : bool
        Whether the app's Python runs on the computer.
    """
    shutil.copy(SHELL / "Shell.swift", folder)
    spec = _spec(title, stem, local=local)
    (folder / "project.json").write_text(json.dumps(spec))


def identifier(stem: str) -> str:
    """Give the name by which the Mac and iOS tell an app apart.

    A new one would lose the app's data.

    Parameters
    ----------
    stem : str
        The name of the app's Python file, without `.py`.

    Returns
    -------
    str
        The name, such as `area51.dreamland.my-app`.
    """
    return f"area51.dreamland.{stem.replace('_', '-')}"


def _spec(title: str, stem: str, *, local: bool) -> object:
    # For xcodegen, which writes the Xcode project.
    settings = {
        "PRODUCT_NAME": title,
        "PRODUCT_MODULE_NAME": "Shell",
        "PRODUCT_BUNDLE_IDENTIFIER": identifier(stem),
        "SWIFT_VERSION": "6.0",
        "TARGETED_DEVICE_FAMILY": "1",
        "ASSETCATALOG_COMPILER_APPICON_NAME": "AppIcon",
        "CODE_SIGN_STYLE": "Automatic",
        # For this Mac only, which needs no Apple account.
        "CODE_SIGN_IDENTITY[sdk=macosx*]": "-",
        "MARKETING_VERSION": "1.0",
        "CURRENT_PROJECT_VERSION": "1",
    }
    info: dict[str, object] = {
        "CFBundleDisplayName": title,
        "CFBundleShortVersionString": "$(MARKETING_VERSION)",
        "UILaunchScreen": {"UIColorName": "Page"},
        "LSApplicationCategoryType": "public.app-category.productivity",
    }
    if local:
        info["DreamlandFile"] = f"{stem}.py"
        # The window shows a page from this computer.
        info["NSAppTransportSecurity"] = {"NSAllowsLocalNetworking": True}
    return {
        "name": "Shell",
        "options": {"deploymentTarget": {"iOS": "26.0", "macOS": "26.0"}},
        "targets": {
            "App": {
                "type": "application",
                "platform": "auto",
                "supportedDestinations": ["iOS", "macOS"],
                "sources": [
                    "Shell.swift",
                    "Assets.xcassets",
                    {
                        "path": "python" if local else "page",
                        "type": "folder",
                        "buildPhase": "resources",
                    },
                ],
                "info": {"path": "Info.plist", "properties": info},
                "settings": {"base": settings},
            }
        },
        "schemes": {"App": {"build": {"targets": {"App": "all"}}}},
    }


def draw_assets(project: Path, *, with_icon: bool) -> dict[int, Path]:
    """Write the colours of an Xcode project, and the list of its icons.

    Parameters
    ----------
    project : Path
        The folder of the project.
    with_icon : bool
        Whether the app has an icon.

    Returns
    -------
    dict[int, Path]
        Where the project expects the icon, for each size in pixels.
    """
    folder = project / "Assets.xcassets"
    about = {"author": "xcode", "version": 1}
    dark = {
        **_shade(Theme().page),
        "appearances": [{"appearance": "luminosity", "value": "dark"}],
    }
    # A device that is set to dark shows the dark one, whatever the name.
    for name, light in (("Page", Silver()), ("Ivory", Ivory())):
        colours = folder / f"{name}.colorset"
        colours.mkdir(parents=True)
        (colours / "Contents.json").write_text(
            json.dumps({"info": about, "colors": [_shade(light.page), dark]})
        )
    (folder / "Contents.json").write_text(json.dumps({"info": about}))

    icons = folder / "AppIcon.appiconset"
    icons.mkdir()
    images: list[dict[str, str]] = []
    places: dict[int, Path] = {}
    if with_icon:
        wanted = {size * scale for size, scale in MAC_ICONS} | {ICON_SIZE}
        places = {pixels: icons / f"{pixels}.png" for pixels in sorted(wanted)}
        images = [
            {
                "idiom": "mac",
                "size": f"{size}x{size}",
                "scale": f"{scale}x",
                "filename": f"{size * scale}.png",
            }
            for size, scale in MAC_ICONS
        ]
        images.append({
            "idiom": "universal",
            "platform": "ios",
            "size": f"{ICON_SIZE}x{ICON_SIZE}",
            "filename": f"{ICON_SIZE}.png",
        })
    (icons / "Contents.json").write_text(
        json.dumps({"info": about, "images": images})
    )
    return places


def _shade(colour: str) -> dict[str, object]:
    # A colour such as "#21242b", in the form that Xcode reads.
    digits = colour.removeprefix("#")
    parts = {
        name: f"0x{digits[start : start + 2]}"
        for name, start in (("red", 0), ("green", 2), ("blue", 4))
    }
    return {
        "idiom": "universal",
        "color": {
            "color-space": "srgb",
            "components": {**parts, "alpha": "1"},
        },
    }


def copy_code(app_file: Path, folder: Path) -> None:
    """Copy the Python files of an app, and the app's own files.

    Parameters
    ----------
    app_file : Path
        The Python file that defines the app.
    folder : Path
        Where the copies go.
    """
    home = app_file.parent
    for place, folders, names in home.walk():
        folders[:] = [
            name
            for name in folders
            if not name.startswith(".") and name != "node_modules"
        ]
        for name in names:
            if name.endswith(".py"):
                copy = folder / place.relative_to(home) / name
                copy.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(place / name, copy)
    own_files = app_file.with_suffix("")
    if own_files.is_dir():
        shutil.copytree(own_files, folder / own_files.name, dirs_exist_ok=True)
