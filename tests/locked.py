"""The versions of `uv.lock`, for the uv projects that the tests make."""

import json
import subprocess  # ruff: ignore[suspicious-subprocess-import]
from pathlib import Path

ROOT = Path(__file__).parents[1]


def settings() -> str:
    """Write the settings that hold a uv project to the versions of `uv.lock`.

    Without them, uv takes the newest release that its cache knows of. The
    cache may lack that release's file, and a test downloads nothing.

    Returns
    -------
    str
        The `[tool.uv]` table for the project's `pyproject.toml`.
    """
    done = subprocess.run(
        [  # ruff: ignore[start-process-with-partial-path]
            "uv",
            "export",
            "--quiet",
            "--offline",
            "--locked",
            "--no-default-groups",
            "--no-emit-project",
            "--no-hashes",
            "--no-header",
            "--no-annotate",
        ],
        cwd=ROOT,
        check=True,
        # uv's errors go on to pytest, which shows them.
        stdout=subprocess.PIPE,
        text=True,
    )
    # TOML writes a list of strings as JSON does.
    versions = json.dumps(done.stdout.splitlines())
    return f"\n[tool.uv]\nconstraint-dependencies = {versions}\n"
