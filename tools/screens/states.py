"""An app with every state of the parts, and texts that are hard to show.

`capture.py` takes pictures of it. To open it, run this:
uv run dreamland run tools/screens/states.py
"""

import time
from collections.abc import Mapping
from datetime import date
from functools import partial
from io import BytesIO
from typing import get_args, override

from PIL import Image

from dreamland import (
    BarChart,
    Button,
    Checkbox,
    Choice,
    DateBox,
    Dropdown,
    Empty,
    Field,
    Fold,
    Heading,
    Link,
    LinkGroup,
    List,
    Loading,
    LocalApp,
    Menu,
    Number,
    NumberBox,
    Page,
    Panel,
    Part,
    Picture,
    ProgressBar,
    Section,
    Sidebar,
    Slider,
    Status,
    StatusKind,
    Table,
    Text,
    TextBox,
    TextKind,
)

NAMES = (
    "Aleksandra Wiśniewska-Kowalczyk",
    "Christopher Alexander Montgomery III",
    "J",
    "Đặng Thị Ngọc Hân",
    "王秀英",
    "نور الهدى عبد الرحمن",
    "👩🏽‍💻 Priya",
    "J",
)
EMAIL = "aleksandra.wisniewska-kowalczyk@international-university.example"
PICTURE = "IMG_20250914_183022_HDR_portrait_edited_edited.HEIC"
UNBROKEN = (
    EMAIL,
    PICTURE,
    "3f2504e0-4f89-11d3-9a0c-0305e82c3301",
    "https://example.com/a/very/long/path/that/never/ends?with=a&query=too",
)
MARKS = "<b>bold</b> &amp; **stars** `code`"
LONG = "The report covers the third quarter and lists each change. " * 34
LONG_BUTTON = "Benachrichtigungseinstellungen"
LONG_STATUS = "Invitation expired 12 days ago"
NUMBERS = ("0", "1", "1,284", "1,000,000", "-42.5", "12,345,678.90", "142%")
MANY = 1000
SIZES = {"Wide": (4000, 200), "Tall": (200, 4000)}
BUTTON_KINDS = get_args(Button.model_fields["kind"].annotation)
MESSAGE_KINDS = get_args(LocalApp.show.__annotations__["kind"])


def _picture(size: tuple[int, int]) -> bytes:
    file = BytesIO()
    Image.linear_gradient("L").resize(size).save(file, "PNG")
    return file.getvalue()


def _pictures() -> tuple[Part, ...]:
    return (
        *(
            Section(name, Picture(name, _picture(size)))
            for name, size in SIZES.items()
        ),
        Section("Broken", Picture("The cover of Dune", "no-such-file.png")),
        Section(
            "Small ones",
            tuple(
                Picture(name, _picture(size), kind="small")
                for name, size in SIZES.items()
            ),
        ),
    )


