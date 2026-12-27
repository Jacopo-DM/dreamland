"""An app whose Python runs on the computer, and which keeps its data there."""

import logging
import sys
from collections.abc import Buffer, Mapping
from pathlib import Path, PurePosixPath
from threading import Condition
from threading import Event as ThreadEvent
from time import monotonic
from typing import override
from uuid import uuid4

from pydantic import NonNegativeInt
from pydantic_core import PydanticSerializationError

from dreamland.app import LocalApp, describe, host_of
from dreamland.model import Model
from dreamland.parts import Call, Drawing, Page
from dreamland.session import (
    AppError,
    CallError,
    DataError,
    Event,
    Session,
    View,
    find,
    read,
)

_logger = logging.getLogger(__name__)

# At most 25 pages a second come by themselves, so 250 pages cover 10 seconds.
# With a pause of 0.05, an app that changes 20 times a second would show less,
# because drawing a page takes time too.
PAUSE = 0.04
KEPT = 250
# How long, in seconds, the bytes of a page are kept once there is a newer one.
# A tab waits up to a second with a new page while the user presses.
HELD = 3.0


class _Made(Model):
    """What an app's methods `page` and `pages` made."""

    page: Page
    pages: Mapping[str, Page]


class LocalEvent(Event):
    """Something that the user did on one page."""

    run: str
    number: NonNegativeInt
    # The page that the tab shows now, if it must see the changes between
    # that page and the answer.
    seen: NonNegativeInt | None = None


class LocalReply(View):
    """One page, which Python on the computer sends to all tabs."""

    # Which start of the app made the page. Its pages count from 1.
    run: str
    number: int


class Newest(Model):
    """The newest page of an app."""

    number: int
    # A LocalReply as JSON.
    reply: str


class LocalSession(Session):
    """One app that is running, with the file that holds its data, if any.

    Its methods may be called from any thread.
    """

    def __init__(self, app: LocalApp, file: Path | None) -> None:
        super().__init__(app)
        host = host_of(app)
        # Enter it while a tab shows the app.
        self.tab = host.tab
        self._local = app
        self._changed = Condition(host.lock)
        self._file = file
        # The files that the page may show, once a server serves them.
        self.folder: Path | None = None
        self._run = uuid4().hex
        self._number = 0
        self._last = ""
        self._drawn = -PAUSE
        self._stale = True
        self._pages: dict[int, list[Call]] = {}
        # The bytes of the last two pages and of those before them that a tab
        # may still show, by key. Another thread reads it without the lock, so
        # it is only ever replaced.
        self._held: Mapping[str, bytes] = {}
        # Until when to keep the bytes that the newest page no longer has.
        self._ends: Mapping[str, float] = {}
        # The last pages that the app could make.
        self._made = _Made(page=Page(type(app).__name__), pages={})
        # The last error of page(), and the one that the user dismissed.
        self._page_error: str | None = None
        self._dismissed: str | None = None
        # The app's own threads may already change it.
        with self._changed:
            # What the file holds, or what it last could not take.
            self._tried = "" if file is None else app.model_dump_json()
            host.attach(self._note, self._fail)

    def end_with(self, event: ThreadEvent) -> None:
        """Set this event once the app calls its `end_program`.

        Parameters
        ----------
        event : ThreadEvent
            The event. It is set at once if the app has called it already.
        """
        host_of(self._local).end_with(event)

    @property
    def files(self) -> Mapping[str, Path]:
        """The files from elsewhere that its page may show now."""
        return self._local.more_files

    def find(self, file: str) -> Path | None:
        """Say where a file of the app is.

        Parameters
        ----------
        file : str
            Its path in the app's own folder, as in `Picture`.

        Returns
        -------
        Path | None
            Where it is, or None if it is not a file of the app.
        """
        more = self.files.get(file)
        if more is not None:
            return more
        parts = PurePosixPath(file)
        if self.folder is None or parts.is_absolute() or ".." in parts.parts:
            return None
        return self.folder / parts

    @override
    def held(self, key: str) -> bytes:
        # Without the lock, which a click holds as long as the app works.
        return self._held[key]

    @override
    def reply(self, *, accepted: bool = True) -> str:
        with self._changed:
            self._save()
            self._number += 1
            try:
                made = _Made(
                    page=self._app.page(), pages=dict(self._app.pages())
                )
                self._last = self._draw(made, accepted=accepted)
                self._made = made
                self._page_error = None
            except Exception as error:
                text = describe(error)
                if text != self._page_error:
                    _logger.exception("The app cannot make its page")
                self._page_error = text
                # Or Dismiss would bring the error back.
                if text != self._dismissed:
                    self._fail(text)
                self._last = self._draw(self._made, accepted=accepted)
            self._pages.pop(self._number - KEPT, None)
            self._drawn = monotonic()
            self._stale = False
            self._changed.notify_all()
            return self._last

    @override
    def send(self, event: str, content: Buffer = b"") -> str:
        parsed = LocalEvent.model_validate_json(event)
        with self._changed:
            calls = None
            if parsed.run == self._run:
                calls = self._pages.get(parsed.number)
            if calls is None:
                self._fail("The page was out of date. Please press again.")
                return self.reply(accepted=False)
            before = self._missed(parsed.seen)
            done = self._do(calls, parsed, bytes(content))
            return before + self.reply(accepted=done)

    def _missed(self, seen: int | None) -> str:
        if seen is None:
            return ""
        if self._stale:
            self.reply()
        # JSON has no line breaks, so each reply is one line.
        return "" if self._number == seen else f"{self._last}\n"

    def _draw(self, made: _Made, *, accepted: bool) -> str:
        drawing = Drawing(self._drawing.files, self.find)
        reply = LocalReply(
            page=made.page,
            pages=made.pages,
            messages=self._messages(),
            accepted=accepted,
            run=self._run,
            number=self._number,
        )
        json = reply.model_dump_json(context=drawing)
        self._pages[self._number] = drawing.calls
        now = monotonic()
        ends = {key: end for key, end in self._ends.items() if end > now}
        ends.update(dict.fromkeys(self._drawing.files.values(), now + HELD))
        held = {
            key: content for key, content in self._held.items() if key in ends
        }
        held.update({key: content for content, key in drawing.files.items()})
        self._ends, self._held = ends, held
        self._drawing = drawing
        return json

    @override
    def _do(self, calls: list[Call], event: Event, content: bytes) -> bool:
        self._dismissed = None
        try:
            return super()._do(calls, event, content)
        except CallError:
            raise
        except Exception as error:
            _logger.exception("The app cannot do what the user asked for")
            self._fail(describe(error))
            return False

    @override
    def _dismiss(self) -> None:
        super()._dismiss()
        self._dismissed = self._page_error

    def newer(self, number: int, seconds: float) -> Newest | None:
        """Wait for a page that is newer than another one.

        Parameters
        ----------
        number : int
            The number of the other page.
        seconds : float
            How long to wait.

        Returns
        -------
        Newest | None
            The newest page, or None if there is no newer one yet.
        """
        until = monotonic() + seconds
        with self._changed:
            while self._stale or self._number <= number:
                now = monotonic()
                wake = until
                if self._stale:
                    wake = min(until, self._drawn + PAUSE)
                    if now >= self._drawn + PAUSE:
                        self.reply()
                        break
                if now >= until:
                    return None
                self._changed.wait(wake - now)
            return Newest(number=self._number, reply=self._last)

    def _note(self) -> None:
        self._stale = True
        self._save()
        self._changed.notify_all()

    def _save(self) -> None:
        if self._file is None:
            return
        problem: PydanticSerializationError | None = None
        try:
            data = self._app.model_dump_json()
        except PydanticSerializationError as error:
            data, problem = str(error), error
        # Only once, or Dismiss would bring the error back.
        if data == self._tried:
            return
        self._tried = data
        try:
            if problem is not None:
                raise problem
            _write(self._file, data)
        except (OSError, PydanticSerializationError) as error:
            self._fail(f"Cannot save the data: {error}")


