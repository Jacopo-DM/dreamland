"""One example of each part. `docs/parts.md` is made from it.

Run it with: uv run dreamland run examples/gallery.py.
"""

from collections.abc import Mapping
from datetime import date
from functools import partial
from typing import override

from pydantic import PrivateAttr

from dreamland import (
    AreaChart,
    BarChart,
    Branch,
    Bullets,
    Button,
    Checkbox,
    Choice,
    Code,
    CopyButton,
    CropBox,
    DateBox,
    Dropdown,
    Empty,
    Field,
    Fold,
    Frame,
    Grid,
    Heading,
    LineChart,
    Link,
    LinkGroup,
    List,
    Loading,
    LocalApp,
    Menu,
    Number,
    NumberBox,
    OpenButton,
    OpenPictureButton,
    Outline,
    Page,
    PaintBox,
    Panel,
    Part,
    Pdf,
    Picture,
    Plot,
    PlotLine,
    Post,
    ProgressBar,
    ProgressRing,
    Question,
    SaveButton,
    Search,
    Section,
    Sidebar,
    Slider,
    Status,
    Table,
    Text,
    TextBox,
    Tree,
    Twig,
)


class Gallery(LocalApp):
    title: str = "Dune"
    cover: str = "Soft"
    stars: float = 4
    length: float = 412
    due: date = date(2026, 5, 3)
    read: bool = False
    chapters: int = 3
    book: str = "dune"
    crop: tuple[int, int, int, int] = (110, 20, 310, 170)
    # What is over the page: "question", "search" or nothing.
    over: str = ""
    # A red band and a green one, on a picture of 320 by 180 pixels.
    _paint: bytes = PrivateAttr(
        default=(bytes([1]) * 90 + bytes(140) + bytes([2]) * 90) * 180
    )

    # --- The pages --- #

    @override
    def page(self) -> Page:
        return self.draw("Pages")

    @override
    def pages(self) -> Mapping[str, Page]:
        books = (each for each in self._pages() if isinstance(each, Page))
        return {name: self.draw(name) for name in self.groups()} | {
            "Books": next(books)
        }

    def draw(self, group: str) -> Page:
        first, *others = self.groups()
        links = (Link(first), *(Link(each, each) for each in others))
        over = None
        for part in self._pages():
            if isinstance(part, Question | Search) and part.part == self.over:
                over = part
        return Page(
            group,
            *map(self.card, self.groups()[group]),
            sidebar=Sidebar("All parts", *links),
            over=over,
        )

    def card(self, part: Part) -> Part:
        name = type(part).__name__
        if isinstance(part, Section | Number):
            return part
        if isinstance(part, Question | Search):
            part = Button("Show it", partial(self.open, part.part))
        elif isinstance(part, Page):
            part = Link("Show it", "Books")
        return Section(name, part)

    # --- What the user can do --- #

    def open(self, name: str) -> None:
        self.over = name

    def close(self) -> None:
        self.over = ""

    def save(self) -> None:
        self.show("Saved.", kind="good")

    def pick(self, book: str) -> None:
        self.book = book
        self.close()

    def set_title(self, title: str) -> None:
        self.title = title

    def set_cover(self, cover: str) -> None:
        self.cover = cover

    def set_stars(self, stars: float) -> None:
        self.stars = stars

    def set_length(self, length: float) -> None:
        self.length = length

    def set_due(self, day: date) -> None:
        self.due = day

    def set_crop(self, left: int, top: int, right: int, bottom: int) -> None:
        self.crop = left, top, right, bottom

    def set_paint(self, paint: bytes) -> None:
        self._paint = paint

    def take_picture(self, name: str, content: bytes) -> None:
        self.show(f"{name} has {len(content):,} bytes.")

    def press_line(self, line: int) -> None:
        self.show(f"You pressed line {line}.")

    # --- The examples --- #

    def groups(self) -> dict[str, tuple[Part, ...]]:
        return {
            "Pages": self._pages(),
            "Buttons": self._buttons(),
            "Forms": self._forms(),
            "Texts": self._texts(),
            "Numbers": self._numbers(),
            "Rows": self._rows(),
            "Files": self._files(),
        }

    def _pages(self) -> tuple[Part, ...]:
        return (
            Page(
                "Books",
                (Number("Read", "12"), Number("Waiting", "3")),
                Section("Now", Text("Dune, chapter 3 of 8")),
                top=(Button("New book", self.save, kind="main"),),
                sidebar=Sidebar(
                    "Library",
                    Link("Home"),
                    Link("Books", "Books", note="3"),
                    LinkGroup("Shelves", Link("Poems", "Texts", mark="good")),
                ),
                side=Section("Notes", Text("Who is Paul?")),
                keys={"Mod+s": self.save},
            ),
            Section(
                "Now",
                Text("Dune, chapter 3 of 8"),
                (Button("Read on", self.save), Button("Stop", self.save)),
            ),
            Panel("Late", Text("Give it back today."), kind="warning"),
            Grid(
                Panel("Poems", Text("12 books")),
                Panel("Novels", Text("31 books")),
                Panel("History", Text("8 books")),
                Panel("Travel", Text("5 books")),
                Panel("Cooking", Text("9 books")),
            ),
            Fold("Read before", Text("Emma"), Text("Ulysses"), count=2),
            Question(
                "Delete Dune?",
                Text("You cannot get it back."),
                (
                    Button("Delete", self.close, kind="delete"),
                    Button("Keep it", self.close),
                ),
                on_cancel=self.close,
            ),
            Search(
                "Find a book",
                {"dune": "Dune", "emma": "Emma", "ulysses": "Ulysses"},
                on_choose=self.pick,
                on_cancel=self.close,
            ),
        )

    def _buttons(self) -> tuple[Part, ...]:
        return (
            Button("Save", self.save, kind="main"),
            Menu(
                "More",
                Button("Save", self.save, key="s"),
                Button("Delete", self.save, kind="delete"),
            ),
            Link("Books", "Books", note="3"),
            CopyButton("Copy the title", self.title),
            SaveButton("Save the title", "title.txt", self.title),
            OpenButton("Open a file", self.set_title),
            OpenPictureButton("Open a picture", self.take_picture),
        )

    def _forms(self) -> tuple[Part, ...]:
        return (
            TextBox("Title", text=self.title, on_enter=self.set_title),
            Checkbox(
                "Read it",
                checked=self.read,
                on_change=partial(setattr, self, "read"),
                note="Until Friday",
            ),
            Dropdown(
                "Cover",
                ("Soft", "Hard"),
                chosen=self.cover,
                on_choose=self.set_cover,
            ),
            Choice(
                "Cover",
                ("Soft", "Hard"),
                chosen=self.cover,
                on_choose=self.set_cover,
                kind="buttons",
            ),
            Slider("Stars", self.stars, high=5, on_change=self.set_stars),
            NumberBox(
                "Pages",
                self.length,
                high=2000,
                on_change=self.set_length,
            ),
            DateBox(
                "Due back",
                self.due,
                earliest=date(2026, 1, 1),
                latest=date(2026, 12, 31),
                on_change=self.set_due,
            ),
            Field(
                "Title",
                TextBox("Title", text=self.title, on_enter=self.set_title),
                error="You already have this book.",
            ),
        )

    def _texts(self) -> tuple[Part, ...]:
        return (
            Text("The desert planet is called Arrakis."),
            Heading("Chapter 3"),
            Bullets("Sand", "Worms", "Spice"),
            Code(
                "pages = 412\nprint(pages / 8)",
                on_line=self.press_line,
                marks={2: "good"},
            ),
            Post("Anna", Text("I liked the worms."), time="9:41"),
            Status("Waiting", kind="warning"),
            Empty("No books yet", Button("Add one", self.save)),
            Loading("Looking for books"),
        )

    def _numbers(self) -> tuple[Part, ...]:
        return (
            Number("Books read", "12", icon="check"),
            ProgressBar("Chapters read", done=self.chapters, total=8),
            ProgressRing("Chapters read", done=self.chapters, total=8),
            AreaChart("Pages a day", (10, 14, 12, 25, 31, 28, 40)),
            LineChart(
                "Pages a day",
                {"Me": (10, 25, 31, 40), "Anna": (20, 18, 22, 19)},
                marks=("Mon", "Tue", "Wed", "Thu"),
            ),
            BarChart("Pages", {"Dune": 412, "Emma": 474, "Ulysses": 730}),
            Plot(
                "Reading speed",
                (1, 2, 3, 4, 5, 6),
                (
                    PlotLine(
                        "Me",
                        (21, 24, 23, 28, 31, 30),
                        low=(18, 21, 20, 25, 27, 26),
                        high=(24, 27, 26, 31, 35, 34),
                        band="slowest to fastest day",
                    ),
                    PlotLine("Anna", (30, 29, 32, 31, 33, 34)),
                ),
                x_label="week",
                y_label="pages an hour",
            ),
        )

    def _rows(self) -> tuple[Part, ...]:
        return (
            List((
                (Text("Dune"), Button("Delete", self.save, kind="remove")),
                (Text("Emma"), Button("Delete", self.save, kind="remove")),
            )),
            Table(
                "Books",
                {"Title": "text", "State": "text", "Pages": "number"},
                {
                    "dune": ("Dune", Status("Read", kind="good"), "412"),
                    "emma": ("Emma", Status("Waiting", kind="warning"), "474"),
                    "ulysses": ("Ulysses", Status("New"), "730"),
                },
                chosen=self.book,
                on_choose=self.pick,
            ),
            Outline(
                "Chapters",
                Twig(
                    "Part 1",
                    Twig("Arrakis", status=Status("Read", kind="good")),
                    Twig("The worm", on_press=self.save),
                ),
                Twig("Part 2", quiet=True),
            ),
            Tree(
                "Library",
                {
                    "dune": Branch(
                        "Dune",
                        Text("Chapter 3"),
                        done=self.chapters,
                        total=8,
                    ),
                    "emma": Branch("Emma", Text("Read"), done=5, total=5),
                },
                text="62%",
                note="8 of 13 chapters",
                done=8,
                total=13,
                selected="dune",
            ),
        )

    def _files(self) -> tuple[Part, ...]:
        return (
            Picture("Two cats", "cats.png"),
            Pdf("Notes on Dune", "notes.pdf", page=2),
            CropBox(
                "Two cats",
                "cats.png",
                size=(320, 180),
                crop=self.crop,
                on_change=self.set_crop,
            ),
            PaintBox(
                "Two cats",
                "cats.png",
                size=(320, 180),
                paint=self._paint,
                colours=("#ff0000", "#00c000"),
                colour=1,
                brush=20,
                on_change=self.set_paint,
            ),
            Frame(
                "Page in a frame",
                "index.html",
                text=self.title,
                on_message=self.set_title,
            ),
        )
