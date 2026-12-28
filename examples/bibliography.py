"""A review of doubtful references, which are made up.

Nothing here uses the internet: each wait stands in for a lookup.
Run it with: uv run dreamland run examples/bibliography.py.
"""

import time
from functools import partial
from pathlib import Path
from typing import Literal, override

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, TypeAdapter

from dreamland import (
    Button,
    Choice,
    Empty,
    Heading,
    Loading,
    LocalApp,
    Page,
    Part,
    Question,
    Row,
    Section,
    Status,
    Table,
    Text,
    TextBox,
)

DATA = Path(__file__).with_suffix("") / "data.json"
WAIT = 0.5
MOST_KEYS = 5


class Facts(BaseModel):
    """Base for what the data holds."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class Reference(Facts):
    title: str
    authors: str
    year: str
    venue: str
    volume: str
    number: str
    pages: str
    doi: str


class Found(Facts):
    """What a registry holds for an entry."""

    source: str
    score: float
    reference: Reference


class Entry(Facts):
    """One reference in which the checker found something wrong."""

    key: str
    status: Literal["conflict", "no_doi"]
    detail: str
    # Whether it passes when the user checks it again.
    passes: bool
    reference: Reference
    records: tuple[Found, ...]


class Decision(Facts):
    """What the user did with an entry."""

    reference: Reference
    resolved: bool


ENTRIES = {
    entry.key: entry
    for entry in TypeAdapter(list[Entry]).validate_json(DATA.read_text("utf-8"))
}


def comparison(entry: Reference, record: Reference | None) -> Table:
    mine = entry.model_dump()
    theirs = mine if record is None else record.model_dump()
    rows = []
    for name, value in mine.items():
        other = theirs[name]
        same = value.casefold() == other.casefold()
        rows.append((
            Text(name, kind="quiet"),
            Text(value, kind="normal" if same else "error", as_typed=True),
            Text(
                "" if record is None else other,
                kind="normal" if same else "warning",
                as_typed=True,
            ),
        ))
    return Table("Comparison", ["Field", "Entry", "Record"], rows)


class Bibliography(LocalApp):
    decisions: dict[str, Decision] = Field(default_factory=dict)

    # Empty when there are no entries.
    _key: str = PrivateAttr(default_factory=lambda: next(iter(ENTRIES), ""))
    # None while they are looked up.
    _records: tuple[Found, ...] | None = PrivateAttr(default=None)
    _record: int = PrivateAttr(default=0)
    _lookups: int = PrivateAttr(default=0)
    _editing: Literal["doi", "title"] | None = PrivateAttr(default=None)

    @override
    def model_post_init(self, context: object) -> None:
        if ENTRIES:
            self.choose(self._key)

    @override
    def page(self) -> Page:
        if not ENTRIES:
            return Page("Bibliography", Empty("No references to check"))
        left = len(ENTRIES) - sum(map(self.is_resolved, ENTRIES))
        after = (self._record + 1) % len(self._records or (None,))
        numbers = range(1, MOST_KEYS + 1)
        return Page(
            "Bibliography",
            (
                Section(
                    "Entries",
                    Table(
                        "Entries",
                        ["Key", "Status", "Title"],
                        {
                            key: (
                                key,
                                self.status(key),
                                Text(self.reference(key).title, as_typed=True),
                            )
                            for key in ENTRIES
                        },
                        chosen=self._key,
                        on_choose=self.choose,
                    ),
                ),
                Section("Entry", *self.details(), wide=True),
            ),
            top=(Text(f"{left} of {len(ENTRIES)} left", kind="quiet"),),
            keys={
                "c": partial(self.pick, after),
                **{str(n): partial(self.pick, n - 1) for n in numbers},
            },
            over=self.question(),
        )

    def details(self) -> list[Row]:
        record = (
            self._records[self._record].reference if self._records else None
        )
        return [
            (Heading(self._key), self.status(self._key)),
            Text(ENTRIES[self._key].detail),
            self.choice(),
            comparison(self.reference(self._key), record),
            (
                Button(
                    "Use this record",
                    self.use,
                    kind="main",
                    enabled=record is not None,
                    key="u",
                ),
                Button("Approve as it is", self.approve, key="a"),
                Button("Next entry", self.next_entry, key="n"),
            ),
            (
                Button("Edit DOI", partial(self.edit, "doi"), key="d"),
                Button("Edit title", partial(self.edit, "title"), key="t"),
                Button("Check again", self.check, key="v"),
            ),
        ]

    def choice(self) -> Part:
        if self._records is None:
            return Loading("Looking up records")
        if not self._records:
            return Text("No records found.", kind="quiet")
        texts = [
            f"{found.source}, {found.score:.2f}: {found.reference.title}"
            f" ({found.reference.year})"
            for found in self._records
        ]
        return Choice(
            "Records",
            {str(index): text for index, text in enumerate(texts)},
            chosen=str(self._record),
            on_choose=lambda index: self.pick(int(index)),
        )

    def status(self, key: str) -> Status:
        if self.is_resolved(key):
            return Status("by hand", kind="good")
        if ENTRIES[key].status == "conflict":
            return Status("conflict", kind="error")
        return Status("no DOI", kind="warning")

    def question(self) -> Question | None:
        if self._editing is None:
            return None
        name = {"doi": "DOI", "title": "title"}[self._editing]
        return Question(
            f"Edit the {name} of {self._key}",
            TextBox(
                name,
                text=self.reference(self._key).model_dump()[self._editing],
                button="Save",
                on_enter=self.save,
            ),
            Button("Cancel", partial(self.edit, None)),
            on_cancel=partial(self.edit, None),
        )

    def reference(self, key: str) -> Reference:
        if key in self.decisions:
            return self.decisions[key].reference
        return ENTRIES[key].reference

    def is_resolved(self, key: str) -> bool:
        return key in self.decisions and self.decisions[key].resolved

    def choose(self, key: str) -> None:
        self._key = key
        self._records = None
        self._record = 0
        self._lookups += 1
        self.in_background(partial(self.look_up, key, self._lookups))

    def look_up(self, key: str, lookup: int) -> None:
        time.sleep(WAIT)
        with self.change():
            # The user may have chosen another entry.
            if lookup == self._lookups:
                self._records = ENTRIES[key].records

    def pick(self, index: int) -> None:
        if self._records and index < len(self._records):
            self._record = index

    def next_entry(self, *buttons: Button) -> None:
        keys = list(ENTRIES)
        start = keys.index(self._key) + 1
        for key in keys[start:] + keys[:start]:
            if not self.is_resolved(key):
                self.choose(key)
                return
        self.show("Everything is resolved.", *buttons, kind="good")

    def use(self) -> None:
        if self._records:
            reference = self._records[self._record].reference
            self.in_background(partial(self.fetch, self._key, reference))

    def fetch(self, key: str, reference: Reference) -> None:
        time.sleep(WAIT)
        with self.change():
            self.resolve(key, reference, f"{key}: using {reference.doi}")

    def approve(self) -> None:
        key = self._key

        def reopen() -> None:
            # The user may have edited the entry since, so its texts stay.
            self.decisions[key] = Decision(
                reference=self.reference(key), resolved=False
            )
            # Stay if the user is editing an entry.
            if self._editing is None:
                self.choose(key)

        # An entry that was settled before has nothing to undo.
        buttons = () if self.is_resolved(key) else (Button("Undo", reopen),)
        text = f"{key}: approved by hand"
        self.resolve(key, self.reference(key), text, *buttons)

    def check(self) -> None:
        self.in_background(partial(self.check_again, self._key))

    def check_again(self, key: str) -> None:
        time.sleep(WAIT)
        with self.change():
            entry = ENTRIES[key]
            if entry.passes:
                reference = entry.records[0].reference
                self.resolve(key, reference, f"{key}: verified")
            else:
                self.show(f"{key}: {entry.detail}", kind="warning")

    def resolve(
        self, key: str, reference: Reference, text: str, *buttons: Button
    ) -> None:
        self.decisions[key] = Decision(reference=reference, resolved=True)
        self.show(text, *buttons, kind="good")
        # Stay if the user has gone to another entry, or is editing this one.
        if key == self._key and self._editing is None:
            self.next_entry(*buttons)

    def edit(self, field: Literal["doi", "title"] | None) -> None:
        self._editing = field

    def save(self, text: str) -> None:
        # A question is open in every tab, and another one may have closed it.
        if self._editing is None:
            return
        reference = self.reference(self._key).model_copy(
            update={self._editing: text.strip()}
        )
        self.decisions[self._key] = Decision(
            reference=reference, resolved=False
        )
        self._editing = None
        self.choose(self._key)
