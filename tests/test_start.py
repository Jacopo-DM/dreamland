"""Tests of starting an app from a project's own code or a command."""

import errno
import http.client
import socket
import subprocess  # ruff: ignore[suspicious-subprocess-import]
import sys
import time
from collections.abc import Callable, Generator
from contextlib import ExitStack, contextmanager
from functools import partial
from http import HTTPStatus
from http.server import ThreadingHTTPServer
from itertools import repeat
from pathlib import Path
from queue import Queue
from threading import Event, Thread
from typing import override

import pytest
from browsers import POLL

import dreamland
from dreamland import (
    LocalApp,
    Page,
    Text,
    bundle,
    cli,
    local,
    server,
    session,
    start,
)

APP = """
from dreamland import LocalApp, Page


class Hello(LocalApp):
    def model_post_init(self, context: object) -> None:
        STARTS.append(self)

    def page(self) -> Page:
        return Page("Hello")


STARTS: list[Hello] = []
"""


class Greeting(LocalApp):
    """An app that gets something which is not its data."""

    count: int = 0
    _name: str = ""

    @classmethod
    def to(cls, name: str) -> "Greeting":
        app = cls()
        app._name = name
        return app

    @override
    def page(self) -> Page:
        return Page("Greeting", Text(f"Hello {self._name}"))


def greet_ann() -> Greeting:
    return Greeting.to("Ann")


type Starter = Callable[[], None]


class Browser:
    """Takes the place of the web browser."""

    def __init__(self) -> None:
        self.urls: list[str] = []
        self.opened = Event()

    def open(self, url: str) -> None:
        self.urls.append(url)
        self.opened.set()


@pytest.fixture
def browser(monkeypatch: pytest.MonkeyPatch) -> Browser:
    browser = Browser()
    monkeypatch.setattr("webbrowser.open", browser.open)
    return browser


@pytest.fixture
def port(tmp_path: Path) -> int:
    # An app also listens at ::1, where another program may have a port that
    # is free at 127.0.0.1. This finds one that is free at both.
    with server.for_files(tmp_path, 0) as free:
        return free.server_port


def find(name: str) -> type[LocalApp]:
    app = session.find(name)
    assert issubclass(app, LocalApp)
    return app


