"""Measure how much code a person must read to change one thing.

Run it with: uv run python tools/measure.py

It needs jscpd, which finds copied code. It leaves out the tests, the built
files and the scripts that are copies of a Python template.
"""

import ast
import re
import shutil
import subprocess  # ruff: ignore[suspicious-subprocess-import]
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from pydantic import BaseModel, ConfigDict
from rich.console import Console
from rich.traceback import install

install(show_locals=False)
console = Console(highlight=False, soft_wrap=True)
print = console.print  # ruff: ignore[builtin-variable-shadowing]

ROOT = Path(__file__).parents[1]
FOLDERS = ("src", "web/src", "examples", "tools")
KINDS = ("py", "ts", "tsx", "js", "css", "swift")
LEFT_OUT = (
    "src/dreamland/web/dreamland.css",
    "src/dreamland/web/dreamland.js",
    "tools/compress_images.py",
    "tools/run_notebooks.py",
)
MOST_LINES = 400
MOST_IMPORTS = 5


class _Jscpd(BaseModel):
    """Part of jscpd's report, which has more fields than are read here."""

    model_config = ConfigDict(frozen=True, extra="ignore")


class Total(_Jscpd):
    """What jscpd counted in all files."""

    clones: int
    percentage: float


class Statistics(_Jscpd):
    """The counts in jscpd's report."""

    total: Total


class Report(_Jscpd):
    """The part of jscpd's report that is used here."""

    statistics: Statistics


def main() -> None:
    """Print the numbers."""
    patterns = [f"{folder}/*.{kind}" for folder in FOLDERS for kind in KINDS]
    # Also the files that are not in git yet, and not those that are gone.
    which = ["--cached", "--others", "--exclude-standard"]
    listed = _run(["git", "ls-files", *which, *patterns]).splitlines()
    kept = [ROOT / name for name in listed if name not in LEFT_OUT]
    files = [file for file in kept if file.exists()]
    sizes = {
        file: len(file.read_text(encoding="utf-8").splitlines())
        for file in files
    }
    uses = {file: len(_imports(file)) for file in files}
    print(f"files: {len(files)}")
    print(f"lines: {sum(sizes.values())}")
    _show(f"files over {MOST_LINES} lines", sizes, MOST_LINES)
    _show(f"files that import more than {MOST_IMPORTS}", uses, MOST_IMPORTS)
    print(f"most imports in one file: {max(uses.values())}")
    copied = _copied(files)
    print(f"copied passages: {copied.clones}")
    print(f"copied lines: {copied.percentage:.2f}%")


def _show(title: str, numbers: dict[Path, int], limit: int) -> None:
    over = {file: number for file, number in numbers.items() if number > limit}
    print(f"{title}: {len(over)}")
    for file in sorted(over, key=lambda each: -over[each]):
        print(f"    {over[file]:>5}  {file.relative_to(ROOT)}")


# Which other files of dreamland a file imports. What an entry point imports
# from its own folder does not count.
def _imports(file: Path) -> set[str]:
    text = file.read_text(encoding="utf-8")
    if file.suffix in {".ts", ".tsx"}:
        return set(re.findall(r'(?:from|import) "(\.{1,2}/[^"]+)"', text))
    if file.suffix != ".py":
        return set()
    package = ROOT / "src/dreamland"
    modules = {each.stem for each in package.glob("*.py")}
    modules |= {each.parent.name for each in package.glob("*/__init__.py")}
    names: set[str] = set()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            for alias in node.names:
                # `from dreamland import App` does not name a file.
                if node.module == "dreamland" and alias.name in modules:
                    names.add(f"dreamland.{alias.name}")
                else:
                    names.add(node.module)
    used = {name for name in names if name.split(".")[0] == "dreamland"}
    if file.name != "__init__.py":
        return used
    own = ".".join(file.parent.relative_to(ROOT / "src").parts)
    return {name for name in used if not f"{name}.".startswith(f"{own}.")}


def _copied(files: list[Path]) -> Total:
    with TemporaryDirectory() as folder:
        _run([
            *("jscpd", "--min-lines", "8", "--min-tokens", "70"),
            *("--reporters", "json", "--silent", "--output", folder),
            *(str(file) for file in files),
        ])
        report = (Path(folder) / "jscpd-report.json").read_text()
    return Report.model_validate_json(report).statistics.total


def _run(command: list[str]) -> str:
    if shutil.which(command[0]) is None:
        sys.exit(f"measure: {command[0]} is not installed")
    done = subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]
        command, cwd=ROOT, check=True, stdout=subprocess.PIPE, text=True
    )
    return done.stdout


if __name__ == "__main__":
    main()
