"""What an app's own classes inherit from."""

import logging
import time
from abc import abstractmethod
from collections.abc import Callable, Generator, Mapping
from contextlib import contextmanager
from functools import partial
from pathlib import Path
from threading import Event, RLock, Thread
from typing import ClassVar, Literal, override
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr

from dreamland.parts import Button, CopyButton, Message, Page

_logger = logging.getLogger(__name__)

# What an app may define again, and what pydantic defines in each class.
_FREE = frozenset({
    "_abc_impl",
    "model_config",
    "model_post_init",
    "more_files",
    "page",
    "pages",
})


class Record(BaseModel):
    """One thing that an app keeps, such as a task.

    Its id tells it from a record that is otherwise equal.
    """

    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    id: str = Field(default_factory=lambda: uuid4().hex)


class UserError(Exception):
    """The app cannot do what the user asked for.

    The user sees the text until they dismiss it, or until the method that the
    part calls, such as its `on_enter`, does what they ask for. If the part
    calls a `lambda` or a `partial`, the text stays until they dismiss it.
    """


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

    @override
    @classmethod
    def __pydantic_init_subclass__(cls, **kwargs: object) -> None:
        """Refuse an app that defines one of dreamland's names.

        It would hide what dreamland needs there.

        Parameters
        ----------
        **kwargs : object
            What the class statement gives to pydantic.

        Raises
        ------
        TypeError
            If the app has such a name, or if a field has the name of a
            method that an app may define.
        """
        super().__pydantic_init_subclass__(**kwargs)
        own = cls.__private_attributes__
        # Its methods and class variables.
        defined = [
            name
            for name in vars(cls)
            if name not in _FREE and not name.startswith("__")
        ]
        for base in cls.__mro__[1:]:
            if base.__module__ != __name__ or not issubclass(base, App):
                continue
            kept = base.__private_attributes__
            private = [n for n in own if own[n] is not kept.get(n)]
            for name in (*cls.model_fields, *private, *defined):
                if name in kept or name in vars(base):
                    message = (
                        f"{cls.__name__} cannot have its own `{name}`,"
                        " because dreamland uses that name"
                    )
                    raise TypeError(message)

    @property
    def message(self) -> Message | None:
        """The message on screen, if any."""
        return self._message

    def show(
        self,
        text: str,
        *buttons: Button | CopyButton,
        kind: Literal["normal", "good", "warning", "error"] = "normal",
    ) -> None:
        """Show a message, in place of the last one, until a button is pressed.

        Parameters
        ----------
        text : str
            What it says.
        *buttons : Button | CopyButton
            Its buttons, next to the one that only dismisses it. A copy button
            leaves the message on screen, so it can copy an error's text. An
            error without one gets a button "Copy" that copies its text.
        kind : Literal["normal", "good", "warning", "error"]
            "good" for something that worked, "warning" for something that the
            user should look at, and "error" for something that failed.
        """

        def press(button: Button) -> None:
            self._dismiss()
            button.on_press()

        if kind == "error" and not any(
            isinstance(each, CopyButton) for each in buttons
        ):
            # The user can paste an error into a report without typing it.
            buttons = (CopyButton("Copy", text), *buttons)
        self._message = Message(
            text,
            *(
                each
                if isinstance(each, CopyButton)
                else Button(each.text, partial(press, each))
                for each in buttons
            ),
            Button("Dismiss", self._dismiss),
            kind=kind,
        )

    def _dismiss(self) -> None:
        self._message = None

    @abstractmethod
    def page(self) -> Page:
        """Describe the page for the app's current data."""

    # An app that has no more pages leaves it as it is.
    def pages(self) -> Mapping[str, Page]:  # ruff: ignore[unused-self]
        """Describe the app's other pages, to which a `Link` leads.

        As long as there are none, the first page shows at every address.

        Returns
        -------
        Mapping[str, Page]
            The pages by their names.
        """
        return {}


