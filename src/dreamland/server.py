"""The web servers behind a page. Only this computer can reach them."""

import errno
from collections.abc import Callable
from contextlib import suppress
from email.message import Message
from functools import partial
from http import HTTPStatus
from http.server import (
    HTTPServer,
    SimpleHTTPRequestHandler,
    ThreadingHTTPServer,
)
from pathlib import Path
from socket import AF_INET6, socket
from socketserver import BaseServer, ThreadingMixIn
from threading import Thread
from typing import override
from urllib.parse import unquote, urlsplit

from pydantic import ValidationError

from dreamland.local import LocalEvent, LocalSession
from dreamland.model import KnownError
from dreamland.session import CallError, DataError

ADDRESS = "127.0.0.1"
# The other address that `localhost` can mean. Browsers try it first.
ADDRESS_6 = "::1"
# How many free ports to try, as one may be free only at the first address.
TRIES = 10
# How many connections may wait until the server takes them. macOS resets
# one that comes when the queue is full, and the page then lacks a file.
# Python's default is 5, and a page asks for more at once.
QUEUE = 128
# How often, in seconds, a live stream checks that its tab is still there.
BEAT = 1.0
# Where the files of an app are.
FILES = "/files/"
# Where the bytes are that a page holds only the key of.
HELD = "/held/"


class PortError(KnownError):
    """A server cannot use its port."""


type _Handler = Callable[[socket, tuple[str, int], BaseServer], _FileHandler]


class _FileHandler(SimpleHTTPRequestHandler):
    """Serves files, and makes the browser ask whether each has changed."""

    @override
    def parse_request(self) -> bool:
        if not super().parse_request():
            return False
        if _is_foreign(self.headers):
            self.send_error(HTTPStatus.FORBIDDEN)
            return False
        return True

    @override
    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Content-Security-Policy", "frame-ancestors 'self'")
        super().end_headers()

    @override
    def log_message(self, format: str, *args: object) -> None:
        pass


class _AppHandler(_FileHandler):
    """Serves an app's files, and connects its page to its Python."""

    def __init__(
        self,
        app: LocalSession | DataError,
        request: socket,
        address: tuple[str, int],
        server: BaseServer,
        *,
        directory: str,
    ) -> None:
        # First, because the base class already handles the request.
        self._app = app
        super().__init__(request, address, server, directory=directory)

    @override
    def translate_path(self, path: str) -> str:
        address = unquote(urlsplit(path).path)
        if isinstance(self._app, LocalSession) and address.startswith(FILES):
            file = self._app.files.get(address.removeprefix(FILES))
            # The base class would list what a folder holds.
            if file is not None and not file.is_dir():
                return str(file)
        return super().translate_path(path)

    # http.server sets the names.
    @override
    def do_GET(self) -> None:
        if self.path.startswith(HELD) and isinstance(self._app, LocalSession):
            self._give(self._app, self.path.removeprefix(HELD))
        elif self.path != "/pages":
            super().do_GET()
        elif isinstance(self._app, DataError):
            self._write(HTTPStatus.INTERNAL_SERVER_ERROR, str(self._app))
        else:
            # Until the tab closes.
            with suppress(ConnectionError), self._app.tab():
                self._stream(self._app)

    def do_POST(self) -> None:
        length = self.headers["Content-Length"] or ""
        if not (length.isascii() and length.isdigit()):
            self.send_error(HTTPStatus.LENGTH_REQUIRED)
            return
        body = self.rfile.read(int(length))
        if isinstance(self._app, DataError):
            # The page shows the text of this status as an error.
            self._write(HTTPStatus.INTERNAL_SERVER_ERROR, str(self._app))
            return
        reply = _answer(self._app, self.path, body)
        if isinstance(reply, HTTPStatus):
            self.send_error(reply)
            return
        self._write(HTTPStatus.OK, reply)

    def _give(self, app: LocalSession, key: str) -> None:
        try:
            content = app.held(key)
        except KeyError:
            # The page has changed since.
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        self._send(HTTPStatus.OK, "application/octet-stream", content)

    def _stream(self, app: LocalSession) -> None:
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        number = 0
        while True:
            newer = app.newer(number, BEAT)
            if newer is None:
                # A comment, which the page ignores.
                self.wfile.write(b":\n\n")
            else:
                number = newer.number
                self.wfile.write(f"data: {newer.reply}\n\n".encode())

    def _write(self, status: HTTPStatus, text: str) -> None:
        self._send(status, "text/plain; charset=utf-8", text.encode())

    def _send(self, status: HTTPStatus, kind: str, content: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(content)))
        # Or the browser may keep the user's pictures on the disk.
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(content)


