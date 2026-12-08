"""Tests of downloading Pyodide."""

import hashlib
import io
from http.client import IncompleteRead
from pathlib import Path
from urllib.error import URLError

import pytest

from dreamland import pyodide

CONTENT = b"the file"


@pytest.fixture
def urls(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    asked: list[str] = []

    def urlopen(url: str, timeout: int) -> io.BytesIO:
        assert timeout > 0
        asked.append(url)
        return io.BytesIO(CONTENT)

    monkeypatch.setattr(pyodide, "urlopen", urlopen)
    return asked


def test_fetch(
    tmp_path: Path, urls: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each file is downloaded once."""
    digest = hashlib.sha256(CONTENT).hexdigest()
    monkeypatch.setattr(pyodide, "FILES", {"a.zip": digest, "b.mjs": digest})
    folder = tmp_path / "new"
    pyodide.fetch(folder)
    pyodide.fetch(folder)
    assert [url.rsplit("/", 1)[1] for url in urls] == ["a.zip", "b.mjs"]
    assert sorted(p.name for p in folder.iterdir()) == ["a.zip", "b.mjs"]
    assert (folder / "a.zip").read_bytes() == CONTENT


@pytest.mark.parametrize("error", [URLError("offline"), IncompleteRead(b"")])
def test_no_answer(
    error: Exception, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A download that fails says which, and why."""

    def urlopen(*_: object, **__: object) -> io.BytesIO:
        raise error

    monkeypatch.setattr(pyodide, "urlopen", urlopen)
    monkeypatch.setattr(pyodide, "FILES", {"a.zip": "0" * 64})
    with pytest.raises(pyodide.DownloadError) as caught:
        pyodide.fetch(tmp_path)
    assert "a.zip" in str(caught.value)
    assert str(error) in str(caught.value)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.usefixtures("urls")
def test_wrong_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A file with other content is refused and not kept."""
    monkeypatch.setattr(pyodide, "FILES", {"a.zip": "0" * 64})
    with pytest.raises(pyodide.DownloadError, match=r"a\.zip"):
        pyodide.fetch(tmp_path)
    assert list(tmp_path.iterdir()) == []
