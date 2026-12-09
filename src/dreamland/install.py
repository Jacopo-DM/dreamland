"""Turn an app into an installed app on the Mac or the iPhone.

A Swift program, `shell/Shell.swift`, shows the app's web page. Xcode builds it.
"""

import os
import re
import shutil

# Xcode can be used only through its commands.
import subprocess  # ruff: ignore[suspicious-subprocess-import]
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

from dreamland import bundle, outside, project, session, start
from dreamland.model import KnownError

type Device = Literal["mac", "iphone"]

APPLICATIONS = Path("/Applications")
# Where a Mac app keeps its data, in a folder named by its identifier.
SUPPORT = Path.home() / "Library/Application Support"
# Where an app says what it is.
INFO = "Contents/Info.plist"
DAMAGED = "may be damaged: its Info.plist is unreadable"
# Finds out, in the app's own environment, whether all that it needs is there.
TRY = """
import importlib, sys
sys.path.insert(0, sys.argv[1])
import dreamland.window
importlib.import_module(sys.argv[2])
"""


class InstallError(KnownError):
    """An app cannot be installed."""


def install(
    app_file: Path,
    pyodide: Path | None,
    device: Device,
    *,
    icon: Path | None = None,
) -> str:
    """Build an app and install it, in place of an older copy of it.

    Parameters
    ----------
    app_file : Path
        The Python file that defines the app. Its icon is `icon.png` in the
        folder of the app's own files (see `bundle.build`), if that exists.
    pyodide : Path | None
        The folder with Pyodide's files, or None if the app's Python runs on
        the computer. The app must then be in a uv project.
    device : Device
        Where the app goes.
    icon : Path | None
        A picture for the icon, such as the project's logo, in place of
        `icon.png` in the folder of the app's own files.

    Returns
    -------
    str
        What was done, in lines for the user.

    Raises
    ------
    InstallError
        If the app cannot be built or installed there, or if the Mac app runs.
    """
    if pyodide is None and device == "iphone":
        message = (
            "This app inherits from LocalApp, so its Python runs on the "
            "computer. The iPhone cannot run it"
        )
        raise InstallError(message)
    data = SUPPORT / project.identifier(app_file.stem) / "data.json"
    if device == "mac" and start.runs(data):
        # Its Python would lose its files while it runs.
        message = "The app runs. Quit it, then install it again"
        raise InstallError(message)
    with TemporaryDirectory() as name:
        folder = Path(name)
        title = prepare(app_file, pyodide, folder, icon=icon)
        if device == "mac":
            built = _build(folder, "Release", "generic/platform=macOS")
            place = _replace(built, APPLICATIONS / f"{title}.app")
            return "\n".join((f"{place} is installed", *_warn(place.parent)))
        team, phone = _team(), _phone(folder)
        built = _build(
            folder,
            "Release-iphoneos",
            f"id={phone}",
            "-allowProvisioningUpdates",
            "-allowProvisioningDeviceRegistration",
            f"DEVELOPMENT_TEAM={team}",
        )
        _run(
            "xcrun",
            "devicectl",
            "device",
            "install",
            "app",
            "--device",
            phone,
            built,
        )
        return f"{title} is installed on the iPhone"


def prepare(
    app_file: Path,
    pyodide: Path | None,
    folder: Path,
    *,
    icon: Path | None = None,
) -> str:
    """Make the Xcode project of an app.

    Parameters
    ----------
    app_file : Path
        The Python file that defines the app.
    pyodide : Path | None
        The folder with Pyodide's files, or None if the app's Python runs on
        the computer. The app must then be in a uv project.
    folder : Path
        An empty folder for the project.
    icon : Path | None
        A picture for the icon, in place of `icon.png` in the folder of the
        app's own files.

    Returns
    -------
    str
        The app's name, which is the title of its first page.

    Raises
    ------
    InstallError
        If the app gives an icon that does not exist.
    """
    if icon is not None and not icon.is_file():
        message = f"There is no icon {icon}"
        raise InstallError(message)
    title = _title(app_file)
    if pyodide is None:
        _add_python(app_file, folder / "python")
    else:
        with TemporaryDirectory() as name:
            bundle.build(app_file, pyodide, Path(name))
            # Pyodide is a link there, and a real copy here.
            shutil.copytree(name, folder / "page")
    icon = icon or app_file.with_suffix("") / "icon.png"
    project.write(folder, title, app_file.stem, local=pyodide is None)
    places = project.draw_assets(folder, with_icon=icon.exists())
    for pixels, place in places.items():
        _run("sips", "-z", pixels, pixels, icon, "--out", place)
    _run("xcodegen", "generate", "--quiet", "--spec", folder / "project.json")
    return title


def _title(app_file: Path) -> str:
    sys.path.insert(0, str(app_file.parent.resolve()))
    try:
        reply = session.start(app_file.stem, None).reply()
    except session.AppError as error:
        raise InstallError(str(error)) from error
    finally:
        sys.path.pop(0)
    title = outside.title(reply)
    # Other characters mean something to macOS or to Xcode.
    if re.fullmatch(r"\w[\w -]*", title) is None:
        message = (
            f"The title of the page names the app, but {title!r} has "
            "characters other than letters, digits, spaces and hyphens"
        )
        raise InstallError(message)
    return title


