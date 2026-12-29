"""Tests of the built package, installed in an empty folder."""

import signal
import subprocess  # ruff: ignore[suspicious-subprocess-import]
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from threading import Timer

import locked
import pytest

ROOT = Path(__file__).parents[1]
# How many seconds the app of a test may run.
LIMIT = 120
APP = """
from dreamland import LocalApp, Page


class Hello(LocalApp):
    def page(self):
        return Page("Hello")
"""


def _run(*words: str | Path, cwd: Path) -> str:
    done = subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]
        words, cwd=cwd, check=True, capture_output=True, text=True
    )
    return done.stdout


def _uv(*words: str | Path, cwd: Path) -> str:
    # A test downloads nothing.
    return _run("uv", "--quiet", "--offline", *words, cwd=cwd)


@pytest.fixture(scope="module")
def project(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Build the package and install it in a new uv project.

    Returns
    -------
    Path
        The project's folder, which holds only what uv made.
    """
    built = tmp_path_factory.mktemp("built")
    # uv builds the wheel from the source archive, so this tests both.
    _uv("build", "--out-dir", built, cwd=ROOT)
    (wheel,) = built.glob("*.whl")
    folder = tmp_path_factory.mktemp("empty")
    _uv("init", "--bare", "--name", "pytest-empty", cwd=folder)
    with (folder / "pyproject.toml").open("a", encoding="utf-8") as file:
        file.write(locked.settings())
    _uv("add", wheel, cwd=folder)
    return folder


def test_files(project: Path) -> None:
    """The installed copy has every file of the package, outside this repo."""
    code = "import dreamland; print(dreamland.__file__)"
    start = Path(_uv("run", "python", "-c", code, cwd=project).strip())
    assert start.is_relative_to(project / ".venv")
    tracked = _run("git", "ls-files", "src", cwd=ROOT)
    wanted = {Path(line).relative_to("src") for line in tracked.splitlines()}
    assert Path("dreamland/web/dreamland.js") in wanted
    found = {
        path.relative_to(start.parents[1])
        for path in start.parent.rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    }
    assert found == wanted


def test_command(project: Path) -> None:
    """The command is installed, and prints the colours."""
    colours = _uv("run", "dreamland", "colours", cwd=project)
    assert colours.startswith(":root {\n    --dreamland-page-light: #")


@pytest.fixture
def heeds_control_c() -> Iterator[None]:
    """Let a program that the test starts end at Control+C.

    A shell script makes a job that it starts with `&` ignore Control+C, and
    each program that the job starts then ignores it too. If this process has a
    handler for the signal, a program that it starts does not ignore it.
    """
    before = signal.signal(signal.SIGINT, signal.default_int_handler)
    yield
    signal.signal(signal.SIGINT, before)


@pytest.mark.usefixtures("heeds_control_c")
def test_app(project: Path, tmp_path: Path) -> None:
    """An app starts from the installed copy, and serves its page."""
    (project / "pytest_hello.py").write_text(APP)
    # A home of its own for the app's data, and a browser that opens nothing.
    env = {"HOME": str(tmp_path), "BROWSER": "/usr/bin/true", "PATH": ""}
    with subprocess.Popen(  # ruff: ignore[subprocess-without-shell-equals-true]
        [project / ".venv/bin/dreamland", "run", "pytest_hello.py"],
        cwd=project,
        env=env,
        stdout=subprocess.PIPE,
        text=True,
    ) as app:
        # Without it, an app that hangs would keep the test waiting for ever.
        limit = Timer(LIMIT, app.kill)
        limit.daemon = True
        limit.start()
        assert app.stdout is not None
        url, note = app.stdout.readline().split(maxsplit=1)
        try:
            assert note == "(press Control+C to stop)\n"
            with urllib.request.urlopen(url) as page:  # ruff: ignore[suspicious-url-open-usage]
                assert b'src="dreamland.js"' in page.read()
            with urllib.request.urlopen(f"{url}/dreamland.js") as script:  # ruff: ignore[suspicious-url-open-usage]
                assert script.read()
        finally:
            app.send_signal(signal.SIGINT)
            # While its output is still open, as the app writes a last line.
            app.wait()
    limit.cancel()
    assert app.returncode == 0
