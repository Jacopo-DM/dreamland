"""What an app's own classes inherit from."""

import logging
from abc import abstractmethod
from collections.abc import Callable, Generator, Mapping
from contextlib import contextmanager
from functools import partial
from pathlib import Path
from threading import RLock, Thread
from typing import ClassVar, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr

from dreamland.parts import Button, Message, Page

_logger = logging.getLogger(__name__)


class Record(BaseModel):
    """One thing that an app keeps, such as a task.

    Its id tells it from a record that is otherwise equal.
    """

    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    id: str = Field(default_factory=lambda: uuid4().hex)


class UserError(Exception):
    """The app cannot do what the user asked for. The user sees the text."""


def describe(error: Exception) -> str:
    """Say what went wrong in an app's code.

    Parameters
    ----------
    error : Exception
        An error that the app did not expect.

    Returns
    -------
    str
        The last line of its traceback.
    """
    return f"{type(error).__name__}: {error}"


class App(BaseModel):
    """An app: its fields are its data, and `page` shows them."""

    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    _message: Message | None = PrivateAttr(default=None)

    @property
    def message(self) -> Message | None:
        """The message on screen, if any."""
        return self._message

    def show(
        self,
        text: str,
        *buttons: Button,
        kind: Literal["normal", "good", "warning", "error"] = "normal",
    ) -> None:
        """Show a message, in place of the last one, until a button is pressed.

        Parameters
        ----------
        text : str
            What it says.
        *buttons : Button
            Its buttons, next to the one that only dismisses it.
        kind : Literal["normal", "good", "warning", "error"]
            "good" for something that worked, "warning" for something that the
            user should look at, and "error" for something that failed.
        """

        def press(button: Button) -> None:
            self._dismiss()
            button.on_press()

        self._message = Message(
            text,
            *(Button(each.text, partial(press, each)) for each in buttons),
            Button("Dismiss", self._dismiss),
            kind=kind,
        )

    def _dismiss(self) -> None:
        self._message = None

    @abstractmethod
    def page(self) -> Page:
        """Describe the page for the app's current data."""

    # An app that has no more pages leaves it as it is.
    def pages(self) -> Mapping[str, Page]:  # ruff: ignore[no-self-use]
        """Describe the app's other pages, to which a `Link` leads.

        As long as there are none, the first page shows at every address.

        Returns
        -------
        Mapping[str, Page]
            The pages by their names.
        """
        return {}


class LocalApp(App):
    """An app whose Python runs on the computer, not inside the page.

    So it can start other programs and use files, but not run on the iPhone.
    """

    # Files from elsewhere, by the paths that they get in the app's own folder.
    # The page gets each file as it is at that moment, and an app may add some
    # while it runs.
    more_files: ClassVar[Mapping[str, Path]] = {}

    _lock: RLock = PrivateAttr(default_factory=RLock)
    _on_change: Callable[[], None] | None = PrivateAttr(default=None)
    _on_error: Callable[[str], None] | None = PrivateAttr(default=None)
    # How many tabs show the app.
    _tabs: int = PrivateAttr(default=0)
    # Background work that waits until dreamland shows the app.
    _waiting: list[Callable[[], None]] = PrivateAttr(default_factory=list)

    def in_background(self, work: Callable[[], None]) -> None:
        """Do slow work while the page stays usable.

        It stops when the app stops. If it fails, the page shows the error.

        Parameters
        ----------
        work : Callable[[], None]
            The work, which changes the app's data only inside `change`.
        """
        with self._lock:
            if self._on_error is None:
                self._waiting.append(work)
            else:
                self._start(work, self._on_error)

    def _start(
        self, work: Callable[[], None], on_error: Callable[[str], None]
    ) -> None:
        def run() -> None:
            try:
                work()
            except UserError as error:
                with self.change():
                    on_error(str(error))
            except Exception as error:
                _logger.exception("Background work failed")
                with self.change():
                    on_error(describe(error))

        Thread(target=run, daemon=True).start()

    @contextmanager
    def change(self) -> Generator[None]:
        """Change the app's data, then save it and show it on the page.

        Clicks wait until the block ends, so slow work stays outside it.
        """
        with self._lock:
            try:
                yield
            finally:
                if self._on_change is not None:
                    self._on_change()

    @property
    def is_open(self) -> bool:
        """Whether a tab shows the app.

        A hidden tab does not count. A tab that was closed or hidden may count
        for a few more seconds.
        """
        return self._tabs > 0

    @contextmanager
    def tab(self) -> Generator[None]:
        """Let dreamland say that a tab shows the app, until the block ends."""
        with self._lock:
            self._tabs += 1
        try:
            yield
        finally:
            with self._lock:
                self._tabs -= 1

    @property
    def lock(self) -> RLock:
        """What dreamland holds while it uses the app."""
        return self._lock

    def attach(
        self, on_change: Callable[[], None], on_error: Callable[[str], None]
    ) -> None:
        """Let dreamland know of each change and each error.

        Parameters
        ----------
        on_change : Callable[[], None]
            What to call after each change, while the lock is held.
        on_error : Callable[[str], None]
            What to call with the text of an error in the background, while
            the lock is held.
        """
        with self._lock:
            self._on_change = on_change
            self._on_error = on_error
            for work in self._waiting:
                self._start(work, on_error)
            self._waiting.clear()
