"""Helpers for an app's own tests, if its Python runs on the computer."""

import inspect
from collections.abc import Generator
from contextlib import contextmanager
from functools import partial
from pathlib import Path
from queue import SimpleQueue
from tempfile import TemporaryDirectory
from threading import Thread

from dreamland import bundle, local, server
from dreamland.app import LocalApp, host_of

# How often the server looks whether it must stop, in seconds. The default of
# 0.5 would add that much to every test.
_POLL = 0.01


@contextmanager
def serving(
    app: LocalApp, *, data: Path | None = None, file: Path | None = None
) -> Generator[str]:
    """Serve an app on this computer until the block ends, for a test.

    Parameters
    ----------
    app : LocalApp
        The app, already made, so that a test can give it what it needs.
    data : Path | None
        The file that keeps the app's data, or None for one in a temporary
        folder, which is gone after the block. Name a file if the app
        still changes after the block, because a later save would make
        that folder again.
    file : Path | None
        The Python file whose folder of files and whose icon the page gets
        (see `bundle.build`), or None for the file that defines the app's
        class. Name it for a class that no file defines.

    Yields
    ------
    str
        The address of the page, such as `http://localhost:51234`, which a
        browser of the test can open.
    """
    if file is None:
        file = Path(inspect.getfile(type(app)))
    with TemporaryDirectory() as name:
        page = Path(name) / "page"
        page.mkdir()
        bundle.build(file, None, page)
        begin = partial(
            local.LocalSession, app, data or Path(name) / "data.json"
        )
        with server.for_app(begin, page, 0) as web:
            thread = Thread(target=web.serve_forever, args=(_POLL,))
            thread.start()
            try:
                yield f"http://localhost:{web.server_port}"
            finally:
                web.shutdown()
                thread.join()


def start(app: LocalApp) -> SimpleQueue[str]:
    """Start an app's work in the background without a page, for a test.

    dreamland holds that work back until it shows the app, and this stands in
    for that moment. It starts the work of `in_background` and the rounds of
    `every`. Nothing stops the rounds, so they go on until the tests end.

    Parameters
    ----------
    app : LocalApp
        The app, already made.

    Returns
    -------
    SimpleQueue[str]
        Gets the text of each error of that work, as the page would show it.
        `get(timeout=10)` waits for the next one.
        It gets them only until the app is served, because the page shows
        them from then on.
    """
    errors: SimpleQueue[str] = SimpleQueue()
    host_of(app).attach(lambda: None, errors.put)
    return errors
