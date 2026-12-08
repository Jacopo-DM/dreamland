"""Test the to-do app as an iPhone app, in the simulator.

Run it with: uv run python tools/simulator/test.py SIMULATOR RESULT, where
SIMULATOR is a name that `xcrun simctl list devices` prints and RESULT is a new
folder, ending in .xcresult, for Xcode's report.
"""

import argparse
import json
import shutil
import subprocess  # ruff: ignore[suspicious-subprocess-import]
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from pydantic import NewPath, ValidationError

from dreamland import install, pyodide
from dreamland.model import Model

HERE = Path(__file__).parent
# The identifier that `install.prepare` makes from the name of the file below.
APP = "area51.dreamland.simulator-todo"
FILES = Path.home() / ".cache" / "dreamland" / f"pyodide-{pyodide.VERSION}"
TESTS = {
    "type": "bundle.ui-testing",
    "platform": "iOS",
    "sources": ["Tests.swift"],
    "dependencies": [{"target": "App"}],
    "settings": {
        "base": {
            "GENERATE_INFOPLIST_FILE": "YES",
            "PRODUCT_BUNDLE_IDENTIFIER": "area51.dreamland.tests",
            "SWIFT_VERSION": "6.0",
        }
    },
}


class Arguments(Model):
    """What the command line asks for."""

    simulator: str
    result: NewPath


def main() -> None:
    """Build the app and run the test."""
    parser = argparse.ArgumentParser()
    parser.add_argument("simulator")
    parser.add_argument("result")
    given = parser.parse_args()
    try:
        arguments = Arguments.model_validate(vars(given))
    except ValidationError:
        parser.error(f"{given.result} must be new, in a folder that exists")
    simulator = arguments.simulator
    with TemporaryDirectory() as name:
        folder = Path(name)
        # A name of its own, so that it never shares data with the real app.
        app = folder / "simulator_todo.py"
        shutil.copy(HERE.parents[1] / "examples" / "todo.py", app)
        work = folder / "project"
        work.mkdir()
        install.prepare(app, FILES, work)
        shutil.copy(HERE / "Tests.swift", work)
        extra = {
            "include": ["project.json"],
            "targets": {"Tests": TESTS},
            "schemes": {"App": {"test": {"targets": ["Tests"]}}},
        }
        (work / "tests.json").write_text(json.dumps(extra))
        for command in (
            ["xcodegen", "generate", "--quiet", "--spec", "tests.json"],
            ["xcrun", "simctl", "bootstatus", simulator, "-b"],
            # The tasks of an earlier run would still be there.
            ["xcrun", "simctl", "uninstall", simulator, APP],
            [
                *("xcodebuild", "test", "-quiet", "-scheme", "App"),
                *("-project", "Shell.xcodeproj"),
                *("-destination", f"platform=iOS Simulator,name={simulator}"),
                *("-derivedDataPath", "derived"),
                *("-resultBundlePath", str(arguments.result.resolve())),
            ],
        ):
            done = subprocess.run(command, cwd=work, check=False)  # ruff: ignore[subprocess-without-shell-equals-true]
            if done.returncode != 0:
                sys.exit(done.returncode)


if __name__ == "__main__":
    main()
