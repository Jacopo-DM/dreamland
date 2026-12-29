"""Warn about the test files that git does not know."""

from pathlib import Path
from subprocess import run  # ruff: ignore[suspicious-subprocess-import]

# The names that pytest collects.
TESTS = (":(glob)tests/**/test_*.py", ":(glob)tests/**/*_test.py")


def stray_tests(folder: Path) -> str:
    """Name the test files of a repository that nobody has added to git.

    A forgotten test file runs with the others, so it can fail the tests of
    everybody who works in the folder.

    Parameters
    ----------
    folder : Path
        The root of the repository.

    Returns
    -------
    str
        The warning, which ends with a line break, or an empty text.
    """
    # Without --exclude-standard, git also names the files that it ignores,
    # which pytest runs too.
    git = run(  # ruff: ignore[subprocess-without-shell-equals-true]
        ["git", "ls-files", "--others", "-z", "--", *TESTS],  # ruff: ignore[start-process-with-partial-path]
        cwd=folder,
        check=False,
        capture_output=True,
        text=True,
    )
    if git.returncode:
        # The tests also run from a copy without git, so this stops nothing.
        reason = git.stderr.strip()
        return f"\nWarning: nobody checked for forgotten tests: {reason}\n"
    names = [name for name in git.stdout.split("\0") if name]
    if not names:
        return ""
    lines = "".join(f"  {name}\n" for name in names)
    return (
        "\nWarning: these test files are not in git. Add them, or delete"
        f" them if they were left behind:\n{lines}"
    )
