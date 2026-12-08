"""Tests of the Python of an installed Mac app."""

import http.client
import os
import signal
import sys
from pathlib import Path

import pytest

from dreamland import session, window

DUP2 = os.dup2
APP = """
from dreamland import {base}, Page


class Hello({base}):
    def page(self) -> Page:
        return Page("Hello")
"""


class Computer:
    """Stands in for the operating system, which would stop the tests."""

    def __init__(self, capture: pytest.CaptureFixture[str]) -> None:
        self.capture = capture
        self.pages: list[str] = []
        self.killed: list[tuple[int, int]] = []

    def getppid(self) -> int:
        """Use the app once, and then end the program that started it.

        Returns
        -------
        int
            The number of the parent.
        """
        if self.pages:
            return 1
        port = int(self.capture.readouterr().out)
        connection = http.client.HTTPConnection("127.0.0.1", port)
        connection.request("POST", "/reply", "")
        self.pages.append(connection.getresponse().read().decode())
        connection.close()
        return 2

    @staticmethod
    def dup2(old: int, new: int) -> int:
        # pytest itself uses other numbers, to capture what a test prints.
        return new if (old, new) == (2, 1) else DUP2(old, new)

    def killpg(self, group: int, number: int) -> None:
        self.killed.append((group, number))


@pytest.fixture
def computer(
    monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> Computer:
    computer = Computer(capfd)
    monkeypatch.setattr(os, "getppid", computer.getppid)
    monkeypatch.setattr(os, "killpg", computer.killpg)
    monkeypatch.setattr(os, "setpgrp", lambda: None)
    monkeypatch.setattr(os, "dup2", computer.dup2)
    monkeypatch.setattr(window, "PAUSE", 0)
    monkeypatch.setattr("sys.path", sys.path.copy())
    monkeypatch.setenv("PATH", "/bin")
    return computer


def test_window(
    computer: Computer, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The app runs until its window's program ends, and all stops with it."""
    file = tmp_path / "pytest_window.py"
    file.write_text(APP.format(base="LocalApp"), encoding="utf-8")
    data = str(tmp_path / "data.json")
    monkeypatch.setattr("sys.argv", ["window", str(file), data])
    window.main()
    (page,) = computer.pages
    assert "Hello" in page
    assert computer.killed == [(0, signal.SIGTERM)]
    assert os.environ["PATH"] == "/opt/homebrew/bin:/usr/local/bin:/bin"


@pytest.mark.usefixtures("computer")
def test_other_app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """An app whose Python runs in the page is refused."""
    file = tmp_path / "pytest_page_app.py"
    file.write_text(APP.format(base="App"), encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["window", str(file), "data.json"])
    with pytest.raises(session.AppError, match="LocalApp"):
        window.main()
