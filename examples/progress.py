"""How far some projects have come, with made-up numbers.

Run it with: uv run dreamland run examples/progress.py.
"""

from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Literal, override

from pydantic import BaseModel, ConfigDict

from dreamland import (
    AreaChart,
    Branch,
    Heading,
    Link,
    LinkGroup,
    List,
    LocalApp,
    Number,
    Page,
    Panel,
    ProgressBar,
    ProgressRing,
    Row,
    Section,
    Sidebar,
    Status,
    Text,
    Tree,
)

DATA = Path(__file__).with_suffix("") / "data.json"
ALL = "all"


def _chats(count: int) -> str:
    return "1 chat" if count == 1 else f"{count} chats"


class Facts(BaseModel):
    """Base for what the data holds."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class Task(Facts):
    id: str
    title: str
    status: Literal["done", "started", "next", "ready", "waiting"]
    chats: int
    tokens: str

    def label(self) -> Status:
        match self.status:
            case "done":
                return Status("done", kind="good")
            case "started":
                return Status("started")
            case "next":
                return Status("next", kind="main")
            case "ready":
                return Status("ready", kind="quiet")
            case "waiting":
                return Status("waiting", kind="warning")

    def row(self) -> tuple[Status | Text, ...]:
        row = (self.label(), Text(self.id, kind="quiet"), Text(self.title))
        if self.chats == 0:
            return row
        return (
            *row,
            Text(f"{_chats(self.chats)} · {self.tokens} tokens", kind="quiet"),
        )


class Subgoal(Facts):
    id: str
    title: str
    tasks: tuple[Task, ...]

    @property
    def done(self) -> int:
        return sum(task.status == "done" for task in self.tasks)

    def branch(self) -> Branch:
        return Branch(
            f"{self.id} {self.title}",
            *(
                [task.row() for task in self.tasks]
                or [(Text("No tasks yet.", kind="quiet"),)]
            ),
            done=self.done,
            total=len(self.tasks),
        )


class Goal(Facts):
    id: str
    title: str
    kind: str
    verdict: str
    measure: str = ""
    history: tuple[int, ...]
    done: int
    total: int
    subgoals: tuple[Subgoal, ...]

    def rows(self) -> Iterator[Row]:
        yield (
            ProgressRing(self.id, done=self.done, total=self.total),
            Heading(f"{self.id} {self.title}"),
            Text(self.kind, kind="quiet"),
            AreaChart(f"Done per day, {len(self.history)} days", self.history),
        )
        yield Text(" · ".join(filter(None, (self.verdict, self.measure))))
        # The first one with open work.
        open_ones = [
            each for each in self.subgoals if each.done < len(each.tasks)
        ]
        selected = next(
            (each.id for each in [*open_ones, *self.subgoals]), None
        )
        yield Tree(
            self.id,
            {each.id: each.branch() for each in self.subgoals},
            text=f"{self.done}/{self.total}",
            note="tasks done",
            selected=selected,
        )


class Folder(Facts):
    name: str
    last: str
    chats: int
    tokens: str
    old: str = ""
    next: str = ""
    started: tuple[str, ...] = ()
    waiting: tuple[str, ...] = ()
    loose: tuple[str, ...] = ()
    goals: tuple[Goal, ...]

    def section(self) -> Section:
        chats = f"{_chats(self.chats)} and {self.tokens} tokens in 24 hours"
        return Section(
            self.name,
            Text(f"last chat {self.last} · {chats}", kind="quiet"),
            *self.rows(),
            kind="read",
        )

    def rows(self) -> Iterator[Row]:
        if self.old:
            yield (Status("old", kind="warning"), Text(self.old))
            return
        yield (
            _panel("Next task", (self.next,) if self.next else ()),
            _panel("Started", self.started),
            _panel("Waiting on you", self.waiting, kind="warning"),
            _panel("Loose in git", self.loose, kind="warning"),
        )
        for goal in self.goals:
            yield from goal.rows()


def _panel(
    title: str,
    items: tuple[str, ...],
    kind: Literal["normal", "warning"] = "normal",
) -> Panel:
    if not items:
        return Panel(title, Text("nothing", kind="quiet"))
    return Panel(title, *map(Text, items), kind=kind)


class Quiet(Facts):
    name: str
    last: str
    done: int
    open: int
    verdict: str

    def row(self) -> Row:
        counts = f"{self.done} done, {self.open} open"
        return (
            Text(self.name),
            Text(f"last chat {self.last}", kind="quiet"),
            Text(counts, kind="quiet"),
            Text(self.verdict),
        )


class Everything(Facts):
    now: str
    machine: str
    folders: tuple[Folder, ...]
    quiet: tuple[Quiet, ...]


class Progress(LocalApp):
    _facts: Everything = Everything.model_validate_json(DATA.read_bytes())

    @override
    def page(self) -> Page:
        facts = self._facts
        return Page(
            f"Progress · {facts.machine}",
            self.numbers(),
            *(folder.section() for folder in facts.folders),
            top=(Text(f"Made-up numbers · {facts.now}", kind="quiet"),),
            sidebar=self.sidebar(),
        )

    def sidebar(self) -> Sidebar:
        facts = self._facts
        return Sidebar(
            "Projects",
            Link("Progress"),
            Link("All folders", ALL, note=str(len(facts.quiet))),
            LinkGroup(
                "Last 24 hours",
                *(Link(each.name, each.name) for each in facts.folders),
            ),
        )

    def numbers(self) -> tuple[Number, ...]:
        folders = self._facts.folders
        goals = [goal for folder in folders for goal in folder.goals]
        done = sum(goal.done for goal in goals)
        total = sum(goal.total for goal in goals)
        started = sum(len(folder.started) for folder in folders)
        waiting = sum(len(folder.waiting) for folder in folders)
        return (
            Number(
                "Tasks done",
                f"{done} of {total}",
                ProgressBar("Tasks done", done=done, total=max(total, 1)),
                icon="check",
            ),
            Number("Started", str(started), icon="trend"),
            Number(
                "Chats in 24 hours",
                str(sum(folder.chats for folder in folders)),
                icon="chat",
            ),
            Number("Waiting on you", str(waiting), icon="clock"),
        )

    @override
    def pages(self) -> Mapping[str, Page]:
        quiet = List(each.row() for each in self._facts.quiet)
        none = "No chat in the last 24 hours"
        sidebar = self.sidebar()
        return {
            ALL: Page(
                "All folders",
                Section(none, quiet, kind="read"),
                sidebar=sidebar,
            ),
            **{
                folder.name: Page(
                    folder.name, folder.section(), sidebar=sidebar
                )
                for folder in self._facts.folders
            },
        }