@pytest.fixture(params=["code", "command"])
def starter(
    request: pytest.FixtureRequest,
    port: int,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Starter:
    """Start the app from code, or with `dreamland run`.

    Returns
    -------
    Starter
        Starts the app and waits until it ends.
    """
    file = tmp_path / "pytest_greet.py"
    file.write_text(APP)
    monkeypatch.setattr("sys.path", sys.path.copy())
    monkeypatch.syspath_prepend(tmp_path)
    monkeypatch.delitem(sys.modules, "pytest_greet", raising=False)
    if request.param == "code":
        data = tmp_path / "data.json"
        return lambda: start.serve(find(file.stem), port=port, data=data)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setattr(cli, "PORT", port)
    monkeypatch.setattr(cli, "TRIES", 1)
    monkeypatch.setattr("sys.argv", ["dreamland", "run", str(file)])
    return cli.main


@pytest.fixture
def commands(
    port: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Callable[[str], Starter]:
    """Make apps that `dreamland run` starts.

    Returns
    -------
    Callable[[str], Starter]
        Makes an app from the path of its file, without the suffix.
    """
    monkeypatch.setattr("sys.path", sys.path.copy())
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setattr(cli, "PORT", port)
    # Any of these may be in use by chance.
    monkeypatch.setattr(cli, "TRIES", 10)

    def make(name: str) -> Starter:
        file = tmp_path / f"{name}.py"
        file.parent.mkdir(exist_ok=True)
        file.write_text(APP)

        def begin() -> None:
            monkeypatch.delitem(sys.modules, file.stem, raising=False)
            monkeypatch.setattr("sys.argv", ["dreamland", "run", str(file)])
            cli.main()

        return begin

    return make


def test_two_apps(
    commands: Callable[[str], Starter],
    browser: Browser,
    port: int,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Two apps run at once, and neither is started twice."""
    one, two = commands("pytest_one"), commands("pytest_two")
    with running(one, browser, monkeypatch):
        browser.opened.clear()
        with running(two, browser, monkeypatch):
            first, second = browser.urls
            assert first == f"http://localhost:{port}"
            assert second != first
            two()
            one()
            assert browser.urls == [first, second, second, first]


def test_moved_app(
    commands: Callable[[str], Starter],
    browser: Browser,
    port: int,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An app at a later port is found after an earlier one is free again."""
    begin = commands("pytest_one")
    with socket.create_server(("127.0.0.1", port)) as taken:
        monkeypatch.setattr(start, "PATIENCE", 0.2)
        with running(begin, browser, monkeypatch):
            taken.close()
            begin()
            first, second = browser.urls
            assert first == second != f"http://localhost:{port}"


def test_same_name(
    commands: Callable[[str], Starter],
    browser: Browser,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Two apps whose files have one name would share their data."""
    one, two = commands("a/pytest_one"), commands("b/pytest_one")
    with (
        running(one, browser, monkeypatch),
        pytest.raises(SystemExit, match="the same data"),
    ):
        two()
    assert len(browser.urls) == 1


def test_silent_app(
    commands: Callable[[str], Starter],
    browser: Browser,
    port: int,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An app that does not say what it is keeps its data to itself."""
    begin = commands("pytest_one")
    # Or a second copy that does start would hang this test.
    monkeypatch.setattr(cli, "TRIES", 1)
    with running(begin, browser, monkeypatch):
        first_reply(port)
        # The running app has no file of this name.
        monkeypatch.setattr(start, "NAME", "other")
        with pytest.raises(SystemExit, match="does not answer"):
            begin()
    assert len(browser.urls) == 1


@contextmanager
def running(
    starter: Starter, browser: Browser, monkeypatch: pytest.MonkeyPatch
) -> Generator[None]:
    """Run the app in another thread, as another program would."""
    servers: Queue[ThreadingHTTPServer] = Queue()
    serve_forever = ThreadingHTTPServer.serve_forever

    def serve(web: ThreadingHTTPServer, _poll_interval: float) -> None:
        servers.put(web)
        serve_forever(web, 0.01)

    monkeypatch.setattr(ThreadingHTTPServer, "serve_forever", serve)
    thread = Thread(target=starter)
    thread.start()
    assert browser.opened.wait(10)
    # Now, or a second `running` could take this app's server for its own.
    web = servers.get(timeout=10)
    try:
        yield
    finally:
        web.shutdown()
        thread.join()


def starts() -> int:
    count = len(vars(sys.modules["pytest_greet"])["STARTS"])
    assert isinstance(count, int)
    return count


def test_free_port(
    starter: Starter,
    browser: Browser,
    port: int,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The app's page opens at the port."""
    with running(starter, browser, monkeypatch):
        assert browser.urls == [f"http://localhost:{port}"]
        connection = http.client.HTTPConnection("localhost", port)
        connection.request("POST", "/reply", "")
        assert b"Hello" in connection.getresponse().read()
        connection.close()


def test_same_app(
    starter: Starter,
    browser: Browser,
    port: int,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An app that already runs is opened, and not started again."""
    with running(starter, browser, monkeypatch):
        starter()
        assert browser.urls == [f"http://localhost:{port}"] * 2
        assert starts() == 1


def test_other_app(
    starter: Starter, browser: Browser, port: int, tmp_path: Path
) -> None:
    """Another app at the port is an error that names the port."""
    page = tmp_path / "page"
    page.mkdir()
    other = tmp_path / "pytest_other.py"
    other.write_text(APP)
    bundle.build(other, None, page)
    begin = partial(local.start, find(other.stem), tmp_path / "other.json")
    with server.for_app(begin, page, port) as web:
        thread = Thread(target=web.serve_forever, args=(POLL,))
        thread.start()
        with pytest.raises((server.PortError, SystemExit), match=str(port)):
            starter()
        web.shutdown()
        thread.join()
    assert browser.urls == []


def test_files_at_port(
    starter: Starter, browser: Browser, port: int, tmp_path: Path
) -> None:
    """A web server that runs no such app is an error too."""
    with server.for_files(tmp_path, port) as web:
        thread = Thread(target=web.serve_forever, args=(POLL,))
        thread.start()
        with pytest.raises((server.PortError, SystemExit), match=str(port)):
            starter()
        web.shutdown()
        thread.join()
    assert browser.urls == []


@pytest.mark.parametrize("silent", [True, False])
def test_other_program(
    *,
    silent: bool,
    starter: Starter,
    browser: Browser,
    port: int,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """So is a program that is no web server."""
    monkeypatch.setattr(start, "PATIENCE", 0.2)
    with socket.create_server(("127.0.0.1", port)) as other:

        def answer() -> None:
            connection, _ = other.accept()
            with connection:
                connection.sendall(b"\xff hello\r\n\r\n")

        if not silent:
            Thread(target=answer, daemon=True).start()
        with pytest.raises((server.PortError, SystemExit), match=str(port)):
            starter()
    assert browser.urls == []


def test_other_program_at_localhost(
    starter: Starter, browser: Browser, port: int
) -> None:
    """So is a program at the other address that `localhost` can mean."""
    with (
        socket.create_server(("::1", port), family=socket.AF_INET6),
        pytest.raises((server.PortError, SystemExit), match=str(port)),
    ):
        starter()
    assert browser.urls == []
    # It left the first address free.
    socket.create_server(("127.0.0.1", port)).close()


def test_both_addresses(
    starter: Starter,
    browser: Browser,
    port: int,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The app answers at both addresses that `localhost` can mean."""
    with running(starter, browser, monkeypatch):
        for address in ("127.0.0.1", "::1"):
            host = {"Host": f"localhost:{port}"}
            connection = http.client.HTTPConnection(address, port)
            connection.request("POST", "/reply", "", host)
            assert b"Hello" in connection.getresponse().read()
            connection.close()
    for address in ("127.0.0.1", "::1"):
        with pytest.raises(ConnectionRefusedError):
            socket.create_connection((address, port))


@pytest.mark.parametrize("missing", [errno.EADDRNOTAVAIL, errno.EAFNOSUPPORT])
def test_one_address(
    missing: int,
    starter: Starter,
    browser: Browser,
    port: int,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The app also runs on a computer that has only the first address."""
    bind = socket.socket.bind

    def refuse(one: socket.socket, address: tuple[str, int]) -> None:
        if one.family == socket.AF_INET6:
            raise OSError(missing, "no such address")
        bind(one, address)

    monkeypatch.setattr(socket.socket, "bind", refuse)
    with running(starter, browser, monkeypatch):
        assert b"Hello" in first_reply(port)


@pytest.mark.parametrize("taken", [1, server.TRIES])
def test_any_port(
    taken: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A port that is free only at the first address is not picked."""
    bind = socket.socket.bind
    refused: list[int] = []

    def refuse(one: socket.socket, address: tuple[str, int]) -> None:
        if one.family == socket.AF_INET6 and len(refused) < taken:
            refused.append(address[1])
            raise OSError(errno.EADDRINUSE, "taken")
        bind(one, address)

    monkeypatch.setattr(socket.socket, "bind", refuse)
    if taken == server.TRIES:
        with pytest.raises(server.PortError, match="taken"):
            server.for_files(tmp_path, 0)
    else:
        server.for_files(tmp_path, 0).server_close()
    assert len(refused) == taken


def test_other_data(
    browser: Browser,
    port: int,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The same app with another file of data is another app."""
    begin = partial(start.serve, hello(tmp_path, monkeypatch), port=port)
    first = partial(begin, data=tmp_path / "one.json")
    with (
        running(first, browser, monkeypatch),
        pytest.raises(server.PortError, match=str(port)),
    ):
        begin(data=tmp_path / "two.json")


def hello(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> type[LocalApp]:
    (tmp_path / "pytest_greet.py").write_text(APP)
    monkeypatch.syspath_prepend(tmp_path)
    monkeypatch.delitem(sys.modules, "pytest_greet", raising=False)
    return find("pytest_greet")


def reply(port: int) -> bytes | None:
    connection = http.client.HTTPConnection("localhost", port)
    try:
        connection.request("POST", "/reply", "")
        return connection.getresponse().read()
    except ConnectionRefusedError:
        time.sleep(0.01)
        return None
    finally:
        connection.close()


def first_reply(port: int) -> bytes:
    # For at least 10 seconds.
    return next(filter(None, map(reply, repeat(port, 1000))))


def test_no_reply(port: int) -> None:
    """Nothing answers at a port where no app runs."""
    assert reply(port) is None


def test_serve_without_a_browser(
    browser: Browser,
    port: int,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A program can start an app without a browser, and end it."""
    until = Event()
    begin = partial(
        start.serve,
        hello(tmp_path, monkeypatch),
        port=port,
        data=tmp_path / "data.json",
        browser=False,
        until=until,
    )
    thread = Thread(target=begin)
    thread.start()
    try:
        assert b"Hello" in first_reply(port)
        # The app already runs, so this ends at once.
        begin()
        assert thread.is_alive()
    finally:
        until.set()
        thread.join(10)
    assert not thread.is_alive()
    with pytest.raises(ConnectionRefusedError):
        socket.create_connection(("127.0.0.1", port))
    assert browser.urls == []


@pytest.mark.parametrize(
    ("make", "expected"),
    [
        (Greeting, ("Hello ", "Greeting")),
        (greet_ann, ("Hello Ann", "greet_ann")),
        (partial(Greeting.to, "Bob"), ("Hello Bob", "Greeting.to")),
    ],
)
def test_serve_without_data(
    make: Callable[[], LocalApp],
    expected: tuple[str, str],
    port: int,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A function can make the app, and an app need not save anything."""
    text, name = expected
    made: list[LocalApp] = []

    def note(app: LocalApp, file: Path | None) -> local.LocalSession:
        made.append(app)
        return running_session(app, file)

    running_session = local.LocalSession
    monkeypatch.setattr(local, "LocalSession", note)
    monkeypatch.chdir(tmp_path)
    until = Event()
    begin = partial(
        dreamland.serve, make, port=port, browser=False, until=until
    )
    thread = Thread(target=begin)
    thread.start()
    try:
        assert text.encode() in first_reply(port)
        assert fetch(port, "/app") == (
            HTTPStatus.OK,
            f"{Path(__file__).resolve()} {name}".encode(),
        )
        # The app already runs, so this makes no second one.
        begin()
        (app,) = made
        assert isinstance(app, Greeting)
        with app.change():
            app.count = 1
    finally:
        until.set()
        thread.join(10)
    assert list(tmp_path.iterdir()) == []


def test_serve_function_with_data(port: int, tmp_path: Path) -> None:
    """Saved data cannot reach an app that a function makes."""
    with pytest.raises(TypeError, match="needs the app's class"):
        dreamland.serve(greet_ann, port=port, data=tmp_path / "data.json")


def test_serve_what_has_no_name(port: int) -> None:
    """An object cannot make an app, because `/app` could not name it."""

    class Maker:
        def __call__(self) -> Greeting:
            return Greeting()

    maker = Maker()
    assert isinstance(maker(), Greeting)
    with pytest.raises(TypeError, match="no function"):
        dreamland.serve(maker, port=port)


def test_public_names() -> None:
    """The names to start an app load only when they are used."""
    assert dreamland.serve is start.serve
    assert dreamland.PortError is server.PortError
    code = "import sys, dreamland; sys.exit('dreamland.start' in sys.modules)"
    subprocess.run([sys.executable, "-c", code], check=True)  # ruff: ignore[subprocess-without-shell-equals-true]
    with pytest.raises(AttributeError, match="no attribute 'nothing'"):
        getattr(dreamland, "nothing")  # ruff: ignore[getattr-with-constant]  # for mypy


def test_serve_that_ends_at_once(
    browser: Browser,
    port: int,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A program can end an app before it has started."""
    until = Event()
    until.set()
    app = hello(tmp_path, monkeypatch)
    start.serve(app, port=port, data=tmp_path / "data.json", until=until)
    assert browser.urls == [f"http://localhost:{port}"]


def test_more_files(
    browser: Browser,
    port: int,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An app can give its page files from elsewhere, and only those."""
    logo = tmp_path / "elsewhere" / "logo.png"
    logo.parent.mkdir()
    logo.write_bytes(b"picture")
    logo.with_name("secret").write_bytes(b"secret")
    app = hello(tmp_path, monkeypatch)
    files = {"logos/a b.png": logo}
    monkeypatch.setattr(app, "more_files", files)
    until = Event()
    begin = partial(
        start.serve,
        app,
        port=port,
        data=tmp_path / "data.json",
        browser=False,
        until=until,
    )
    thread = Thread(target=begin)
    thread.start()
    try:
        first_reply(port)
        assert fetch(port, "/files/logos/a%20b.png") == (
            HTTPStatus.OK,
            b"picture",
        )
        assert fetch(port, "/files/logos/secret")[0] == HTTPStatus.NOT_FOUND
        # While the app runs, a file can change, come and go.
        logo.write_bytes(b"newer")
        files["late.png"] = logo
        for path in ("logos/a%20b.png?1", "late.png"):
            assert fetch(port, f"/files/{path}") == (HTTPStatus.OK, b"newer")
        assert fetch(port, "/late.png")[0] == HTTPStatus.NOT_FOUND
        monkeypatch.setattr(app, "more_files", {"new.png": logo})
        assert fetch(port, "/files/new.png") == (HTTPStatus.OK, b"newer")
        assert fetch(port, "/files/late.png")[0] == HTTPStatus.NOT_FOUND
        logo.unlink()
        assert fetch(port, "/files/new.png")[0] == HTTPStatus.NOT_FOUND
        # The app already runs, so a second start needs no files.
        begin()
    finally:
        until.set()
        thread.join(10)
    assert browser.urls == []


def test_folder_in_more_files(
    port: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A folder that an app gives its page shows nothing of what it holds."""
    folder = tmp_path / "elsewhere"
    folder.mkdir()
    (folder / "secret").write_bytes(b"secret")
    (folder / "shown").mkdir()
    (folder / "shown" / "index.html").write_bytes(b"secret")
    app = hello(tmp_path, monkeypatch)
    files = {"a": folder, "b/": folder, "c/": folder / "shown"}
    monkeypatch.setattr(app, "more_files", files)
    until = Event()
    data = tmp_path / "data.json"
    begin = partial(
        start.serve, app, port=port, data=data, browser=False, until=until
    )
    thread = Thread(target=begin)
    thread.start()
    try:
        first_reply(port)
        for path in ("a", "a/", "b", "b/", "b/secret", "c/"):
            status, text = fetch(port, f"/files/{path}")
            assert status == HTTPStatus.NOT_FOUND
            assert b"secret" not in text
    finally:
        until.set()
        thread.join(10)


def fetch(port: int, path: str) -> tuple[int, bytes]:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        connection.request("GET", path)
        response = connection.getresponse()
        return response.status, response.read()
    finally:
        connection.close()


def test_hold(tmp_path: Path) -> None:
    """While a program holds an app's data, no other program can."""
    data = tmp_path / "app" / "data.json"
    assert not start.runs(data)
    with start.hold(data):
        assert start.runs(data)
        with (
            ExitStack() as second,
            pytest.raises(start.AlreadyRuns, match="already runs"),
        ):
            second.enter_context(start.hold(data))
    assert not start.runs(data)
    private = 0o700
    assert data.parent.stat().st_mode & 0o777 == private


def test_hold_makes_an_old_folder_private(tmp_path: Path) -> None:
    """A data folder made before by someone else becomes private too."""
    data = tmp_path / "app" / "data.json"
    data.parent.mkdir(mode=0o755)
    with start.hold(data):
        pass
    private = 0o700
    assert data.parent.stat().st_mode & 0o777 == private


class Ending(LocalApp):
    """An app that the test ends from within."""

    @override
    def page(self) -> Page:
        return Page("Ending")


@pytest.mark.parametrize("given", [True, False])
def test_end_program_ends_serve(
    *, given: bool, browser: Browser, port: int
) -> None:
    """The app's end_program ends serve, and sets the caller's event."""
    app = Ending()
    until = Event() if given else None
    thread = Thread(
        target=partial(start.serve, lambda: app, port=port, until=until),
        daemon=True,
    )
    thread.start()
    assert browser.opened.wait(10)
    assert app.page().title == "Ending"
    app.end_program()
    thread.join(10)
    assert not thread.is_alive()
    assert until is None or until.is_set()


def test_end_program_before_serving(browser: Browser, port: int) -> None:
    """An app that ends while it starts is served and ends at once."""

    def quits() -> Ending:
        app = Ending()
        app.end_program()
        return app

    start.serve(quits, port=port)
    assert browser.urls == [f"http://localhost:{port}"]


def test_end_serve_with_broken_data(
    tmp_path: Path, browser: Browser, port: int
) -> None:
    """An app whose data cannot be read is still served until `until`."""
    data = tmp_path / "data.json"
    data.write_text("{")
    until = Event()
    thread = Thread(
        target=partial(start.serve, Ending, port=port, data=data, until=until),
        daemon=True,
    )
    thread.start()
    assert browser.opened.wait(10)
    until.set()
    thread.join(10)
    assert not thread.is_alive()


def test_serve_the_same_app_again(browser: Browser, port: int) -> None:
    """An app that one serve ended is served again until it ends again."""
    app = Ending()
    for _ in range(2):
        browser.opened.clear()
        thread = Thread(
            target=partial(start.serve, lambda: app, port=port), daemon=True
        )
        thread.start()
        assert browser.opened.wait(10)
        thread.join(1)
        assert thread.is_alive()
        app.end_program()
        thread.join(10)
        assert not thread.is_alive()
