"""Every part of the look, laid out as look 237 of docs/looks.html.

Run it with: uv run dreamland run examples/look.py.
"""

from collections.abc import Mapping
from functools import partial
from typing import Literal, override

import pydantic

from dreamland import (
    BarChart,
    Bullets,
    Button,
    Checkbox,
    Choice,
    Code,
    Dropdown,
    Empty,
    Field,
    Heading,
    LineChart,
    Link,
    LinkGroup,
    List,
    Loading,
    LocalApp,
    Menu,
    Number,
    Outline,
    Page,
    Post,
    ProgressBar,
    Question,
    Record,
    Section,
    Sidebar,
    Slider,
    Status,
    Table,
    Text,
    TextBox,
    Twig,
    UserError,
)

CODE = """# Two parts on a page
from dreamland import App, Button, Page


class Books(App):
    count: int = 0

    def add(self) -> None:
        self.count += 1

    def page(self) -> Page:
        return Page("Books", Button("Add a book", self.add))"""

DONE = {
    "Day": (("Morning", "Noon", "Evening"), (1, 3, 4), (2, 2, 1)),
    "Week": (
        ("Mon", "", "Wed", "", "Fri", "", "Sun"),
        (1.5, 3.5, 3, 7.5, 9, 12, 13.5),
        (5.5, 7, 5, 5, 6.5, 4.5, 5.5),
    ),
    "Month": (("1", "8", "15", "22"), (12, 30, 41, 58), (20, 24, 19, 31)),
}

RUNS = (
    ("Build the index", "index-build", "Done", "412,000", "14 min"),
    ("Draw the chart", "chart", "Running", "96,300", "3 min"),
    ("Approve the spec", "none", "Waiting", "0", "0 min"),
    ("Fix the port check", "port-check", "Failed", "58,900", "6 min"),
)

PAGES = ("Projects", "Canvas", "Reading", "Settings")
RECENT = ("element_51", "budget_app", "reading_list")


def _state(text: str) -> Status:
    match text:
        case "Done" | "Passed":
            return Status(text, kind="good")
        case "Waiting" | "Review":
            return Status(text, kind="warning")
        case "Failed":
            return Status(text, kind="error")
        case _:
            return Status(text)


class Task(Record):
    title: str
    when: str
    done: bool = False

    def press(self) -> None:
        self.done = not self.done