class States(LocalApp):
    """The parts in every state."""

    @override
    def page(self) -> Page:
        return self._draw("Controls", *self._controls())

    @override
    def pages(self) -> Mapping[str, Page]:
        return {
            "Texts": self._draw("Texts", *self._texts()),
            "Waiting": self._draw("Waiting", *self._waiting()),
            "Many": self._draw("Many", *self._many()),
            "Pictures": self._draw("Pictures", *_pictures()),
            "Nothing": self._draw("Nothing"),
        }

    def _draw(self, title: str, *parts: Part | tuple[Part, ...]) -> Page:
        return Page(
            title,
            *parts,
            top=(Button("Save", self.press, kind="main"),),
            sidebar=Sidebar(
                "States",
                Link("Controls", note="0"),
                *(Link(name, name) for name in ("Texts", "Waiting", "Many")),
                LinkGroup("People", *(Link(name, "Nothing") for name in NAMES)),
            ),
        )

    def _controls(self) -> tuple[Part | tuple[Part, ...], ...]:
        return (
            Section(
                "Buttons",
                tuple(
                    Button(kind.capitalize(), self.press, kind=kind)
                    for kind in BUTTON_KINDS
                ),
                tuple(
                    Button(
                        f"{kind.capitalize()} off",
                        self.press,
                        kind=kind,
                        enabled=False,
                    )
                    for kind in BUTTON_KINDS
                ),
                (
                    Menu(
                        "Menu",
                        Button("Rename", self.press, key="r"),
                        Button("Move", self.press, enabled=False),
                        Button("Delete", self.press, kind="delete"),
                    ),
                    Link("Link", "Texts"),
                ),
                tuple(
                    Button(
                        f"Say {kind}",
                        partial(
                            self.show, f"Not saved. {UNBROKEN[3]}", kind=kind
                        ),
                    )
                    for kind in MESSAGE_KINDS
                ),
            ),
            Section(
                "Choices",
                *(
                    Checkbox(
                        f"{kind} {'on' if checked else 'off'}",
                        checked=checked,
                        on_change=self.tick,
                        kind=kind,
                    )
                    for kind in ("task", "choice", "switch")
                    for checked in (True, False)
                ),
                *(
                    Choice(
                        kind,
                        ("One", "Two", "Three"),
                        chosen="One",
                        on_choose=self.take,
                        kind=kind,
                    )
                    for kind in ("list", "buttons", "tabs", "boxes")
                ),
            ),
            Section(
                "Fields",
                Field("Empty", TextBox("Empty", on_enter=self.take)),
                Field(
                    "Filled", TextBox("Filled", text="Dune", on_type=self.take)
                ),
                Field(
                    "Wrong",
                    TextBox("Wrong", text="80a5", on_enter=self.take),
                    error="A port is a number, such as 8061.",
                ),
                Field(
                    "Lines",
                    TextBox(
                        "Lines", text=MARKS, on_type=self.take, kind="lines"
                    ),
                ),
                Field(
                    "Dropdown",
                    Dropdown(
                        "Dropdown",
                        ("Soft", "Hard"),
                        chosen="Soft",
                        on_choose=self.take,
                    ),
                ),
                Field("Slider", Slider("Slider", 35, on_change=self.slide)),
                Field(
                    "Number",
                    NumberBox("Number", 0, high=10, on_change=self.slide),
                ),
                Field(
                    "Date",
                    DateBox(
                        "Date", date(2026, 12, 30), on_change=self.pick_day
                    ),
                ),
            ),
        )

    def _texts(self) -> tuple[Part | tuple[Part, ...], ...]:
        return (
            tuple(Number(EMAIL, number) for number in NUMBERS),
            Section(PICTURE, *map(Text, UNBROKEN), Text(MARKS), Text(LONG)),
            (
                Section(
                    "Kinds",
                    Heading("Heading"),
                    *(
                        Text(f"{kind} text", kind=kind)
                        for kind in get_args(TextKind.__value__)
                    ),
                ),
                Section(
                    "States",
                    *(
                        Status(kind, kind=kind)
                        for kind in get_args(StatusKind.__value__)
                    ),
                    Status(LONG_STATUS, kind="warning"),
                    Button(LONG_BUTTON, self.press),
                    Panel(EMAIL, Text("Panel"), kind="warning"),
                ),
            ),
            Section(
                "People",
                Table(
                    "People",
                    {"Name": "wide", "State": "text", "Paid": "number"},
                    [
                        (name, Status(LONG_STATUS, kind="warning"), number)
                        for name, number in zip(NAMES, NUMBERS, strict=False)
                    ],
                ),
                BarChart(
                    "Paid",
                    dict(zip(NAMES[:7], (0, 1, 1284, 3, 9, 7, 5), strict=True)),
                ),
            ),
        )

    def _waiting(self) -> tuple[Part | tuple[Part, ...], ...]:
        return (
            Section(
                "Buttons that work for two seconds",
                tuple(
                    Button(kind.capitalize(), partial(time.sleep, 2), kind=kind)
                    for kind in BUTTON_KINDS
                ),
            ),
            Section("Loading", Loading("Loading the books")),
            Section("Working", ProgressBar("Copied", done=None, total=8)),
            Section(
                "Empty",
                Empty(
                    "No books yet",
                    Text("Books that you add show up here.", kind="quiet"),
                    Button("Add a book", self.press),
                ),
            ),
            Section("Empty list", List(())),
            Section("Folded", Fold("Read before", Text("Emma"), count=0)),
        )

    def _many(self) -> tuple[Part, ...]:
        return (
            Section("One row", List([(Text(NAMES[0]),)])),
            Section(
                "A thousand rows",
                List([
                    (
                        Text(f"{NAMES[n % len(NAMES)]} {n}"),
                        Button("Delete", self.press, kind="remove"),
                    )
                    for n in range(MANY)
                ]),
            ),
        )

    def press(self) -> None:
        """Do nothing."""

    def tick(self, checked: bool) -> None:  # ruff: ignore[boolean-annotated-positional-parameter]  # a Checkbox calls it so
        """Do nothing."""

    def take(self, _: str) -> None:
        """Do nothing."""

    def slide(self, _: float) -> None:
        """Do nothing."""

    def pick_day(self, _: date) -> None:
        """Do nothing."""
