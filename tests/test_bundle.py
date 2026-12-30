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


def test_library_licences(tmp_path: Path) -> None:
    """The text has a part with the licence of each library in Pyodide."""
    app, pyodide, page = make(tmp_path)
    bundle.build(app, pyodide, page)
    text = (page / "pyodide.LICENSE.txt").read_text(encoding="utf-8")
    # The first three are the opening lines, then Pyodide and Python.
    parts = text.split("=" * 78 + "\nThe license of ")[3:]
    notices = {
        "Emscripten": "Copyright (c) 2010-2014 Emscripten authors",
        "musl": "Copyright © 2005-2020 Rich Felker",
        "the LLVM libraries": "LLVM Exceptions to the Apache 2.0 License",
        "dlmalloc": "public domain",
        "hiwire": "https://github.com/pyodide/hiwire/tree/",
        "libffi": "Copyright (c) 1996-2022  Anthony Green",
        "zlib": "(C) 1995-2022 Jean-loup Gailly and Mark Adler",
        "bzip2": "(C) 1996-2010 Julian R Seward",
        "liblzma": "public domain",
        "Zstandard 1.5.7": "Copyright (c) Meta Platforms, Inc.",
        "SQLite": "The author disclaims copyright",
        "HACL*": "INRIA, CMU and Microsoft Corporation",
        "expat": "Copyright (c) 2001-2025 Expat maintainers",
        "libmpdec": "Stefan Krah",
        "mimalloc": "Microsoft Corporation, Daan Leijen",
        "Mersenne Twister": "Makoto Matsumoto and Takuji Nishimura",
        "SipHash24": "Marek Majkowski",
        "strtod and dtoa": "by Lucent Technologies",
        "cfuhash": "Copyright (c) 2005 Don Owens",
        "Global Unbounded Sequences": "Jeffrey Roberson",
        "Zstandard bindings": "Ma Lin and contributors",
        "the original string type": "Copyright (c) 1999 by Secret Labs AB",
        "the locale module": "Martin von Loewis",
        "getopt": "Copyright 1992-1994, David Gottner",
        "the Unicode Character Database": "Unicode, Inc.",
        "UUencode": "Copyright 1994 by Lance Ellinghouse",
        "uvloop": "MagicStack Inc.",
        "packaging": "Copyright (c) Donald Stufft",
        "pip": "The pip developers",
        "ErrorStackParser and StackFrame": "Copyright (c) 2017 Eric Wendelin",
        "@arrowood.dev/socket": "Copyright (c) 2023 Ethan Arrowood",
        "MiniLZ4": "Copyright (c) 2012 Pierre Curto",
    }
    for part, (library, notice) in zip(parts, notices.items(), strict=True):
        assert part.startswith(library)
        assert notice in part


def test_no_pyodide_licences(tmp_path: Path) -> None:
    """A page without Pyodide does not say that it holds Pyodide."""
    app, _, page = make(tmp_path)
    bundle.build(app, None, page)
    assert not (page / "pyodide.LICENSE.txt").exists()
