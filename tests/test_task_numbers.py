"""Tests of the check that compares the numbers in titles with PLAN.md."""

import os
import re
import sys
from pathlib import Path
from runpy import run_path
from subprocess import run  # ruff: ignore[suspicious-subprocess-import]
from typing import TYPE_CHECKING

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

if TYPE_CHECKING:
    from collections.abc import Callable

TOOL = Path(__file__).parents[1] / "tools" / "task_numbers.py"
PLAN = """# Plan

- done: 3 since 2026-01-01, closed G0T1 to
  G0T2 and G0T4, of them dropped G0T1

- G0T7 keep long names inside their cards
  - status: approved
  - check: `pytest tests/test_long_text.py`
  - note: the size is wrong
- G0T8 paint with the new brush
  - status: approved, waiting
  - cost: about 2 hours, a guess
  - note: this does not make a file or lines
"""
OLD = """# Plan

- G0T2 sort the videos by length
  - status: done
"""


def git(folder: Path, *command: str) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    author = ("-c", "user.name=a", "-c", "user.email=a@b.c")
    return run(  # ruff: ignore[subprocess-without-shell-equals-true]
        ["git", *author, *command],  # ruff: ignore[start-process-with-partial-path]
        cwd=folder,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def commit(folder: Path, title: str) -> str:
    git(
        folder, "commit", "--quiet", "--allow-empty", "--no-verify", "-m", title
    )
    return git(folder, "rev-parse", "HEAD")


@pytest.fixture
def code(tmp_path: Path) -> Path:
    # Make a repository whose PLAN.md is a link into a second one.
    notes, code = tmp_path / "notes", tmp_path / "code"
    for folder in (notes, code):
        folder.mkdir()
        git(folder, "init", "--quiet", "--initial-branch=main")
    for text in (OLD, PLAN):
        (notes / "PLAN.md").write_text(text, encoding="utf-8")
        git(notes, "add", "PLAN.md")
        commit(notes, "plan")
    (code / "PLAN.md").symlink_to("../notes/PLAN.md")
    commit(code, "start")
    return code


def check(folder: Path, start: str = "", end: str = "") -> tuple[int, str]:
    # Run the check as pre-commit does, for its exit code and its text.
    names = {"PRE_COMMIT_FROM_REF": start, "PRE_COMMIT_TO_REF": end}
    env = {k: v for k, v in os.environ.items() if k not in names}
    # git sets this for a hook in a worktree.
    env["GIT_DIR"] = git(folder, "rev-parse", "--absolute-git-dir")
    done = run(  # ruff: ignore[subprocess-without-shell-equals-true]
        [sys.executable, TOOL],
        cwd=folder,
        env=env | {k: v for k, v in names.items() if v},
        check=False,
        capture_output=True,
        text=True,
    )
    return done.returncode, done.stdout + done.stderr


@pytest.mark.parametrize(
    ("title", "stops", "reason"),
    [
        ("🐛(cards): cut a long name (G0T7)", False, "keep long names"),
        ("fix the brushes and the cards (G0T7, G0T8)", False, "new brush"),
        ("wait for the eraser (G0T7)", True, "no word with the task: keep"),
        ("paint with a brush (G0T7, G0T8)", True, "G0T7: the title shares"),
        ("cut a long name (G0T9)", True, "G0T9: PLAN.md has no such task"),
        ("sort by length (G0T2)", False, "G0T2: sort the videos by length"),
        ("cut a long name (G0T2)", True, "no word with the task: sort"),
        ("this map makes lines (G0T8)", True, "no word with the task: paint"),
        (
            "say more about map waits (G0T8)",
            True,
            "no word with the task: paint",
        ),
        ("add more tests (G0T8)", False, "G0T8: paint with the new brush"),
        ("sizes (G0T7)", False, "keep long names"),
        ("draw a map (G0T4)", False, "G0T4: (PLAN.md has only its number"),
    ],
)
def test_numbers(code: Path, title: str, reason: str, *, stops: bool) -> None:
    """A push stops at a number that is unknown or of another task."""
    start = git(code, "rev-parse", "HEAD")
    end = commit(code, title)
    status, text = check(code, start, end)
    assert status == int(stops)
    assert reason in text
    assert ("SKIP=task-numbers" in text) == stops


@pytest.mark.parametrize("title", ["tidy", "fix it (website G0T9)", "see G0T9"])
def test_no_number(code: Path, title: str) -> None:
    """A title without a number of this project is left alone."""
    assert check(code, git(code, "rev-parse", "HEAD"), commit(code, title)) == (
        0,
        "",
    )


def test_only_new_commits(code: Path) -> None:
    """A wrong number that a remote already has does not stop a push."""
    first = git(code, "rev-parse", "HEAD")
    old = commit(code, "wait (G0T9)")
    end = commit(code, "cut a long name (G0T7)")
    assert check(code, first, end)[0] == 1
    git(code, "update-ref", "refs/remotes/origin/main", old)
    assert check(code, first, end)[0] == 0


def test_first_push(code: Path) -> None:
    """When pre-commit names no commits, the check reads the branch."""
    commit(code, "wait (G0T9)")
    assert check(code)[0] == 1


def test_worktree(code: Path) -> None:
    """A worktree has no PLAN.md of its own, so the main folder's counts."""
    git(code, "worktree", "add", "--quiet", "-b", "side", "../side")
    commit(code.parent / "side", "wait (G0T9)")
    assert check(code.parent / "side")[0] == 1


def test_no_plan(code: Path) -> None:
    """A clone without PLAN.md can push, but a broken link stops it."""
    commit(code, "wait (G0T9)")
    (code / "PLAN.md").unlink()
    status, text = check(code)
    assert status == 0
    assert "no PLAN.md" in text
    (code / "PLAN.md").symlink_to("gone")
    status, text = check(code)
    assert status == 1
    assert "FileNotFoundError" in text


@given(st.integers(1, 200), st.integers(0, 50), st.integers(1, 200))
def test_closed(first: int, more: int, single: int) -> None:
    """A range of closed tasks holds each number from its start to its end."""
    closed: Callable[[str], set[str]] = run_path(str(TOOL))["closed"]
    plan = f"closed G0T{first} to\n  G0T{first + more}, G3S1 and G2T{single}\n"
    found = closed(plan)
    assert found == {
        *(f"G0T{n}" for n in range(first, first + more + 1)),
        f"G2T{single}",
    }


@given(st.text())
@example("- G0T1 a task\n  - status: done\n")
def test_tasks_in_boundary(plan: str) -> None:
    """Any text gives the tasks that it holds, and no error."""
    tasks_in: Callable[[str], dict[str, str]] = run_path(str(TOOL))["tasks_in"]
    assert all(re.fullmatch(r"G\d+T\d+", task) for task in tasks_in(plan))