class Host:
    """What dreamland keeps about an app that runs on the computer."""

    def __init__(self) -> None:
        # dreamland holds it while it uses the app.
        self.lock = RLock()
        self._on_change: Callable[[], None] | None = None
        self._on_error: Callable[[str], None] | None = None
        # How many tabs show the app.
        self._tabs = 0
        # `serve` sets this to the event that ends its server.
        self._end: Event | None = None
        # Whether the app asked to end before anything served it.
        self._ending = False
        # Background work that waits until dreamland shows the app.
        self._waiting: list[Callable[[Callable[[str], None]], None]] = []

    @property
    def is_open(self) -> bool:
        """Whether a tab shows the app."""
        return self._tabs > 0

    @contextmanager
    def tab(self) -> Generator[None]:
        """Count a tab that shows the app, until the block ends."""
        with self.lock:
            self._tabs += 1
        try:
            yield
        finally:
            with self.lock:
                self._tabs -= 1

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
        with self.lock:
            self._on_change = on_change
            self._on_error = on_error
            for job in self._waiting:
                Thread(target=job, args=(on_error,), daemon=True).start()
            self._waiting.clear()

    @contextmanager
    def change(self) -> Generator[None]:
        """Hold the lock, and tell of a change when the block ends."""
        with self.lock:
            try:
                yield
            finally:
                if self._on_change is not None:
                    self._on_change()

    def end_with(self, event: Event) -> None:
        """Set this event once the app asks to end.

        Parameters
        ----------
        event : Event
            The event. It is set at once if the app asked before this call.
        """
        with self.lock:
            self._end = event
            if self._ending:
                self._ending = False
                event.set()

    def end(self) -> None:
        """Set the event that ends the server, now or once there is one."""
        with self.lock:
            if self._end is None:
                self._ending = True
            else:
                self._end.set()

    def in_background(self, work: Callable[[], None]) -> None:
        """Do work in a thread, once dreamland shows the app.

        Parameters
        ----------
        work : Callable[[], None]
            The work.
        """
        self._begin(partial(self._attempt, work))

    def every(
        self, seconds: float | Callable[[], float], work: Callable[[], None]
    ) -> None:
        """Do work in a thread again and again, once dreamland shows the app.

        Parameters
        ----------
        seconds : float | Callable[[], float]
            The wait after each round, or what gives it.
        work : Callable[[], None]
            The work of one round. An error ends the round, not the rounds.
        """

        def rounds(on_error: Callable[[str], None]) -> None:
            while True:
                self._attempt(work, on_error)
                time.sleep(
                    seconds if isinstance(seconds, float | int) else seconds()
                )

        # An error in `seconds` ends the rounds, and shows like any other.
        self._begin(
            lambda on_error: self._attempt(partial(rounds, on_error), on_error)
        )

    def _begin(self, job: Callable[[Callable[[str], None]], None]) -> None:
        with self.lock:
            if self._on_error is None:
                self._waiting.append(job)
            else:
                Thread(target=job, args=(self._on_error,), daemon=True).start()

    def _attempt(
        self, work: Callable[[], None], on_error: Callable[[str], None]
    ) -> None:
        try:
            work()
        except UserError as error:
            with self.change():
                on_error(str(error))
        except Exception as error:
            _logger.exception("Background work failed")
            with self.change():
                on_error(describe(error))


class LocalApp(App):
    """An app whose Python runs on the computer, not inside the page.

    So it can start other programs and use files, but not run on the iPhone.
    """

    # Files from elsewhere, by the paths that they get in the app's own folder.
    # The page gets each file as it is at that moment, and an app may add some
    # while it runs.
    more_files: ClassVar[Mapping[str, Path]] = {}

    _host: Host = PrivateAttr(default_factory=Host)

    def in_background(self, work: Callable[[], None]) -> None:
        """Do slow work while the page stays usable.

        It stops when the app stops. If it fails, the page shows the error.

        Parameters
        ----------
        work : Callable[[], None]
            The work, which changes the app's data only inside `change`.
        """
        self._host.in_background(work)

    def every(
        self, seconds: float | Callable[[], float], work: Callable[[], None]
    ) -> None:
        """Do work in the background again and again, with a wait after each.

        An error shows on the page and ends that round only.

        Parameters
        ----------
        seconds : float | Callable[[], float]
            The wait in seconds, or a function that gives it after each
            round, such as a longer wait while no tab shows the app.
        work : Callable[[], None]
            One round of work, which changes the app's data only inside
            `change`.
        """
        self._host.every(seconds, work)

    def end_program(self) -> None:
        """End the program that serves the app, as Control+C does.

        `serve` and `dreamland run` then stop, after a moment in which the
        page shows the answer to the click. Work in the background ends
        with the program, so finish what must be finished first, and call
        this last in a click. An
        installed app has its own window, and there this does nothing.
        """
        self._host.end()

    @contextmanager
    def change(self) -> Generator[None]:
        """Change the app's data, then save it and show it on the page.

        Clicks wait until the block ends, so slow work stays outside it.
        """
        with self._host.change():
            yield

    def redraw(self) -> None:
        """Show the page again, after a change that is not in the app's data.

        Work in the background calls it when what `page` reads has changed
        elsewhere, such as in an object that another thread fills.
        """
        with self._host.change():
            pass

    @property
    def is_open(self) -> bool:
        """Whether a tab shows the app.

        A hidden tab does not count. A tab that was closed or hidden may count
        for a few more seconds.
        """
        return self._host.is_open


def host_of(app: LocalApp) -> Host:
    """Find what dreamland keeps about an app.

    It is no method of the app, so that the app's author neither sees it nor
    has to avoid its name.

    Parameters
    ----------
    app : LocalApp
        The app.

    Returns
    -------
    Host
        The same one each time.
    """
    return app._host  # ruff: ignore[private-member-access]  # see above
