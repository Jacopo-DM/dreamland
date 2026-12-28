"""The page, with its sidebar and what is over it."""

import re
from collections.abc import Callable, Iterable, Mapping
from typing import Literal

from pydantic import SerializeAsAny

from dreamland.parts.base import Key, OnPress, OnText, Part, Row, lines
from dreamland.parts.buttons import Button, CopyButton, Link
from dreamland.parts.frame import Frame
from dreamland.parts.holders import Section
from dreamland.parts.inputs import TextBox


class LinkGroup(Part):
    """Links of a sidebar, below a small heading."""

    title: str
    links: tuple[Link, ...]

    def __init__(self, title: str, *links: Link) -> None:
        super().__init__(title=title, links=links)


class Sidebar(Part):
    """The app's name, and links to its pages. The link to the open one is lit.

    *   The groups come after the other links.
    *   The button at its top folds it into a column of icons, and the app
        remembers that. A link without an icon or a picture then shows its
        first letter, and a second one if another such link starts the same.
    *   In a narrow window it starts folded, and opens over the page. On a
        phone, the links are tabs at the bottom instead.
    *   On a page that has no link of its own, `lit` is the page whose link is
        lit instead, with "" for the app's first page.
    """

    title: str
    links: tuple[Link, ...]
    groups: tuple[LinkGroup, ...]
    lit: str | None

    def __init__(
        self, title: str, *links: Link | LinkGroup, lit: str | None = None
    ) -> None:
        super().__init__(
            title=title,
            links=tuple(each for each in links if isinstance(each, Link)),
            groups=tuple(each for each in links if isinstance(each, LinkGroup)),
            lit=lit,
        )
        grouped = (link for group in self.groups for link in group.links)
        pages = {link.page for link in (*self.links, *grouped)}
        if lit is not None and lit not in pages:
            message = f"{title!r} has no link to {lit!r}"
            raise ValueError(message)


class Message(Part):
    """A text over the page, which stays until a button is pressed."""

    text: str
    buttons: tuple[Button | CopyButton, ...]
    kind: Literal["normal", "good", "warning", "error"]

    def __init__(
        self,
        text: str,
        *buttons: Button | CopyButton,
        kind: Literal["normal", "good", "warning", "error"] = "normal",
    ) -> None:
        super().__init__(text=text, buttons=buttons, kind=kind)


class Question(Part):
    """Something over the page that the user must answer first.

    Its parts say what it is about, and have the buttons that answer it. While
    the app's page has it, the rest of the page cannot be used. If it has
    `on_cancel`, Escape is an answer too.

    Give a text box in it a button. Without one, a press of any other button
    also sends the text, because the user leaves the box for it.
    """

    part: Literal["question"] = "question"
    title: str
    parts: tuple[SerializeAsAny[Part], ...]
    on_cancel: OnPress | None

    def __init__(
        self,
        title: str,
        *rows: Row,
        on_cancel: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(title=title, parts=lines(rows), on_cancel=on_cancel)


class Search(Part):
    """A search box over the page.

    `options` is a dict from the id of each thing that can be found to its
    text. The id of the one that the user picks goes to `on_choose`. Escape,
    or a click next to the box, calls `on_cancel`.
    """

    part: Literal["search"] = "search"
    label: str
    options: tuple[tuple[str, str], ...]
    on_choose: OnText
    on_cancel: OnPress

    def __init__(
        self,
        label: str,
        options: Mapping[str, str],
        *,
        on_choose: Callable[[str], None],
        on_cancel: Callable[[], None],
    ) -> None:
        super().__init__(
            label=label,
            options=tuple(options.items()),
            on_choose=on_choose,
            on_cancel=on_cancel,
        )


def _keys_in(value: object) -> Iterable[str]:
    if isinstance(value, tuple):
        for each in value:
            yield from _keys_in(each)
    elif isinstance(value, Part):
        if isinstance(value, Button | TextBox) and value.key is not None:
            yield value.key
        for _, field in value:
            yield from _keys_in(field)


def _normal(key: str) -> str:
    # The web page also ignores the order of the modifiers, upper case, and
    # whether a sign needs Shift.
    name = key.removesuffix("+").rpartition("+")[2] or "+"
    sign = re.fullmatch(r"[^a-zA-Z]", name) is not None
    modifiers = ("Alt", "Mod") if sign else ("Alt", "Mod", "Shift")
    used = [each for each in modifiers if f"{each}+" in key]
    return "+".join((*used, name.lower()))


class Page(Part):
    """One screen of an app.

    *   Parts that are in no section share a card.
    *   The parts given as `top` are in the header, next to the title.
    *   `sidebar` has links to the app's pages. Give each page the same one.
    *   A frame given as `fill` fills the window, below a bar with the title and
        the other parts.
    *   A section given as `side` is a side panel. On a phone it is below the
        rest.
    *   `keys` is a dict from keys to functions, as in
        `{"Delete": self.delete, "Mod+k": self.find}`. Mod is Command on a Mac,
        and Control elsewhere. Alt is Option on a Mac, and there it needs a
        letter or a digit. Two uses of one key on a page are an error.
        The names of the keys are those of the browser, such as "ArrowUp", but
        the space bar is "Space". They also work in a frame, and not while the
        user types in a text box.
    *   `over` is a question or a search box over the page.
    *   A `wide` page may be up to 1280 pixels wide, so that a table with many
        columns fits. It has no effect with `fill`, which has the whole window.
    """

    title: str
    parts: tuple[SerializeAsAny[Part], ...]
    top: tuple[SerializeAsAny[Part], ...]
    sidebar: Sidebar | None
    fill: Frame | None
    side: Section | None
    keys: tuple[tuple[Key, OnPress], ...]
    over: Question | Search | None
    wide: bool

    def __init__(  # ruff: ignore[too-many-parameters]  # most have names
        self,
        title: str,
        *rows: Row,
        top: tuple[Part, ...] = (),
        sidebar: Sidebar | None = None,
        fill: Frame | None = None,
        side: Section | None = None,
        keys: Mapping[str, Callable[[], None]] | None = None,
        over: Question | Search | None = None,
        wide: bool = False,
    ) -> None:
        super().__init__(
            title=title,
            parts=lines(rows),
            top=top,
            sidebar=sidebar,
            fill=fill,
            side=side,
            keys=tuple((keys or {}).items()),
            over=over,
            wide=wide,
        )
        # While `over` is there, the keys of the rest do nothing.
        used = [key for key, _ in self.keys]
        used += _keys_in((self.parts, self.top, self.side))
        seen: set[str] = set()
        for key in used:
            if _normal(key) in seen:
                message = f"Two things on the page use the key {key}"
                raise ValueError(message)
            seen.add(_normal(key))
