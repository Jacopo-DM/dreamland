"""An app for browser tests, with every kind of text."""

from functools import partial
from typing import get_args, override

from dreamland import (
    Button,
    Choice,
    Code,
    Field,
    Link,
    LocalApp,
    Number,
    Page,
    Panel,
    Part,
    Post,
    Section,
    Status,
    Text,
    TextBox,
)
from dreamland.parts.texts import TextKind


class Kinds(LocalApp):
    """Every kind of text, in a card of each colour."""

    @override
    def page(self) -> Page:
        kinds = get_args(type(self).show.__annotations__["kind"])
        return Page(
            "Kinds",
            tuple(Number(f"Number {n}", str(n)) for n in range(5)),
            *(Section(f"Use {n}", *self.parts()) for n in range(5)),
            Section("Read", *self.parts(), kind="read"),
            tuple(
                Button(f"Show {kind}", partial(self.show, kind, kind=kind))
                for kind in kinds
            ),
        )

    def parts(self) -> list[Part | tuple[Part, ...]]:
        statuses = tuple(
            Status(f"{kind} status", kind=kind)
            for kind in get_args(Status.model_fields["kind"].annotation)
        )
        texts = [
            Text(f"{kind} text", kind=kind)
            for kind in get_args(TextKind.__value__)
        ]
        buttons = tuple(
            Button(f"{kind} button", self.save, kind=kind)
            for kind in get_args(Button.model_fields["kind"].annotation)
        )
        choices = [
            Choice(
                kind,
                (f"{kind} on", f"{kind} off"),
                chosen=f"{kind} on",
                on_choose=self.take,
                kind=kind,
            )
            for kind in get_args(Choice.model_fields["kind"].annotation)
        ]
        return [
            statuses,
            *texts,
            buttons,
            *choices,
            Panel("Panel", statuses, *texts),
            Panel("Warning", kind="warning"),
            Link("Link"),
            Code("# A comment\ndef half(): return 'x', 12"),
            Post("Anna", Text("A post"), time="9:41"),
            Field("Field", TextBox("Box", on_enter=self.take), error="Wrong"),
        ]

    def save(self) -> None:
        """Do nothing."""

    def take(self, _: str) -> None:
        """Do nothing."""
