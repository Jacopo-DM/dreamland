"""The copy of Pyodide (Python for the browser) that pages load."""

import hashlib
from http.client import HTTPException
from pathlib import Path
from urllib.request import urlopen

from dreamland.model import KnownError

# `pyodide.LICENSE.txt` names this version and that of its Python.
VERSION = "314.0.8"

# Each file that a page needs, with its SHA-256.
FILES = {
    "annotated_types-0.7.0-py3-none-any.whl": (
        "6541523b4b16c1953d2fc9b82fb86c540eea9f78fca329ab371ed13a8b0faa51"
    ),
    "pydantic_core-2.41.5-cp314-cp314-pyemscripten_2026_0_wasm32.whl": (
        "54703fa42a0d4d574283cfb8f08050ba7820c9a42b0a21bc1286407d9a9e54da"
    ),
    "pydantic-2.12.5-py3-none-any.whl": (
        "04854875001e07a8a74d87b7c80296cba168773d8c9804e232d695f82484d7d7"
    ),
    "pyodide-lock.json": (
        "5dc2fc119108bc148c7457dc86e7675b5c87e1cafd420b9c34c1eaef7b36c010"
    ),
    "pyodide.asm.mjs": (
        "22514b8be6980e28a02c8b1d6387ce8dfe666fc4edf8d547cff5dce29ff4d972"
    ),
    "pyodide.asm.wasm": (
        "e14d49ceca9b4a0e274ea918f3a898de2d3880b6e5573a6cfe1a2267ecc70329"
    ),
    "pyodide.mjs": (
        "1bb8cc14f9405aaa7cd4e00c12edd0a8539de9cc026618d6ee5a9663f367dc70"
    ),
    "python_stdlib.zip": (
        "2bd3394a145bfbbe5bbc9d9d6ab9136abbb986c6fef6c142b3a2962227aa5c28"
    ),
    "typing_extensions-4.15.0-py3-none-any.whl": (
        "4fec68770a05408e668a4fa53d6bf4f0f684b9dacf820c7c5d6e97d3ad225e29"
    ),
    "typing_inspection-0.4.2-py3-none-any.whl": (
        "deb989630985f7a7296b90357a947a804a7612cecbb6439d6e71128e01f61051"
    ),
}


class DownloadError(KnownError):
    """A file cannot be downloaded."""


def fetch(folder: Path) -> None:
    """Download the files that are not in a folder yet.

    Parameters
    ----------
    folder : Path
        Where the files go.

    Raises
    ------
    DownloadError
        If a file does not arrive, or is not the one that this version of the
        library expects.
    """
    folder.mkdir(parents=True, exist_ok=True)
    for name, expected in FILES.items():
        path = folder / name
        if path.exists():
            continue
        url = f"https://cdn.jsdelivr.net/pyodide/v{VERSION}/full/{name}"
        try:
            with urlopen(url, timeout=60) as response:
                content: bytes = response.read()
        except (OSError, HTTPException) as error:
            message = f"Cannot download {url}: {error}"
            raise DownloadError(message) from error
        if hashlib.sha256(content).hexdigest() != expected:
            message = f"{url} is not the expected file"
            raise DownloadError(message)
        # Renamed once whole, so that a crash leaves no half a file.
        partial = path.with_suffix(".partial")
        partial.write_bytes(content)
        partial.rename(path)
