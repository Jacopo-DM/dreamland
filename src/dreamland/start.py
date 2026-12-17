"""Start an app, from a project's own code or with the command."""

import fcntl
import http.client
import inspect
import sys
import tempfile
import time
import webbrowser
from collections.abc import Callable, Generator, Iterable
from contextlib import ExitStack, contextmanager, suppress
from functools import partial
from http import HTTPStatus
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Event, Thread
from types import FunctionType, MethodType
from typing import TypeIs

from dreamland import bundle, local, server
from dreamland.app import LocalApp
from dreamland.session import AppError, DataError

# How long, in seconds, the program at the port may take to say what it is.
PATIENCE = 5
# How long, in seconds, a server that is to end waits, so that the answer to
# the click that ended it still reaches the page.
LAST_ANSWER = 0.5
# The file of the page that says which app it belongs to.
NAME = "app"


def serve(
    app: type[LocalApp] | Callable[[], LocalApp],
    *,
    port: int,
    data: Path | None = None,
    browser: bool = True,
    until: Event | None = None,
) -> None:
    """Open an app in the browser, and run it until it ends.

    Control+C, `until` and the app's `end_program` end it.

    If the app already runs at this port with this file, only open it, and
    leave its end to the program that started it. If another program uses the
    port, stop.

    Parameters
    ----------
    app : type[LocalApp] | Callable[[], LocalApp]
        The app's class, or a function that makes the app. dreamland calls it
        only once the port is free. Use a function to give the app something
        that is not its data. Define it in the app's own file, because the
        page gets the folder of files that belongs to that file, and give each
        app a function with a name of its own, by which a second start finds
        the app that already runs.
    port : int
        The port, as in `http://localhost:8061`, or 0 for any free one.
    data : Path | None
        The file that keeps the app's data, or None to save nothing. It need
        not exist yet. dreamland makes the app from what the file holds, so
        this needs the app's class.
    browser : bool
        Whether to open the app in the browser.
    until : Event | None
        Ends the app once it is set, as Control+C does. The app's `end_program`
        sets it too.

    Raises
    ------
    PortError
        If another program uses the port.
    TypeError
        If there is a file for the data, but a function makes the app, or if
        `app` is neither a class of an app nor a function.
    """
    end = Event() if until is None else until
    begin: Callable[[], local.LocalSession | DataError]
    if data is None:
        begin = partial(_begin, app)
    elif _is_app(app):
        data = data.resolve()
        begin = partial(local.start, app, data)
    else:
        message = "An app that saves its data needs the app's class"
        raise TypeError(message)
    begin = partial(_ending, begin, end)
    name = _name(app, data)
    with tempfile.TemporaryDirectory() as folder:
        bundle.build(_file(app), None, Path(folder))
        (Path(folder) / NAME).write_text(name, encoding="utf-8")
        try:
            web = server.for_app(begin, Path(folder), port)
        except server.PortError:
            if _running(port) != name:
                raise
            _open(port, "already runs", browser=browser)
            return
        run(web, browser=browser, until=end)


def find(app: type[LocalApp], ports: Iterable[int], data: Path) -> int | None:
    """Find the port at which an app already runs.

    Parameters
    ----------
    app : type[LocalApp]
        The app's class.
    ports : Iterable[int]
        The ports at which it can be.
    data : Path
        The file that keeps the app's data.

    Returns
    -------
    int | None
        The port, or None if the app does not run at any of them.

    Raises
    ------
    PortError
        If another app runs there with the same file.
    """
    data = data.resolve()
    for port in ports:
        name = _running(port)
        if name == _name(app, data):
            return port
        # Each app would overwrite what the other one saves.
        if name is not None and name.endswith(f" {data}"):
            message = f"The app at port {port} uses the same data: {data}"
            raise server.PortError(message)
    return None


def find_app(app_file: Path) -> type[LocalApp] | None:
    """Find the app that a file defines, if its Python runs on the computer.

    Parameters
    ----------
    app_file : Path
        The Python file.

    Returns
    -------
    type[LocalApp] | None
        The app's class, or None if its Python runs in the page.
    """
    try:
        return local.load(app_file)
    except AppError:
        # If the file has no app at all, the page shows that error.
        return None


def open_page(app_file: Path, pyodide: Path, port: int) -> None:
    """Open an app whose Python runs in the page, until Control+C.

    Parameters
    ----------
    app_file : Path
        The Python file that defines the app.
    pyodide : Path
        The folder with Pyodide's files.
    port : int
        The port.
    """
    with tempfile.TemporaryDirectory() as folder:
        bundle.build(app_file, pyodide, Path(folder))
        run(server.for_files(Path(folder), port))


class AlreadyRuns(server.PortError):
    """Another copy of the app runs with the same data."""


