"""A running app, as the web page sees it.

The web page talks to Python only through this module.
"""

import importlib
import inspect
from collections.abc import Buffer, Mapping
from typing import Annotated

from pydantic import NonNegativeInt, StringConstraints, ValidationError

from dreamland.app import App, UserError
from dreamland.model import Model
from dreamland.parts import (
    Button,
    Call,
    CopyButton,
    Drawing,
    Message,
    Page,
)


class AppError(Exception):
    """A module does not hold exactly one app."""


class DataError(Exception):
    """An app cannot read its saved data."""


class CallError(Exception):
    """An event asks for a call that the page does not have."""


class Event(Model):
    """Something that the user did: a call that a part asks for."""

    call: NonNegativeInt
    text: str


class View(Model):
    """What the web page shows next."""

    page: Page
    # A link to the page "" leads to `page`.
    pages: Mapping[Annotated[str, StringConstraints(min_length=1)], Page]
    messages: tuple[Message, ...]
    # Whether the app did what the last event asked for.
    accepted: bool


class Reply(View):
    """What a web page with Python in it shows and saves next."""

    data: str


class Session:
    """One app that is running."""

    def __init__(self, app: App) -> None:
        self._app = app
        self._drawing = Drawing()
        self._error: Message | None = None
        # The app's function that gave the error by refusing what the user
        # asked for, if one did.
        self._refused: object = None

    def reply(self, *, accepted: bool = True) -> str:
        """Describe what the web page shows.

        Parameters
        ----------
        accepted : bool
            Whether the app did what the last event asked for.

        Returns
        -------
        str
            A Reply as JSON.
        """
        drawing = Drawing(self._drawing.files)
        # If page() raises, what is left of the old page must not be pressed.
        self._drawing.calls = []
        reply = Reply(
            page=self._app.page(),
            pages=dict(self._app.pages()),
            messages=self._messages(),
            data=self._app.model_dump_json(),
            accepted=accepted,
        )
        json = reply.model_dump_json(context=drawing)
        self._drawing = drawing
        return json

    def send(self, event: str, content: Buffer = b"") -> str:
        """Do what the user asked for.

        Parameters
        ----------
        event : str
            An Event as JSON, for the page of the last reply.
        content : Buffer
            The bytes of the file that the user picked, if the event is that.

        Returns
        -------
        str
            A Reply as JSON.
        """
        parsed = Event.model_validate_json(event)
        # A web page gives a view of its own memory, which the app cannot keep.
        done = self._do(self._drawing.calls, parsed, bytes(content))
        return self.reply(accepted=done)

    def held(self, key: str) -> bytes:
        """Give bytes that the page of the last reply shows or saves.

        Parameters
        ----------
        key : str
            What the JSON of the page has in their place.

        Returns
        -------
        bytes
            The bytes.

        Raises
        ------
        KeyError
            If the page has no such key.
        """
        for content, each in self._drawing.files.items():
            if each == key:
                return content
        raise KeyError(key)

    def load(self, saved: str | None) -> str:
        """Take over the data that another tab saved.

        Parameters
        ----------
        saved : str | None
            The data, if any is left.

        Returns
        -------
        str
            A Reply as JSON.
        """
        # The app stays the same object, because the message's buttons call it.
        vars(self._app).update(vars(read(type(self._app), saved)))
        return self.reply(accepted=False)

    def _do(self, calls: list[Call], event: Event, content: bytes) -> bool:
        if event.call >= len(calls):
            message = f"The page has no call {event.call}"
            raise CallError(message)
        call = calls[event.call]
        try:
            call(event.text, content)
        except UserError as error:
            self._fail(str(error))
            self._refused = call.function
            return False
        # A method is another object each time, but equal to itself.
        if self._refused is not None and self._refused == call.function:
            self._error = self._refused = None
        return True

    def _messages(self) -> tuple[Message, ...]:
        messages = (self._error, self._app.message)
        return tuple(m for m in messages if m is not None)

    def _fail(self, text: str) -> None:
        # Python can hold text that JSON cannot, as in some names of files.
        text = text.encode("utf-8", "backslashreplace").decode()
        dismiss = Button("Dismiss", self._dismiss)
        self._refused = None
        self._error = Message(
            text, CopyButton("Copy", text), dismiss, kind="error"
        )

    def _dismiss(self) -> None:
        self._error = None


def start(module_name: str, saved: str | None) -> Session:
    """Start the app that a module defines.

    Parameters
    ----------
    module_name : str
        The module to import.
    saved : str | None
        The data of the app's last reply, if it ran before.

    Returns
    -------
    Session
        The running app.
    """
    return Session(read(find(module_name), saved))


def find(module_name: str) -> type[App]:
    """Find the app that a module defines.

    Parameters
    ----------
    module_name : str
        The module to import.

    Returns
    -------
    type[App]
        The app's class.

    Raises
    ------
    AppError
        If the module does not define exactly one app.
    """
    module = importlib.import_module(module_name)
    apps = [
        value
        for value in vars(module).values()
        if inspect.isclass(value)
        and issubclass(value, App)
        and value.__module__ == module_name
    ]
    if len(apps) != 1:
        message = f"{module_name} must define one App, but defines {len(apps)}"
        raise AppError(message)
    app: type[App] = apps[0]
    return app


def read[A: App](app: type[A], saved: str | None) -> A:
    """Make an app with its saved data.

    Parameters
    ----------
    app : type[A]
        The app's class.
    saved : str | None
        The data, if there is any.

    Returns
    -------
    A
        The app.

    Raises
    ------
    DataError
        If the data is not the app's.
    """
    if saved is None:
        return app()
    try:
        return app.model_validate_json(saved)
    except ValidationError as error:
        message = f"The saved data of {app.__module__} is damaged"
        raise DataError(message) from error
