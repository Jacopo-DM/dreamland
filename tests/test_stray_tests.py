"""Tests of the warning about test files that are not in git."""

import os
import sys
from io import StringIO
from pathlib import Path
from subprocess import run  # ruff: ignore[suspicious-subprocess-import]

import pytest
from conftest import pytest_terminal_summary
from stray_tests import stray_tests

pytestmark = pytest.mark.usefixtures("plain_environment")

WARNING = (
    "\nWarning: these test files are not in git. Add them, or delete them if"
    " they were left behind:\n"
)


def git(folder: Path, *command: str) -> None:
    run(  # ruff: ignore[subprocess-without-shell-equals-true]
        ["git", *command],  # ruff: ignore[start-process-with-partial-path]
        cwd=folder,
        check=True,
        capture_output=True,
    )


@pytest.fixture
def plain_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    # git sets GIT_DIR for a hook, and these tests would then change the real
    # repository.
    for name in list(os.environ):
        if name.startswith("GIT_") or name == "PYTEST_ADDOPTS":
            monkeypatch.delenv(name)
    monkeypatch.setenv("LC_ALL", "C.UTF-8")


@pytest.fixture
def repository(tmp_path: Path) -> Path:
    # Make a repository with one test that git knows.
    (tmp_path / "tests" / "deep").mkdir(parents=True)
    git(tmp_path, "init", "--quiet")
    add(tmp_path, "tests/test_known.py")
    git(tmp_path, "add", "tests/test_known.py")
    return tmp_path


def add(folder: Path, name: str) -> None:
    (folder / name).write_text("def test_it(): pass\n", encoding="utf-8")


def test_no_stray(repository: Path) -> None:
    """A helper, and a test that is only staged, give no warning."""
    add(repository, "tests/helper.py")
    add(repository, "test_outside.py")
    assert not stray_tests(repository)


def test_stray(repository: Path) -> None:
    """The warning names each file, in a folder and ignored by git too."""
    (repository / ".gitignore").write_text("*_probe.py\n", encoding="utf-8")
    add(repository, "tests/test_probe.py")
    add(repository, "tests/deep/test_å b.py")
    add(repository, "tests/deep/slow_test.py")
    assert stray_tests(repository) == (
        f"{WARNING}"
        "  tests/deep/slow_test.py\n"
        "  tests/deep/test_å b.py\n"
        "  tests/test_probe.py\n"
    )


def test_no_repository(tmp_path: Path) -> None:
    """Outside a repository, the text gives git's reason."""
    text = stray_tests(tmp_path)
    assert text.startswith(
        "\nWarning: nobody checked for forgotten tests: fatal: not a git"
    )


def test_no_git(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """On a machine without git, the text says so."""
    monkeypatch.setenv("PATH", str(tmp_path))
    text = stray_tests(tmp_path)
    assert text.startswith("\nWarning: nobody checked for forgotten tests: ")
    assert text.endswith("No such file or directory: 'git'\n")


def test_summary(
    pytestconfig: pytest.Config,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The warning is written before the rest of pytest's summary."""
    # Coverage stops before pytest's own summary, and does not see the pytest
    # that test_run starts, so this calls the hook. Without git there is always
    # a warning.
    monkeypatch.setenv("PATH", str(tmp_path))
    output = StringIO()
    terminal = pytest.TerminalReporter(pytestconfig, output)
    summary = pytest_terminal_summary(terminal, pytestconfig)
    next(summary)
    assert "Warning: nobody checked for forgotten tests: " in output.getvalue()
    assert not list(summary)


@pytest.mark.parametrize("workers", ["0", "1"])
def test_run(repository: Path, workers: str) -> None:
    """A run shows the warning once, above the failures, and goes on."""
    tests = Path(__file__).parent
    setup = (tests / "conftest.py").read_text(encoding="utf-8")
    (repository / "tests" / "conftest.py").write_text(setup, encoding="utf-8")
    add(repository, "tests/test_probe.py")
    warning = f"{WARNING}  tests/test_probe.py\n"

    def start() -> tuple[int, str]:
        done = run(  # ruff: ignore[subprocess-without-shell-equals-true]
            [sys.executable, "-m", "pytest", "-q", "-n", workers],
            cwd=repository,
            env={**os.environ, "PYTHONPATH": str(tests)},
            check=False,
            capture_output=True,
            text=True,
        )
        return done.returncode, done.stdout

    code, text = start()
    assert (code, text.count(warning)) == (0, 1), text
    assert "2 passed" in text

    (repository / "tests" / "test_probe.py").write_text(
        "def test_it(): assert 0\n", encoding="utf-8"
    )
    code, text = start()
    assert (code, text.count(warning)) == (1, 1), text
    assert text.index(warning) < text.index("= FAILURES =")
    assert "1 failed, 1 passed" in text
