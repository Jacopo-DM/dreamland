"""Tests of the bundle."""

from pathlib import Path

from dreamland import bundle


def make(tmp_path: Path) -> tuple[Path, Path, Path]:
    # The app's file, an empty Pyodide folder (build only links to it) and
    # the empty folder for the page.
    source = tmp_path / "source"
    source.mkdir()
    app = source / "graph.py"
    app.touch()
    pyodide = tmp_path / "pyodide"
    pyodide.mkdir()
    page = tmp_path / "page"
    page.mkdir()
    return app, pyodide, page


def test_files_folder(tmp_path: Path) -> None:
    """The folder next to the app is copied, with subfolders, to `files`."""
    app, pyodide, page = make(tmp_path)
    nested = app.parent / "graph" / "a"
    nested.mkdir(parents=True)
    (nested / "b.html").write_text("<p>b</p>")
    bundle.build(app, pyodide, page)
    assert (page / "files" / "a" / "b.html").read_text() == "<p>b</p>"


def test_no_files_folder(tmp_path: Path) -> None:
    """An app without a folder gets no `files` folder."""
    app, pyodide, page = make(tmp_path)
    bundle.build(app, pyodide, page)
    assert not (page / "files").exists()
    assert (page / "index.html").is_file()


def test_plain_file_is_not_a_folder(tmp_path: Path) -> None:
    """A plain file with the folder's name does not make a `files` folder."""
    app, pyodide, page = make(tmp_path)
    (app.parent / "graph").touch()
    bundle.build(app, pyodide, page)
    assert not (page / "files").exists()


def test_licence_texts(tmp_path: Path) -> None:
    """The page holds the licence texts of the code and font in it."""
    app, pyodide, page = make(tmp_path)
    bundle.build(app, pyodide, page)
    scripts = (page / "dreamland.js.LICENSE.txt").read_text(encoding="utf-8")
    assert "Copyright (c) Meta Platforms, Inc." in scripts
    assert "Copyright (c) 2022 Leon Sorokin" in scripts
    font = page / "AtkinsonHyperlegibleNext.ttf.LICENSE.txt"
    assert "SIL OPEN FONT LICENSE" in font.read_text(encoding="utf-8").upper()
