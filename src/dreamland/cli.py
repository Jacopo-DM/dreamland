"""The `dreamland` command."""

import argparse
import sys
from pathlib import Path

from pydantic import FilePath, ValidationError

from dreamland import install, pyodide, start
from dreamland.model import KnownError, Model
from dreamland.theme import Theme

# An app's data belongs to its address, port included, so this never changes.
PORT = 8051
# How many ports to try for an app that keeps its data in a file instead.
TRIES = 10


class Arguments(Model):
    """What the command line asks for."""

    file: FilePath
    # Where to install the app. Without it, the browser opens the app.
    device: install.Device | None = None
    # A picture for the installed app's icon.
    icon: Path | None = None


def main() -> None:
    """Run the command."""
    parser = argparse.ArgumentParser(prog="dreamland")
    commands = parser.add_subparsers(required=True)
    run = commands.add_parser("run", help="open an app in the browser")
    run.add_argument("file", help="the Python file that defines the app")
    put = commands.add_parser("install", help="install an app")
    put.add_argument("file", help="the Python file that defines the app")
    put.add_argument("device", choices=("mac", "iphone"))
    put.add_argument("--icon", help="a picture for the app's icon")
    commands.add_parser("colours", help="print the colours of the look as CSS")
    given = parser.parse_args()
    # Only this command needs no file.
    if not vars(given):
        sys.stdout.write(Theme().colours())
        return
    try:
        arguments = Arguments.model_validate(vars(given))
    except ValidationError:
        sys.exit(f"dreamland: There is no file {given.file}")

    try:
        _do(arguments)
    except KnownError as error:
        sys.exit(f"dreamland: {error}")


def _do(arguments: Arguments) -> None:
    app = start.find_app(arguments.file)
    files = Path.home() / ".cache" / "dreamland" / f"pyodide-{pyodide.VERSION}"
    if app is None:
        pyodide.fetch(files)
    if arguments.device is not None:
        used = files if app is None else None
        done = install.install(
            arguments.file, used, arguments.device, icon=arguments.icon
        )
        sys.stdout.write(f"{done}\n")
    elif app is None:
        start.open_page(arguments.file, files, PORT)
    else:
        ports = range(PORT, PORT + TRIES)
        start.open_local(app, arguments.file.stem, ports)
