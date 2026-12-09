"""Tests of the command."""

import sys
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from dreamland import cli, install, pyodide, server


@pytest.fixture
def opened(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    # Without a network or a browser, and stopping at once.
    urls: list[str] = []

    def stop(_server: ThreadingHTTPServer, _poll_interval: float) -> None:
        raise KeyboardInterrupt

    # The command adds the app's folder.
    monkeypatch.setattr("sys.path", sys.path.copy())
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setattr(pyodide, "FILES", {})
    monkeypatch.setattr(cli, "PORT", 0)
    monkeypatch.setattr("webbrowser.open", urls.append)
    monkeypatch.setattr(ThreadingHTTPServer, "serve_forever", stop)
    return urls


def test_run(
    tmp_path: Path, opened: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The command opens the app in the browser, until Control+C."""
    app = tmp_path / "app.py"
    app.touch()
    monkeypatch.setattr("sys.argv", ["dreamland", "run", str(app)])
    cli.main()
    assert len(opened) == 1
    assert opened[0].startswith("http://localhost:")


LOCAL = """
from dreamland import LocalApp, Page


class Hello(LocalApp):
    def page(self):
        return Page("Hello")
"""


def test_run_local(
    tmp_path: Path, opened: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """An app whose Python runs on the computer needs no Pyodide."""
    monkeypatch.delattr(pyodide, "fetch")
    app = tmp_path / "pytest_hello.py"
    app.write_text(LOCAL)
    monkeypatch.setattr("sys.argv", ["dreamland", "run", str(app)])
    cli.main()
    assert len(opened) == 1
    assert opened[0].startswith("http://localhost:")


def test_colours(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The command prints the colours, and not the font or the sizes."""
    monkeypatch.setattr("sys.argv", ["dreamland", "colours"])
    cli.main()
    first, *lines, last, end = capsys.readouterr().out.split("\n")
    assert (first, last, end) == (":root {", "}", "")
    assert "    --dreamland-accent-bright: #c477f8;" in lines
    assert all("#" in line for line in lines)


def failure(app: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    # What sys.exit prints, with exit status 1, if it is given a text.
    monkeypatch.setattr("sys.argv", ["dreamland", "run", str(app)])
    with pytest.raises(SystemExit) as caught:
        cli.main()
    assert isinstance(caught.value.code, str)
    assert "\n" not in caught.value.code
    return caught.value.code


def test_missing_file(
    tmp_path: Path, opened: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A file that does not exist is refused."""
    assert "missing.py" in failure(tmp_path / "missing.py", monkeypatch)
    assert opened == []


def test_failed_download(
    tmp_path: Path, opened: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A download that fails stops the command."""

    def fetch(_folder: Path) -> None:
        message = "no network"
        raise pyodide.DownloadError(message)

    monkeypatch.setattr(pyodide, "fetch", fetch)
    app = tmp_path / "app.py"
    app.touch()
    assert "no network" in failure(app, monkeypatch)
    assert opened == []


def test_taken_port(
    tmp_path: Path, opened: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A port that another program uses stops the command."""
    app = tmp_path / "app.py"
    app.touch()
    with server.for_files(tmp_path, 0) as other:
        monkeypatch.setattr(cli, "PORT", other.server_port)
        assert str(other.server_port) in failure(app, monkeypatch)
    assert opened == []


@pytest.mark.usefixtures("opened")
def test_install(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The command installs an app, or says why it cannot."""
    app = tmp_path / "app.py"
    app.touch()

    def put(
        file: Path,
        _pyodide: Path,
        device: install.Device,
        *,
        icon: Path | None,
    ) -> str:
        if device == "iphone":
            message = "no iPhone"
            raise install.InstallError(message)
        return f"{file.name} is installed with {icon}"

    monkeypatch.setattr(install, "install", put)
    monkeypatch.setattr("sys.argv", ["dreamland", "install", str(app), "mac"])
    cli.main()
    assert capsys.readouterr().out == "app.py is installed with None\n"
    logo = tmp_path / "logo.png"
    monkeypatch.setattr(
        "sys.argv",
        ["dreamland", "install", str(app), "mac", "--icon", str(logo)],
    )
    cli.main()
    assert capsys.readouterr().out == f"app.py is installed with {logo}\n"
    monkeypatch.setattr(
        "sys.argv", ["dreamland", "install", str(app), "iphone"]
    )
    with pytest.raises(SystemExit, match="no iPhone"):
        cli.main()


@pytest.mark.usefixtures("opened")
def test_failed_local_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An error of the app's own is not taken for a problem with the port."""
    app = tmp_path / "pytest_broken.py"
    field = (
        "    data: str = Field(default_factory=lambda: open('/no').read())\n"
    )
    code = LOCAL.replace("(LocalApp):\n", f"(LocalApp):\n{field}")
    app.write_text(f"from pydantic import Field\n{code}")
    monkeypatch.setattr("sys.argv", ["dreamland", "run", str(app)])
    with pytest.raises(FileNotFoundError):
        cli.main()