def _add_python(app_file: Path, folder: Path) -> None:
    """Copy an app's code, and make the Python environment that it needs.

    Parameters
    ----------
    app_file : Path
        The Python file that defines the app.
    folder : Path
        Where to make the folders `app` and `env`.

    Raises
    ------
    InstallError
        If the app is not in a uv project, or lacks a package there.
    """
    app_file = app_file.resolve()
    root = next(
        (each for each in app_file.parents if (each / "uv.lock").exists()), None
    )
    if root is None:
        message = f"{app_file} is not in a uv project (there is no uv.lock)"
        raise InstallError(message)
    code = folder / "app"
    project.copy_code(app_file, code)
    fresh = [
        # uv would take an older copy of these from its cache.
        f"--reinstall-package={name}"
        for name in outside.packages((root / "uv.lock").read_bytes())
    ]
    env = folder / "env"
    with TemporaryDirectory() as name:
        made = Path(name) / "env"
        _run(
            "uv",
            "sync",
            "--quiet",
            "--locked",
            "--no-default-groups",
            "--no-editable",
            *fresh,
            # Of a workspace, only the project that holds the app.
            "--directory",
            app_file.parent,
            UV_PROJECT_ENVIRONMENT=made,
        )
        (env / "bin").mkdir(parents=True)
        # A link to a file outside the app would break the app's signature.
        shutil.copy((made / "bin/python").resolve(), env / "bin/python")
        shutil.copy(made / "pyvenv.cfg", env)
        shutil.copytree(made / "lib", env / "lib")
    _run(env / "bin/python", "-I", "-B", "-c", TRY, code, app_file.stem)


def _build(folder: Path, products: str, destination: str, *more: str) -> Path:
    _run(
        "xcodebuild",
        "-quiet",
        "-project",
        folder / "Shell.xcodeproj",
        "-scheme",
        "App",
        "-configuration",
        "Release",
        "-destination",
        destination,
        "-derivedDataPath",
        folder / "derived",
        *more,
        "build",
    )
    (built,) = (folder / "derived/Build/Products" / products).glob("*.app")
    return built


def _replace(built: Path, place: Path) -> Path:
    """Put a Mac app in its place, all at once.

    Returns
    -------
    Path
        The place.

    Raises
    ------
    InstallError
        If another app is there, the app is already there under another
        title, or the folder cannot be changed.
    """
    if place.exists() and _identifier(place) != _identifier(built):
        damaged = f"{DAMAGED}. It was not replaced"
        problem = damaged if _is_unreadable(place) else "is another app"
        message = f"{place} {problem}"
        raise InstallError(message)
    for other in place.parent.glob("*.app"):
        # Both would save to the same file.
        if other != place and _identifier(other) == _identifier(built):
            message = f"{other} is this app under an older title. Delete it"
            raise InstallError(message)
    try:
        # On the same disk as the place, so that a move takes no time.
        with TemporaryDirectory(dir=place.parent, prefix=".dreamland-") as name:
            new, old = Path(name) / "new.app", Path(name) / "old.app"
            shutil.copytree(built, new, symlinks=True)
            _swap(new, place, old)
    except OSError as error:
        message = f"Cannot install {place}: {error}"
        raise InstallError(message) from error
    return place


def _swap(new: Path, place: Path, old: Path) -> None:
    if place.exists():
        place.rename(old)
    try:
        new.rename(place)
    except OSError:
        # The folder that holds it is about to be deleted.
        if old.exists():
            old.rename(place)
        raise


def _warn(folder: Path) -> list[str]:
    return [
        # It may still work, and may be a program that the user bought.
        f"{app} {DAMAGED}"
        for app in sorted(folder.glob("*.app"))
        if _is_unreadable(app)
    ]


def _is_unreadable(app: Path) -> bool:
    try:
        outside.identifier((app / INFO).read_bytes())
    except (FileNotFoundError, NotADirectoryError):
        # It has no such file.
        return False
    except (OSError, ValueError):
        return True
    return False


def _identifier(app: Path) -> str | None:
    try:
        return outside.identifier((app / INFO).read_bytes())
    except (OSError, ValueError):
        return None


def _team() -> str:
    settings = _run("defaults", "export", "com.apple.dt.Xcode", "-")
    paid = outside.paid_teams(settings.encode())
    if len(paid) != 1:
        message = (
            f"Xcode knows {len(paid)} paid Apple developer teams, not one. "
            "Sign in again in Xcode, Settings, Apple Accounts"
        )
        raise InstallError(message)
    return next(iter(paid))


def _phone(folder: Path) -> str:
    found = folder / "devices.json"
    _run("xcrun", "devicectl", "list", "devices", "--json-output", found)
    phones = outside.iphones(found.read_bytes())
    if len(phones) != 1:
        message = (
            f"{len(phones)} iPhones are connected, not one. "
            "Connect the iPhone with a cable and unlock it"
        )
        raise InstallError(message)
    return phones[0]


def _run(*command: str | int | Path, **environment: Path) -> str:
    words = [str(word) for word in command]
    variables = {name: str(value) for name, value in environment.items()}
    try:
        # The commands are fixed, and no shell reads them.
        done = subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]
            words,
            capture_output=True,
            text=True,
            check=False,
            env={**os.environ, **variables},
        )
    except FileNotFoundError as error:
        message = f"{words[0]} is not installed"
        raise InstallError(message) from error
    if done.returncode != 0:
        output = (done.stdout + done.stderr).strip()
        errors = [
            line for line in output.splitlines() if "error:" in line.lower()
        ]
        message = f"{words[0]} failed:\n" + ("\n".join(errors) or output)
        raise InstallError(message)
    return done.stdout
