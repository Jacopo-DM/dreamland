"""Tests of the bundle."""

from pathlib import Path

from dreamland import bundle
from dreamland import pyodide as pyodide_files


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


def test_pyodide_licences(tmp_path: Path) -> None:
    """A page with Pyodide holds its licence, and that of its Python."""
    app, pyodide, page = make(tmp_path)
    bundle.build(app, pyodide, page)
    text = (page / "pyodide.LICENSE.txt").read_text(encoding="utf-8")
    source = "https://github.com/pyodide/pyodide/tree/"
    assert f"{source}{pyodide_files.VERSION}\n" in text
    assert f"{source}{pyodide_files.VERSION}/cpython/patches\n" in text
    makefile = f"/blob/{pyodide_files.VERSION}/Makefile.envs\n"
    assert makefile in text
    assert "Mozilla Public License Version 2.0" in text
    assert "PYTHON SOFTWARE FOUNDATION LICENSE VERSION 2" in text


def test_no_pyodide_licences(tmp_path: Path) -> None:
    """A page without Pyodide does not say that it holds Pyodide."""
    app, _, page = make(tmp_path)
    bundle.build(app, None, page)
    assert not (page / "pyodide.LICENSE.txt").exists()