def load(app_file: Path) -> type[LocalApp]:
    """Import an app's file, and let the app import the files next to it.

    Parameters
    ----------
    app_file : Path
        The Python file.

    Returns
    -------
    type[LocalApp]
        The app's class.

    Raises
    ------
    AppError
        If the file does not define exactly one app, or not a `LocalApp`.
    """
    # It stays there, because the app may import more files while it runs.
    sys.path.insert(0, str(app_file.parent.resolve()))
    app = find(app_file.stem)
    if not issubclass(app, LocalApp):
        message = f"{app.__name__} must inherit from LocalApp"
        raise AppError(message)
    return app


def start(app: type[LocalApp], file: Path) -> LocalSession | DataError:
    """Start an app with the data in its file.

    Parameters
    ----------
    app : type[LocalApp]
        The app's class.
    file : Path
        The file. If there is none, the app starts without data.

    Returns
    -------
    LocalSession | DataError
        The running app, or why the file cannot be read, for the page to show.
    """
    try:
        return LocalSession(read(app, _text(file)), file)
    except DataError as error:
        return DataError(f"{error} ({file})")


def _text(file: Path) -> str | None:
    try:
        return file.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except OSError as error:
        message = f"The saved data cannot be read: {error.strerror}"
        raise DataError(message) from error
    except UnicodeDecodeError as error:
        message = "The saved data is damaged"
        raise DataError(message) from error


def _write(file: Path, data: str) -> None:
    file.parent.mkdir(parents=True, exist_ok=True)
    # All at once, so that a crash does not leave half of it.
    new = file.with_name(f"{file.name}.new")
    # Another file there may be one that other users can read.
    new.unlink(missing_ok=True)
    new.touch(mode=0o600, exist_ok=False)
    new.write_text(data, encoding="utf-8")
    new.replace(file)