class Look(LocalApp):
    tasks: list[Task] = pydantic.Field(
        default_factory=lambda: [
            Task(title="Book the dentist", when="Tomorrow"),
            Task(title="Water the plants", when="Today"),
            Task(title="Reply to Anna", when="Done", done=True),
        ]
    )
    span: str = "Week"
    runs: str = "All runs"
    project: str = "Reading list"
    port: str = "80a5"
    model: str = "Opus"
    rate: float = 35
    notes: str = ""
    place: str = "here"
    automatic: bool = True
    twig: str = "Export to CSV"
    asks: bool = False
    search: str = ""

    def set(self, field: str, value: object) -> None:
        setattr(self, field, value)

    def ask(self) -> None:
        self.asks = True

    def keep(self) -> None:
        self.asks = False

    def add(self, title: str) -> None:
        if not title.strip():
            message = "Not saved. A task needs a name."
            raise UserError(message)
        self.tasks.append(Task(title=title.strip(), when="Today"))

    def say(
        self, text: str, kind: Literal["normal", "good", "warning"] = "normal"
    ) -> None:
        self.show(text, kind=kind)

    @override
    def page(self) -> Page:
        return Page(
            "Today",
            self.numbers(),
            (self.todo(), self.progress()),
            (self.agents(), self.outline()),
            (self.form(), self.reading()),
            (self.menu(), self.empty(), self.loading()),
            top=(
                TextBox(
                    "Search tasks", on_type=partial(self.set, "search"), key="/"
                ),
                Button("Export", partial(self.say, "Exported.", "good")),
                Button(
                    "New task",
                    partial(self.say, "Type it in the to-do app.", "warning"),
                    kind="main",
                ),
            ),
            sidebar=self.sidebar(),
            over=self.question() if self.asks else None,
        )

    @override
    def pages(self) -> Mapping[str, Page]:
        return {
            name: Page(
                name,
                Section(name, Empty("Nothing yet")),
                sidebar=self.sidebar(),
            )
            for name in (*PAGES, *RECENT)
        }

    def sidebar(self) -> Sidebar:
        left = sum(not task.done for task in self.tasks)
        return Sidebar(
            "Dreamland",
            Link("Today", note=str(left)),
            *(Link(name, name) for name in PAGES),
            LinkGroup("Recent", *(Link(name, name) for name in RECENT)),
        )

    def numbers(self) -> tuple[Number, ...]:
        done = sum(task.done for task in self.tasks)
        total = len(self.tasks)
        return (
            Number(
                "Tasks done",
                f"{done} of {total}",
                ProgressBar("Tasks done", done=done, total=max(total, 1)),
                icon="check",
            ),
            Number(
                "Training accuracy",
                "98.1%",
                Text("Up 0.4 since Monday", kind="good"),
                icon="trend",
            ),
            Number(
                "Tokens today",
                "1.9M",
                Text("Across 3 chats", kind="quiet"),
                icon="chat",
            ),
            Number(
                "Waiting on you",
                "2",
                Text("Oldest: 3 days", kind="warning"),
                icon="clock",
            ),
        )

    def todo(self) -> Section:
        return Section(
            "To-do app",
            TextBox(
                "New task", hint="Buy milk", button="Add", on_enter=self.add
            ),
            List({
                task.id: (
                    Checkbox(
                        task.title, checked=task.done, on_press=task.press
                    ),
                    Text(task.when, kind="quiet"),
                    Button(
                        f"Remove {task.title}",
                        partial(self.tasks.remove, task),
                        kind="remove",
                    ),
                )
                for task in self.tasks
                if self.search.casefold() in task.title.casefold()
            }),
            wide=True,
        )

    def progress(self) -> Section:
        marks, done, added = DONE[self.span]
        return Section(
            "Progress",
            Choice(
                "Time",
                tuple(DONE),
                chosen=self.span,
                on_choose=partial(self.set, "span"),
                kind="buttons",
            ),
            LineChart("Tasks", {"Done": done, "Added": added}, marks=marks),
            BarChart("Done each day", {"Mon": 4, "Tue": 6, "Wed": 3, "Thu": 8}),
            kind="read",
        )

    def agents(self) -> Section:
        shown = [row for row in RUNS if self.runs in {"All runs", row[2]}]
        return Section(
            "Jobs",
            Choice(
                "Runs",
                ("All runs", "Waiting", "Failed"),
                chosen=self.runs,
                on_choose=partial(self.set, "runs"),
                kind="tabs",
            ),
            Table(
                "Jobs",
                {
                    "Task": "text",
                    "Branch": "text",
                    "State": "text",
                    "Tokens": "number",
                    "Time": "number",
                },
                (
                    (
                        task,
                        Text(branch, kind="code"),
                        _state(state),
                        tokens,
                        time,
                    )
                    for task, branch, state, tokens, time in shown
                ),
            ),
            (
                Button("Main", partial(self.say, "Main"), kind="main"),
                Button("Normal", partial(self.say, "Normal")),
                Button("Quiet", partial(self.say, "Quiet"), kind="quiet"),
                Button("Delete", self.ask, kind="delete"),
                Button("Off", partial(self.say, "Off"), enabled=False),
            ),
            kind="read",
            wide=True,
        )

    def outline(self) -> Section:
        def twig(
            text: str, *twigs: Twig, state: str = "", quiet: bool = False
        ) -> Twig:
            return Twig(
                text,
                *twigs,
                status=_state(state) if state else None,
                quiet=quiet,
                selected=self.twig == text,
                on_press=partial(self.set, "twig", text),
            )

        return Section(
            "Tree of ideas",
            Outline(
                "Budget app",
                twig(
                    "Budget app",
                    twig(
                        "Export to CSV",
                        twig("One row per payment"),
                        twig("Dates as 2026-12-06"),
                        twig("Question: which currencies?", quiet=True),
                        state="Passed",
                    ),
                    twig("Import bank file", state="Review"),
                    twig("Monthly chart", state="Failed"),
                ),
            ),
        )

    def form(self) -> Section:
        wrong = (
            "" if self.port.isdecimal() else "A port is a number, such as 8061."
        )
        return Section(
            "Settings form",
            Field(
                "Project name",
                TextBox(
                    "Project name",
                    text=self.project,
                    on_enter=partial(self.set, "project"),
                ),
            ),
            Field(
                "Port",
                TextBox(
                    "Port", text=self.port, on_enter=partial(self.set, "port")
                ),
                error=wrong,
            ),
            Field(
                "Model",
                Dropdown(
                    "Model",
                    {"Opus": "Claude Opus", "Haiku": "Claude Haiku"},
                    chosen=self.model,
                    on_choose=partial(self.set, "model"),
                ),
            ),
            Field(
                "Learning rate",
                Slider(
                    "Learning rate",
                    self.rate,
                    on_change=partial(self.set, "rate"),
                ),
            ),
            Field(
                "Notes",
                TextBox(
                    "Notes",
                    hint="What is this project for?",
                    text=self.notes,
                    on_enter=partial(self.set, "notes"),
                    kind="lines",
                ),
            ),
            (
                Choice(
                    "Where to run",
                    {"here": "Run here", "server": "Run on the server"},
                    chosen=self.place,
                    on_choose=partial(self.set, "place"),
                ),
                Checkbox(
                    "Run automatically",
                    checked=self.automatic,
                    on_press=lambda: self.set("automatic", not self.automatic),
                    kind="switch",
                ),
            ),
        )

    @staticmethod
    def reading() -> Section:
        return Section(
            "Reading and code",
            Heading("Why the canvas draws only what you can see"),
            Text(
                "A graph of two thousand nodes is too much to draw sixty "
                "times a second, so the canvas skips every card outside the "
                "window."
            ),
            Text(
                "The quickest card to draw is the one nobody is looking at.",
                kind="quote",
            ),
            Bullets("Pan and zoom stay smooth.", "Hidden nodes still run."),
            Code(CODE),
            Post(
                "You",
                Text("Make the tree open on the failed test."),
                time="14:02",
            ),
            Post(
                "Claude",
                Text("Done. All 41 tests pass."),
                time="14:05",
            ),
            kind="read",
            wide=True,
        )

    def menu(self) -> Section:
        return Section(
            "Menu and keys",
            Menu(
                "Node",
                Button("Add node", partial(self.say, "Added"), key="a"),
                Button("Rename", partial(self.say, "Renamed"), key="F2"),
                Button("Duplicate", partial(self.say, "Copied"), key="Mod+d"),
                Button(
                    "Delete",
                    self.ask,
                    key="Backspace",
                    kind="delete",
                ),
            ),
        )

    def empty(self) -> Section:
        return Section(
            "Empty",
            Empty(
                "No books yet",
                Text("Books that you add show up here.", kind="quiet"),
                Button("Add a book", partial(self.say, "Added", "good")),
            ),
            kind="read",
        )

    @staticmethod
    def loading() -> Section:
        return Section("Loading", Loading("Loading the books"), kind="read")

    def question(self) -> Question:
        def delete() -> None:
            self.tasks.clear()
            self.keep()

        return Question(
            "Delete all tasks?",
            Text("You cannot undo this.", kind="quiet"),
            (
                Button("Keep them", self.keep),
                Button("Delete", delete, kind="delete"),
            ),
            on_cancel=self.keep,
        )
