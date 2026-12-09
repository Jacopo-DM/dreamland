"""Run the Python of an installed Mac app, which `Shell.swift` starts."""

import os
import signal
import sys
import tempfile
import time
from functools import partial
from pathlib import Path
from threading import Thread

from pydantic import FilePath

from dreamland import bundle, local, server, start
from dreamland.model import Model

# The folders of Homebrew's programs. An app without a terminal lacks them.
HOMEBREW = ("/opt/homebrew/bin", "/usr/local/bin")
# How often, in seconds, to look whether the window's program still runs.
PAUSE = 0.5


class Arguments(Model):
    """What the Swift program asks for."""

    file: FilePath
    data: Path


def main() -> None:
    """Serve the app's page until the program that started this one ends.

    Write the page's port to standard output, and close it.
    """
    _, file, data = sys.argv
    arguments = Arguments.model_validate({"file": file, "data": data})
    os.environ["PATH"] = os.pathsep.join((*HOMEBREW, os.environ["PATH"]))
    # So that the programs that the app starts can be stopped with it.
    os.setpgrp()
    # From here on, what the app prints goes to the log.
    answer = os.dup(1)
    os.dup2(2, 1)
    app = local.load(arguments.file)
    # So that the app is not replaced while it runs (install.py).
    with start.hold(arguments.data), tempfile.TemporaryDirectory() as folder:
        bundle.build(arguments.file, None, Path(folder))
        begin = partial(local.start, app, arguments.data)
        with server.for_app(begin, Path(folder), 0) as web:
            Thread(target=web.serve_forever, daemon=True).start()
            os.write(answer, str(web.server_port).encode())
            os.close(answer)
            # It gets a new parent when its own has ended, also after a crash.
            while os.getppid() != 1:
                time.sleep(PAUSE)
            web.shutdown()
    os.killpg(0, signal.SIGTERM)