@contextmanager
def hold(data: Path) -> Generator[None]:
    """Keep the data of an app to this program, for as long as it runs.

    The folder of the data is made if it is missing, and made readable only
    by the user. The lock beside the data ends with this program, also if it
    crashes.

    Parameters
    ----------
    data : Path
        The file that keeps the app's data.

    Yields
    ------
    None
        While the data is held.

    Raises
    ------
    AlreadyRuns
        If another program holds it.
    """
    data.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    # mkdir leaves the mode of a folder that exists, often 0755.
    data.parent.chmod(0o700)
    with data.with_name("lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            message = f"The app with the data {data} already runs"
            raise AlreadyRuns(message) from error
        yield


def runs(data: Path) -> bool:
    """Say whether a program holds the data of an app, as `hold` does.

    Parameters
    ----------
    data : Path
        The file that keeps the app's data.

    Returns
    -------
    bool
        Whether a program holds it.
    """
    if not data.parent.is_dir():
        return False
    try:
        with hold(data):
            return False
    except AlreadyRuns:
        return True


def open_local(app: type[LocalApp], name: str, ports: Iterable[int]) -> None:
    """Open an app whose Python runs on the computer, until Control+C.

    Its data is in the user's home folder. If the app already runs, only open
    it.

    Parameters
    ----------
    app : type[LocalApp]
        The app's class.
    name : str
        The name of the folder of its data.
    ports : Iterable[int]
        The ports to try, in this order.

    Raises
    ------
    PortError
        If other programs use all ports, or the app runs but does not answer.
    """
    data = Path.home() / ".local/share/dreamland" / name / "data.json"
    ports = list(ports)
    found = find(app, ports, data)
    with ExitStack() as held:
        if found is None:
            try:
                held.enter_context(hold(data))
            except AlreadyRuns as error:
                # It may be suspended, with Control+Z. A second copy would
                # overwrite what it saves.
                message = f"The app already runs but does not answer: {name}"
                raise server.PortError(message) from error
        *others, last = ports if found is None else [found]
        for port in others:
            # Another program uses that port.
            with suppress(server.PortError):
                serve(app, port=port, data=data)
                return
        serve(app, port=last, data=data)


def run(
    web: ThreadingHTTPServer,
    *,
    browser: bool = True,
    until: Event | None = None,
) -> None:
    """Open a server's page in the browser, and serve it until Control+C.

    Parameters
    ----------
    web : ThreadingHTTPServer
        The server.
    browser : bool
        Whether to open its page in the browser.
    until : Event | None
        Ends the server once it is set.
    """
    with web:
        _open(web.server_port, "press Control+C to stop", browser=browser)
        if until is not None:
            Thread(target=_end, args=(web, until), daemon=True).start()
        try:
            web.serve_forever()
        except KeyboardInterrupt:
            sys.stdout.write("\n")


def _end(web: ThreadingHTTPServer, until: Event) -> None:
    until.wait()
    time.sleep(LAST_ANSWER)
    web.shutdown()


def _open(port: int, note: str, *, browser: bool) -> None:
    url = f"http://localhost:{port}"
    sys.stdout.write(f"{url} ({note})\n")
    sys.stdout.flush()
    if browser:
        webbrowser.open(url)


def _begin(make: Callable[[], LocalApp]) -> local.LocalSession:
    return local.LocalSession(make(), None)


def _ending(
    begin: Callable[[], local.LocalSession | DataError], end: Event
) -> local.LocalSession | DataError:
    session = begin()
    if not isinstance(session, DataError):
        session.end_with(end)
    return session


def _name(app: Callable[[], LocalApp], data: Path | None) -> str:
    name = f"{_file(app)} {_source(app).__qualname__}"
    return name if data is None else f"{name} {data}"


def _file(app: Callable[[], LocalApp]) -> Path:
    return Path(inspect.getfile(_source(app))).resolve()


def _source(
    app: Callable[[], LocalApp],
) -> type[LocalApp] | FunctionType | MethodType:
    made = app.func if isinstance(app, partial) else app
    if isinstance(made, FunctionType | MethodType) or _is_app(made):
        return made
    message = f"This is no app's class and no function: {app!r}"
    raise TypeError(message)


def _is_app(app: object) -> TypeIs[type[LocalApp]]:
    return isinstance(app, type) and issubclass(app, LocalApp)


def _running(port: int) -> str | None:
    connection = http.client.HTTPConnection(
        server.ADDRESS, port, timeout=PATIENCE
    )
    try:
        connection.request("GET", f"/{NAME}")
        response = connection.getresponse()
        if response.status != HTTPStatus.OK:
            return None
        # Enough for any name, and an end to what may have none.
        return response.read(10_000).decode(errors="replace")
    except (OSError, http.client.HTTPException):
        # It is no web server.
        return None
    finally:
        connection.close()
