"""Tests of the helpers for an app's own tests."""

import http.client
import json
from http import HTTPStatus
from pathlib import Path
from typing import override
from urllib.parse import urlsplit

import pytest

from dreamland import LocalApp, Page, Text, UserError, testing


class Counter(LocalApp):
    count: int = 0

    @override
    def page(self) -> Page:
        return Page("Counter", Text(str(self.count)))


class Named(LocalApp):
    tab: str = "a"
    lock: str = "b"
    attach: str = "c"

    @override
    def page(self) -> Page:
        return Page("Named", Text(self.tab + self.lock + self.attach))


def _refuse() -> None:
    message = "Not now."
    raise UserError(message)


def _crash() -> None:
    message = "oh no"
    raise ValueError(message)


def _get(url: str, path: str) -> tuple[int, str]:
    connection = http.client.HTTPConnection(urlsplit(url).netloc, timeout=10)
    try:
        connection.request("GET", path)
        response = connection.getresponse()
        return response.status, response.read().decode()
    finally:
        connection.close()


def test_serving() -> None:
    """The address answers with the app's page until the block ends."""
    with testing.serving(Counter()) as url:
        status, page = _get(url, "/")
        assert status == HTTPStatus.OK
        # The page is that of the file that defines the app.
        assert "<title>test_testing</title>" in page
        assert _get(url, "/files/a.txt")[0] == HTTPStatus.NOT_FOUND
    with pytest.raises(OSError, match="refused"):
        _get(url, "/")


def test_serving_saves(tmp_path: Path) -> None:
    """A change in the served app goes to the file that the test names."""
    app = Counter()
    file = tmp_path / "data.json"
    with testing.serving(app, data=file), app.change():
        app.count = 3
    assert json.loads(file.read_text()) == {"count": 3}
    assert app.page() == Page("Counter", Text("3"))


def _fail_while_serving(found: list[str]) -> None:
    with testing.serving(Counter()) as url:
        found.append(url)
        raise ZeroDivisionError


def test_serving_ends_after_error() -> None:
    """The server stops when the block raises."""
    found: list[str] = []
    with pytest.raises(ZeroDivisionError):
        _fail_while_serving(found)
    with pytest.raises(OSError, match="refused"):
        _get(found[0], "/")


def test_serving_files(tmp_path: Path) -> None:
    """The page has the files of the folder next to the file that is named."""
    files = tmp_path / "mine"
    files.mkdir()
    (files / "a.txt").write_text("hello")
    with testing.serving(Counter(), file=tmp_path / "mine.py") as url:
        assert _get(url, "/files/a.txt") == (HTTPStatus.OK, "hello")


def test_names() -> None:
    """A tab can show an app with fields named like dreamland's insides."""
    with testing.serving(Named()) as url:
        connection = http.client.HTTPConnection(
            urlsplit(url).netloc, timeout=10
        )
        connection.request("GET", "/pages")
        response = connection.getresponse()
        assert b'"abc"' in response.readline()
        response.close()
        connection.close()


def test_start() -> None:
    """The work in the background starts, and its errors can be read."""
    app = Counter()
    app.in_background(_refuse)
    app.in_background(_crash)
    errors = testing.start(app)
    found = sorted(errors.get(timeout=10) for _ in range(2))
    assert found == ["Not now.", "ValueError: oh no"]


def test_every() -> None:
    """Rounds go on after an error, and the wait may come from a function."""
    app = Counter()
    quick = 2
    waits: list[float] = []

    def wait() -> float:
        waits.append(0.01 if len(waits) < quick else 3600)
        return waits[-1]

    def work() -> None:
        with app.change():
            app.count += 1
        _refuse()

    app.every(wait, work)
    app.every(3600, _crash)
    errors = testing.start(app)
    found = sorted(errors.get(timeout=10) for _ in range(4))
    assert found == ["Not now.", "Not now.", "Not now.", "ValueError: oh no"]
    assert app.count == quick + 1


def test_every_bad_wait() -> None:
    """An error in the function that gives the wait shows on the page."""
    app = Counter()

    def wait() -> float:
        msg = "no wait"
        raise ValueError(msg)

    app.every(wait, lambda: None)
    errors = testing.start(app)
    assert errors.get(timeout=10) == "ValueError: no wait"
