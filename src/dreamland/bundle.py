"""Put everything that an app's web page needs in one folder."""

import html
import shutil
import zipfile
from pathlib import Path
from string import Template

from dreamland.theme import Ivory, Silver, Theme

PACKAGE = Path(__file__).parent
FONT = "AtkinsonHyperlegibleNext.ttf"
# The icon of an app without its own: a jewel. It is not a ring, which would
# look as if the page were loading.
ICON = (
    "data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg'"
    " viewBox='0 0 16 16'><rect width='16' height='16' rx='3' fill='{page}'/>"
    "<path d='M8 2.5 13.5 8H2.5z' fill='{bright}'/>"
    "<path d='M2.5 8h11L8 13.5z' fill='{dark}'/></svg>"
)


def build(app_file: Path, pyodide: Path | None, folder: Path) -> None:
    """Build the web page of an app.

    Parameters
    ----------
    app_file : Path
        The Python file that defines the app. The app may bring files of
        its own, such as an HTML page to show in a frame, in a folder next
        to it with the same name without `.py`: the files of
        `examples/outline.py` are in `examples/outline/`. If that folder
        exists, it is copied, with all subfolders, to `files` in the page,
        so `examples/outline/a/b.html` is served as `files/a/b.html`. If it
        does not exist, or is a plain file, the page has no `files`. The
        page's icon is `icon.png` in that folder, or else a jewel.
    pyodide : Path | None
        The folder with Pyodide's files, or None if the app's Python runs on
        the computer.
    folder : Path
        An empty folder for the page.
    """
    for name in (
        "dreamland.js",
        # Of React and uPlot, whose licence asks that every copy has its text.
        "dreamland.js.LICENSE.txt",
        "dreamland.css",
        FONT,
        f"{FONT}.LICENSE.txt",
    ):
        shutil.copy(PACKAGE / "web" / name, folder)
    theme = Theme()
    own_files = app_file.with_suffix("")
    if (own_files / "icon.png").is_file():
        icon = "files/icon.png"
    else:
        icon = ICON.format(
            page=theme.page, bright=theme.accent_bright, dark=theme.accent
        ).replace("#", "%23")
    index = (PACKAGE / "web" / "index.html").read_text()
    values = {
        "app": html.escape(app_file.stem),
        "python": "computer" if pyodide is None else "page",
        "icon": icon,
        "theme": theme.css()
        + Silver().css(":root[data-look=silver]")
        + Ivory().css(":root[data-look=ivory]"),
    }
    (folder / "index.html").write_text(Template(index).substitute(values))
    if own_files.is_dir():
        shutil.copytree(own_files, folder / "files")
    if pyodide is None:
        return
    (folder / "pyodide").symlink_to(pyodide, target_is_directory=True)
    # Pyodide's own files hold neither its licence nor that of its Python.
    shutil.copy(PACKAGE / "pyodide.LICENSE.txt", folder)
    with zipfile.ZipFile(folder / "python.zip", "w") as archive:
        archive.write(app_file, app_file.name)
        for path in sorted(PACKAGE.rglob("*.py")):
            archive.write(path, path.relative_to(PACKAGE.parent))