class _Server6(ThreadingMixIn, HTTPServer):
    address_family = AF_INET6
    daemon_threads = True
    request_queue_size = QUEUE


class _Server(ThreadingHTTPServer):
    """Listens at both addresses that `localhost` can mean.

    At an address left free, another program could pose as the app.
    """

    request_queue_size = QUEUE

    def __init__(self, port: int, handler: _Handler) -> None:
        # First, because the base class closes the server if it fails.
        self._other: _Server6 | None = None
        super().__init__((ADDRESS, port), handler)
        try:
            self._other = _Server6((ADDRESS_6, self.server_port), handler)
        except OSError as error:
            # Without IPv6, no other program can listen there either.
            if error.errno not in {errno.EADDRNOTAVAIL, errno.EAFNOSUPPORT}:
                self.server_close()
                raise

    def use(self, handler: _Handler) -> None:
        self.RequestHandlerClass = handler
        if self._other is not None:
            self._other.RequestHandlerClass = handler

    @override
    def serve_forever(self, poll_interval: float = 0.5) -> None:
        other = self._other
        if other is None:
            super().serve_forever(poll_interval)
            return
        thread = Thread(
            target=other.serve_forever, args=(poll_interval,), daemon=True
        )
        thread.start()
        try:
            super().serve_forever(poll_interval)
        finally:
            other.shutdown()

    @override
    def shutdown(self) -> None:
        super().shutdown()
        # It must have ended before server_close, which may come next.
        if self._other is not None:
            self._other.shutdown()

    @override
    def server_close(self) -> None:
        super().server_close()
        if self._other is not None:
            self._other.server_close()


def for_files(folder: Path, port: int) -> ThreadingHTTPServer:
    """Make a server for an app whose Python runs in the page.

    Parameters
    ----------
    folder : Path
        The folder to serve.
    port : int
        The port, or 0 for any free one.

    Returns
    -------
    ThreadingHTTPServer
        The server, not started yet.
    """
    return _bind(folder, port)


def for_app(
    start: Callable[[], LocalSession | DataError],
    folder: Path,
    port: int,
) -> ThreadingHTTPServer:
    """Make a server for an app whose Python runs on the computer.

    Parameters
    ----------
    start : Callable[[], LocalSession | DataError]
        Starts the app, once its port is known to be free. It returns the
        running app, or why it cannot run, which the page shows.
    folder : Path
        The folder with the files of its page.
    port : int
        The port, or 0 for any free one.

    Returns
    -------
    ThreadingHTTPServer
        The server, not started yet.
    """
    web = _bind(folder, port)
    try:
        app = start()
    except BaseException:
        web.server_close()
        raise
    if isinstance(app, LocalSession):
        app.folder = folder / FILES.strip("/")
    web.use(partial(_AppHandler, app, directory=str(folder)))
    return web


def _bind(folder: Path, port: int) -> _Server:
    handler = partial(_FileHandler, directory=str(folder))
    tries = TRIES if port == 0 else 1
    while True:
        tries -= 1
        try:
            return _Server(port, handler)
        except OSError as error:
            if tries == 0:
                message = f"Cannot use port {port}: {error.strerror}"
                raise PortError(message) from error


def _is_foreign(headers: Message) -> bool:
    # The app can do all that the user can, so no other website may use it.
    # The user's browser sends what that website asks for.
    host = headers["Host"] or ""
    # A website's own name can be made to lead to this computer.
    if host.partition(":")[0] not in {"localhost", ADDRESS}:
        return True
    if headers["Origin"] not in {None, f"http://{host}"}:
        return True
    # A script or an image has no Origin. A link may lead here.
    return (
        headers["Sec-Fetch-Site"] in {"cross-site", "same-site"}
        and headers["Sec-Fetch-Mode"] != "navigate"
    )


def _answer(app: LocalSession, path: str, body: bytes) -> str | HTTPStatus:
    if path == "/reply":
        return app.reply()
    if path != "/send":
        return HTTPStatus.NOT_FOUND
    # JSON has no line breaks, so the bytes of a picked file come after one.
    head, _, content = body.partition(b"\n")
    try:
        # The app's own code can raise this error too, so not in app.send.
        event = LocalEvent.model_validate_json(head)
    except ValidationError:
        return HTTPStatus.BAD_REQUEST
    try:
        return app.send(event.model_dump_json(), content)
    except CallError:
        return HTTPStatus.BAD_REQUEST
