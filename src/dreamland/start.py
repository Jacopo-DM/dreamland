"""Start an app, from a project's own code or with the command."""

import fcntl
import http.client
import inspect
import sys
import tempfile
import webbrowser
from collections.abc import Iterable
from contextlib import suppress
from functools import partial
from http import HTTPStatus
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Event, Thread

from dreamland import bundle, local, server
from dreamland.app import LocalApp
from dreamland.session import AppError

# How long, in seconds, the program at the port may take to say what it is.
PATIENCE = 5
# The file of the page that says which app it belongs to.
NAME = "app"


def serve(
    app: type[LocalApp],
    *,
    port: int,
    data: Path,
    browser: bool = True,
    until: Event | None = None,
) -> None:
    """Open an app in the browser, and run it until Control+C.

    If the app already runs at this port with this file, only open it, and
    leave its end to the program that started it. If another program uses the
    port, stop.

    Parameters
    ----------
    app : type[LocalApp]
        The app's class.
    port : int
        The port, as in `http://localhost:8061`.
    data : Path
        The file that keeps the app's data. It need not exist yet.
    browser : bool
        Whether to open the app in the browser.
    until : Event | None
        Ends the app once it is set, as Control+C does.

    Raises
    ------
    PortError
        If another program uses the port.
    """
    file = Path(inspect.getfile(app)).resolve()
    data = data.resolve()
    name = _name(app, data)
    with tempfile.TemporaryDirectory() as folder:
        bundle.build(file, None, Path(folder))
        (Path(folder) / NAME).write_text(name, encoding="utf-8")
        begin = partial(local.start, app, data)
        try:
            web = server.for_app(begin, Path(folder), port)
        except server.PortError:
            if _running(port) != name:
                raise
            _open(port, "already runs", browser=browser)
            return
        run(web, browser=browser, until=until)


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
    data.parent.mkdir(parents=True, exist_ok=True)
    ports = list(ports)
    found = find(app, ports, data)
    # The lock ends with this program, also if it crashes.
    with data.with_name("lock").open("w") as lock:
        if found is None:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as error:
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
    web.shutdown()


def _open(port: int, note: str, *, browser: bool) -> None:
    url = f"http://localhost:{port}"
    sys.stdout.write(f"{url} ({note})\n")
    sys.stdout.flush()
    if browser:
        webbrowser.open(url)


def _name(app: type[LocalApp], data: Path) -> str:
    file = Path(inspect.getfile(app)).resolve()
    return f"{file} {app.__qualname__} {data}"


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
