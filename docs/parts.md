# Parts

<!-- tests/parts_page.py makes this file from examples/gallery.py. -->

An app's page is made of parts, such as buttons and charts. Each part has an
example and a picture below. To try them all, run
`uv run dreamland run examples/gallery.py` in a copy of dreamland's repository.

To add a part to your app, import it from `dreamland` and put it in the `Page`
that your app's `page()` returns. The app's fields, such as `chapters` below,
are the data that it keeps. This app has a progress bar and a button:

```python
from typing import override

from dreamland import App, Button, Page, ProgressBar

CHAPTERS = 8


class Book(App):
    chapters: int = 3

    @override
    def page(self) -> Page:
        return Page(
            "My book",
            ProgressBar("Chapters read", done=self.chapters, total=CHAPTERS),
            Button("Read one", self.read, enabled=self.chapters < CHAPTERS),
        )

    def read(self) -> None:
        self.chapters += 1
```

Save it as `book.py`, in a project where dreamland is installed (see the
[README](https://github.com/Jacopo-DM/dreamland#installation)), and run
`uv run dreamland run book.py`.
The app opens in your browser. Each press of the button calls `read`. After
that, dreamland calls `page()` again by itself, and the bar shows the new
number.

On a page, each part is below the one before. The parts in a tuple are next to
each other, as in `Page("My book", (Button(...), Button(...)))`.

In the examples below, `self` is the app: `self.title` is one of its fields,
and `self.save` one of its functions.

- Pages: [Page](#page), [Section](#section), [Panel](#panel), [Grid](#grid), [Fold](#fold), [Question](#question), [Search](#search)
- Buttons: [Button](#button), [Menu](#menu), [Link](#link), [CopyButton](#copybutton), [SaveButton](#savebutton), [OpenButton](#openbutton), [OpenPictureButton](#openpicturebutton)
- Forms: [TextBox](#textbox), [Checkbox](#checkbox), [Dropdown](#dropdown), [Choice](#choice), [Slider](#slider), [NumberBox](#numberbox), [DateBox](#datebox), [Field](#field)
- Texts: [Text](#text), [Heading](#heading), [Bullets](#bullets), [Code](#code), [Post](#post), [Status](#status), [Empty](#empty), [Loading](#loading)
- Numbers: [Number](#number), [ProgressBar](#progressbar), [ProgressRing](#progressring), [AreaChart](#areachart), [LineChart](#linechart), [BarChart](#barchart), [Plot](#plot)
- Rows: [List](#list), [Table](#table), [Outline](#outline), [Tree](#tree)
- Files: [Picture](#picture), [Pdf](#pdf), [CropBox](#cropbox), [PaintBox](#paintbox), [Frame](#frame)

## Pages

### Page

One screen of an app.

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

```python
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
)
```

<img src="gallery/Page.png" alt="Page" width="600">

### Sidebar

The app's name, and links to its pages. The link to the open one is lit.

*   The groups come after the other links.
*   The button at its top folds it into a column of icons, and the app
    remembers that. A link without an icon or a picture then shows its
    first letter, and a second one if another such link starts the same.
*   In a narrow window it starts folded, and opens over the page. On a
    phone, the links are tabs at the bottom instead.
*   On a page that has no link of its own, `lit` is the page whose link is
    lit instead, with "" for the app's first page.

The example of [Page](#page) has one.

### LinkGroup

Links of a sidebar, below a small heading.

The example of [Page](#page) has one.

### Section

A card of its own on the page, with a title.

*   One of kind "read", such as a chart or a table, is sunk into the page.
    One of kind "use", such as a form, stands out.
*   On a page, sections in a tuple are next to each other. Of those, a
    `wide` one gets more space.
*   If its title changes, a text that the user is typing in it is lost.
*   With `empty`, a section without parts shows that text, quietly. A table
    with no rows can be left out with `None`, as in
    `Table(...) if rows else None`, so that `empty` shows in its place.
*   `as_typed` shows the backticks in the title and no code, for a title
    that a person wrote or that comes from outside.

```python
Section(
    "Now",
    Text("Dune, chapter 3 of 8"),
    (Button("Read on", self.save), Button("Stop", self.save)),
)
```

<img src="gallery/Section.png" alt="Section" width="600">

### Panel

A box to read inside a card, with a small title.

One of kind "warning" holds something that the user should look at. With
`empty`, a panel without parts shows that text, quietly.

```python
Panel("Late", Text("Give it back today."), kind="warning")
```

<img src="gallery/Panel.png" alt="Panel" width="600">

### Grid

Parts in equally wide columns, as many as there is room for.

A phone has room for one. If the last row is not full, its parts are as
wide as the others. Use a tuple instead for parts that should fill the row.

A grid of sections or numbers on a page lines up their cards. In a grid, the
`wide` of a section has no effect.

```python
Grid(
    Panel("Poems", Text("12 books")),
    Panel("Novels", Text("31 books")),
    Panel("History", Text("8 books")),
    Panel("Travel", Text("5 books")),
    Panel("Cooking", Text("9 books")),
)
```

<img src="gallery/Grid.png" alt="Grid" width="600">

### Fold

Parts that are out of sight until the user opens it.

If its title changes, it closes. `count` is a number after the title, such
as how many rows it has, which can change without that.

```python
Fold("Read before", Text("Emma"), Text("Ulysses"), count=2)
```

<img src="gallery/Fold.png" alt="Fold" width="600">

### Question

Something over the page that the user must answer first.

Its parts say what it is about, and have the buttons that answer it. While
the app's page has it, the rest of the page cannot be used. If it has
`on_cancel`, Escape is an answer too.

Give a text box in it a button. Without one, a press of any other button
also sends the text, because the user leaves the box for it.

```python
Question(
    "Delete Dune?",
    Text("You cannot get it back."),
    (
        Button("Delete", self.close, kind="delete"),
        Button("Keep it", self.close),
    ),
    on_cancel=self.close,
)
```

<img src="gallery/Question.png" alt="Question" width="600">

### Search

A search box over the page.

`options` is a dict from the id of each thing that can be found to its
text. The id of the one that the user picks goes to `on_choose`. Escape,
or a click next to the box, calls `on_cancel`.

```python
Search(
    "Find a book",
    {"dune": "Dune", "emma": "Emma", "ulysses": "Ulysses"},
    on_choose=self.pick,
    on_cancel=self.close,
)
```

<img src="gallery/Search.png" alt="Search" width="600">

## Buttons

### Button

Something to press.

*   One of kind "main" is the most important on the page. One of kind
    "quiet" is drawn as a text, one of kind "delete" in red, and one of kind
    "remove" as a cross.
*   `key` is a key that also presses it, as in `Page`.
*   A line moves along its bottom while `on_press` runs, from 0.3 seconds
    on.

```python
Button("Save", self.save, kind="main")
```

<img src="gallery/Button.png" alt="Button" width="600">

### Menu

A button that opens a box with more buttons.

The box shows the `key` of each of them that has one.

```python
Menu(
    "More",
    Button("Save", self.save, key="s"),
    Button("Delete", self.save, kind="delete"),
)
```

<img src="gallery/Menu.png" alt="Menu" width="600">

### Link

A text that leads to another page of the app.

`page` is the name that the page has in the app's `pages`. Without it, the
link leads to the app's first page. `note` is a label next to the text, such
as a count. `mark` is "good", a green tick, or "error", a red cross, at the
end of the link. A link shows `icon` before its text, or instead a small
`picture`, which is a file as in `Picture`.

```python
Link("Books", "Books", note="3")
```

<img src="gallery/Link.png" alt="Link" width="600">

### CopyButton

A button that copies `copies`, which the user can then paste.

```python
CopyButton("Copy the title", self.title)
```

<img src="gallery/CopyButton.png" alt="CopyButton" width="600">

### SaveButton

A button that saves a text or bytes as a file on the user's device.

`file` is the name that it suggests, and `saves` is what the file holds. A
text is saved as UTF-8, and bytes, such as those of a picture that the app
made, as they are. The page gets bytes only when the user presses.

```python
SaveButton("Save the title", "title.txt", self.title)
```

<img src="gallery/SaveButton.png" alt="SaveButton" width="600">

### OpenButton

A button that lets the user pick a file on their device.

`on_open` gets the text in the file. If the file holds something else, such
as a picture, the page says so.

```python
OpenButton("Open a file", self.set_title)
```

<img src="gallery/OpenButton.png" alt="OpenButton" width="600">

### OpenPictureButton

A button that lets the user pick a picture on their device.

*   `on_open` gets the name of the file and its bytes, unchanged.
    dreamland does not decode them.
*   The file is a PNG, JPEG or HEIC (also named HEIF) picture. A
    `Picture` cannot show HEIC, the format of an iPhone's camera, so the
    app must convert it first, for example on a Mac with `sips`. Python
    in the page cannot run `sips`. A HEIC file has the bytes `ftyp` at
    `content[4:8]`.
*   A phone's picture may lie on its side in the bytes, with a note in them
    (EXIF) of how to turn it. The page turns it as the note says, but the
    app's own code must do that itself before it changes the pixels.
*   If the file is empty, cut off or none of these pictures, the page says
    so, and the app gets nothing. The page also tries to show a PNG or
    JPEG file first. It cannot do so with a HEIC file, whose pixels may
    still be damaged. For a picture that the app cannot use, `on_open` may
    raise a `UserError`.
*   The app keeps the bytes only if it does so itself. A private attribute,
    such as `_photo: bytes`, is not part of the app's saved data.

```python
OpenPictureButton("Open a picture", self.take_picture)
```

<img src="gallery/OpenPictureButton.png" alt="OpenPictureButton" width="600">

## Forms

### TextBox

A box to type in.

*   Without `text`, it is for something new: the box is empty again after
    the text went to `on_enter`.
*   With `text`, it is for something that the app already has. The box shows
    `text`, and keeps what the user types over it until the app has it.
*   `on_enter` gets the text when the user presses Enter or the button, or,
    in a box without a button, when the user leaves the box.
*   `on_type` gets it at each key, as for a search.
*   `hint` is what the empty box shows, if not its label.
*   `key` is the key that puts the cursor in the box, as in `Page`. Escape
    then leaves the box.
*   One of kind "password" hides the text, and one of kind "lines" has
    several lines, where Enter starts a new line.

```python
TextBox("Title", text=self.title, on_enter=self.set_title)
```

<img src="gallery/TextBox.png" alt="TextBox" width="600">

### Checkbox

A text that can be ticked, with a smaller note below it.

`on_change` gets True when the user ticks it, and False when they untick
it. One of kind "task" is struck through when it is ticked. One of kind
"switch" looks like a switch that is on or off.

```python
Checkbox(
    "Read it",
    checked=self.read,
    on_change=partial(setattr, self, "read"),
    note="Until Friday",
)
```

<img src="gallery/Checkbox.png" alt="Checkbox" width="600">

### Dropdown

A choice of one of several options.

`options` are texts, or a dict from each option to the text that the user
sees. `on_choose` gets the option.

```python
Dropdown(
    "Cover",
    ("Soft", "Hard"),
    chosen=self.cover,
    on_choose=self.set_cover,
)
```

<img src="gallery/Dropdown.png" alt="Dropdown" width="600">

### Choice

A choice of one of a few options, all of which the user sees.

*   `options` and `on_choose` are as in `Dropdown`. Without `on_choose`,
    each option is the name of one of the app's `pages`, which opens when
    the user chooses it.
*   One of kind "list" has the options below each other, one of kind
    "buttons" in a box, and one of kind "tabs" above a line. One of kind
    "boxes" has each option in a box of its own, all of one width, in as
    many rows as it needs. In no section, it stands on the page without a
    card.
*   `counts` has the number that stands next to an option, such as how many
    messages wait there.

```python
Choice(
    "Cover",
    ("Soft", "Hard"),
    chosen=self.cover,
    on_choose=self.set_cover,
    kind="buttons",
)
```

<img src="gallery/Choice.png" alt="Choice" width="600">

### Slider

A number between `low` and `high` that the user drags.

`on_change` gets the number when the user lets go.

```python
Slider("Stars", self.stars, high=5, on_change=self.set_stars)
```

<img src="gallery/Slider.png" alt="Slider" width="600">

### NumberBox

A number between `low` and `high` that the user types.

*   The two arrows in the box, and the up and down keys, go to the next
    `step`, and go on while the user holds them.
*   `on_change` gets the number when the user presses Enter or leaves the
    box, and shortly after the last press of an arrow.
*   A number beyond a limit becomes that limit, and one between two steps
    the nearest step, counted from `low`. An empty box goes back to
    `value`.

```python
NumberBox(
    "Pages",
    self.length,
    high=2000,
    on_change=self.set_length,
)
```

<img src="gallery/NumberBox.png" alt="NumberBox" width="600">

### DateBox

A box for one date, which the user types or picks in a calendar.

*   `value` is the date in the box, or None for an empty box.
*   `earliest` and `latest` are the first and the last day that the user
    can choose. Without them, any day from the year 1000 to 9999 is fine.
*   `on_change` gets a `datetime.date` as soon as the user picks one in the
    calendar. It gets a typed one when the user presses Enter or leaves
    the box.
*   A day outside these limits, or a date that is incomplete or does not
    exist, never reaches the app. It stays in the box, with a message that
    says what is wrong, until the user corrects it or presses Dismiss.
*   When the user clears the box, it shows `value` again. In Firefox, an
    incomplete date also counts as an empty box, so there is no message.
*   A `value` outside the limits is an error. So if the first day of a trip
    is the `earliest` of its last day, the app also moves the last day when
    the user moves the first one past it.

```python
DateBox(
    "Due back",
    self.due,
    earliest=date(2026, 1, 1),
    latest=date(2026, 12, 31),
    on_change=self.set_due,
)
```

<img src="gallery/DateBox.png" alt="DateBox" width="600">

### Field

A part of a form, with its title above it, and what is wrong below it.

```python
Field(
    "Title",
    TextBox("Title", text=self.title, on_enter=self.set_title),
    error="You already have this book.",
)
```

<img src="gallery/Field.png" alt="Field" width="600">

## Texts

### Text

A text to read.

*   A word between backticks is shown as code, but not in a text of kind
    "code". The titles of parts, and bullets, show it too.
*   `as_typed` shows the backticks and no code, for a text that a person
    wrote or that comes from outside, such as the title of a video.
*   `quiet(text)` is short for `Text(text, kind="quiet")`.

```python
Text("The desert planet is called Arrakis.")
```

<img src="gallery/Text.png" alt="Text" width="600">

### Heading

The title of the parts below it.

```python
Heading("Chapter 3")
```

<img src="gallery/Heading.png" alt="Heading" width="600">

### Bullets

Short texts below each other, each after a dot.

With `mark`, each text is after a green tick, for "good", or a red cross,
for "error", such as the pros and the cons of a choice.

```python
Bullets("Sand", "Worms", "Spice")
```

<img src="gallery/Bullets.png" alt="Bullets" width="600">

### Code

Lines of code. Those of Python are coloured.

*   `on_line` makes each line a button, and gets the number of the line. The
    first line is 1.
*   `marks` is a dict from the numbers of lines to "good", which makes a
    line green, or "error", which makes it red.
*   `show` is the number of a line to scroll to.

With any of these, the lines have numbers, and long code scrolls in its box.

```python
Code(
    "pages = 412\nprint(pages / 8)",
    on_line=self.press_line,
    marks={2: "good"},
)
```

<img src="gallery/Code.png" alt="Code" width="600">

### Post

What somebody wrote, such as one message of a chat.

```python
Post("Anna", Text("I liked the worms."), time="9:41")
```

<img src="gallery/Post.png" alt="Post" width="600">

### Status

A label of one or two words, such as "done" or "waiting".

One of kind "info" is blue.

```python
Status("Waiting", kind="warning")
```

<img src="gallery/Status.png" alt="Status" width="600">

### Empty

What stands in the place of things that are not there yet.

```python
Empty("No books yet", Button("Add one", self.save))
```

<img src="gallery/Empty.png" alt="Empty" width="600">

### Loading

Grey bars, until the app has what belongs there.

```python
Loading("Looking for books")
```

<img src="gallery/Loading.png" alt="Loading" width="600">

## Numbers

### Number

A large number, or a word or two, that says how something is going.

On a page, it is a card, and those in a tuple are next to each other.

```python
Number("Books read", "12", icon="check")
```

<img src="gallery/Number.png" alt="Number" width="600">

### ProgressBar

How much of something is done: `done` of `total`.

If it is not known how much is done, `done` is None, and the bar moves.

```python
ProgressBar("Chapters read", done=self.chapters, total=8)
```

<img src="gallery/ProgressBar.png" alt="ProgressBar" width="600">

### ProgressRing

How much of something is done: `done` of `total`, as a percentage.

```python
ProgressRing("Chapters read", done=self.chapters, total=8)
```

<img src="gallery/ProgressRing.png" alt="ProgressRing" width="600">

### AreaChart

How a number changed over time, the oldest value first.

The chart starts at 0, so no value is below it.

```python
AreaChart("Pages a day", (10, 14, 12, 25, 31, 28, 40))
```

<img src="gallery/AreaChart.png" alt="AreaChart" width="600">

### LineChart

How up to three numbers changed, with their scale.

*   `lines` is a dict from the name of each number to its values. The first
    one is the main one.
*   `marks` are the texts below the values, such as days. A text may be
    empty.

```python
LineChart(
    "Pages a day",
    {"Me": (10, 25, 31, 40), "Anna": (20, 18, 22, 19)},
    marks=("Mon", "Tue", "Wed", "Thu"),
)
```

<img src="gallery/LineChart.png" alt="LineChart" width="600">

### BarChart

Numbers next to each other, as bars. `bars` goes from name to number.

```python
BarChart("Pages", {"Dune": 412, "Emma": 474, "Ulysses": 730})
```

<img src="gallery/BarChart.png" alt="BarChart" width="600">

### Plot

Lines of measured numbers over a numeric x axis, which can change.

The user can zoom in, read the values under the pointer, change the
scale, the bounds and the colours in the chart's menu, and save it for a
paper as PNG or SVG, or its values as CSV. The browser keeps what the
user changed.

*   `x` holds the x values, in ascending order, such as epochs or seconds.
*   `scale` spaces the y axis: "linear", "log" or "symlog", which also
    shows values at or below 0. While a value is at or below 0, a log
    plot shows a linear scale.
*   `x_range` and `y_range` are the bounds that the plot starts with. A
    bound that is None follows the values. A start is below its end. While
    no value lies past a start without an end, or before an end without a
    start, the axis shows all values.
*   `filling` says that the values are still being measured, so the
    missing values after a line's last one get no X. Once the last value is
    measured, make the plot without it, so that a last value that failed is
    marked.

```python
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
)
```

<img src="gallery/Plot.png" alt="Plot" width="600">

### PlotLine

One line of a `Plot`.

*   `values` has one value for each x of the plot. None, NaN and inf are
    missing values, which leave a gap marked with a red X. A value with no
    value on either side is drawn as a dot.
*   `low` and `high`, if given, are the edges of a shaded band around the
    line, such as the spread over several runs. No low is above its high.
    `band` then says what the band shows, such as "min to max of 5 seeds",
    because a reader cannot tell a standard deviation from a range by its
    look. The plot shows it on the page and in the saved figure.
*   `colour` names an accent colour. Without it, the line gets the next one.

The example of [Plot](#plot) has one.

## Rows

### List

Rows below each other. A tuple of parts shares one row.

The rows may have ids, as in `List({task.id: Button(...)})`. Give them ids
if rows can move or go away. Then a text that the user is typing in a row
stays in it, and a double-click changes one row and not also the one that
takes its place. If the row with the keyboard's focus goes away, a row next
to it gets the focus.

```python
List((
    (Text("Dune"), Button("Delete", self.save, kind="remove")),
    (Text("Emma"), Button("Delete", self.save, kind="remove")),
))
```

<img src="gallery/List.png" alt="List" width="600">

### Table

Rows and columns.

*   `columns` are the titles, or a dict from each title to what is below it:
    "text", "number", which lines up at the right, or "wide", a text that
    gets the space that is left. A cell is a part or a text.
*   With `on_choose`, the user can choose a row, also with the arrow keys.
    Then `rows` is a dict from the id of each row to the row. `on_choose`
    gets the id, and `chosen` is the id of the chosen row. A long table
    scrolls in its box.

```python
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
)
```

<img src="gallery/Table.png" alt="Table" width="600">

### Outline

Rows that have rows of their own, at any depth.

```python
Outline(
    "Chapters",
    Twig(
        "Part 1",
        Twig("Arrakis", status=Status("Read", kind="good")),
        Twig("The worm", on_press=self.save),
    ),
    Twig("Part 2", quiet=True),
)
```

<img src="gallery/Outline.png" alt="Outline" width="600">

### Twig

One row of an outline, with the rows that belong to it.

`quiet` makes it grey, `selected` gives it an outline, and `on_press` makes
it a button.

The example of [Outline](#outline) has one.

### Tree

Tiles that grow out of one circle, of which the user can select one.

*   The circle shows `title`, the large `text` and the smaller `note`. With
    `done` and `total`, its edge shows how much of the whole is done.
*   `branches` is a dict from the id of each tile to the tile.
*   `selected` is the id of the tile that is selected when the page opens.

```python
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
)
```

<img src="gallery/Tree.png" alt="Tree" width="600">

### Branch

One tile of a tree, with the rows that show when it is selected.

`done` of `total` is how much of it is done. A `total` of 0 means that
there is nothing to do in it yet.

The example of [Tree](#tree) has one.

## Files

### Picture

A picture.

*   `label` says what is on it, for those who cannot see it.
*   `file` is the path of the file in the app's own folder, as in `Frame`,
    or a web address that starts with `https://`. Or it is the bytes of a
    picture file, such as a PNG that the app made. The page gets them only
    once, until they change.
*   It keeps its shape and is never enlarged. It gets no wider than its
    place on the page, and a tall one gets lower than the window.
*   The page keeps its place until it arrives, if it is a PNG, JPEG, GIF or
    WebP in the app's own folder or in bytes. A file in the folder needs
    an app whose Python runs on the computer.
*   One of kind "small" is as large as others of its kind, as in a list.
    What does not fit is cut off.

```python
Picture("Two cats", "cats.png")
```

<img src="gallery/Picture.png" alt="Picture" width="600">

### Pdf

A PDF, which the user scrolls through.

*   `label` is not on the page. A screen reader says it, and the part's
    own save button names the file after it.
*   `file` is the path of a PDF in the app's own folder, as in `Frame`,
    or the bytes of one, such as a PDF that the app made. The browser
    gets the bytes again only when they change.
*   A PDF elsewhere on the computer needs a name in `more_files`, and
    `file` is then that name. `more_files` is a dict on the class of a
    `LocalApp`, from names to paths, such as
    `{"may.pdf": Path("/Users/anna/Downloads/may.pdf")}`. The app may
    replace it while it runs. The page does not notice that a file has
    changed, so a new version needs a new name.
*   An app whose Python runs in the page shows a PDF from its folder or
    from bytes in the same way. It has no `more_files`.
*   `page` is the page that is in view first, counted from 1. When the app
    changes it, the PDF goes to that page.
*   The browser shows the PDF with its own viewer, so the buttons around it
    differ between browsers. An app installed on a Mac uses Safari's.
*   An iPhone or iPad shows only the first page, whatever `page` is, and
    some browsers show no PDF at all. The app's page then says so, and has
    a button that saves the PDF.

```python
Pdf("Notes on Dune", "notes.pdf", page=2)
```

<img src="gallery/Pdf.png" alt="Pdf" width="600">

### CropBox

A picture with a frame that the user drags over the part to keep.

*   `label` and `file` are as in `Picture`.
*   `size` is the width and height in pixels that the edges count in. The
    file may be a smaller copy of that picture, in the same shape.
*   `crop` holds the left, top, right and bottom edge of the frame. The
    whole picture is `(0, 0, width, height)`.
*   The user drags the frame, its corners or its edges. Or they choose one
    of these with Tab and move it with the arrow keys, by 10 pixels with
    Shift. A drag leaves the frame large enough to drag again, and the
    keys leave at least one pixel.
*   `on_change` gets the four edges when the user lets go. dreamland cuts
    nothing off, so the app does that itself.

```python
CropBox(
    "Two cats",
    "cats.png",
    size=(320, 180),
    crop=self.crop,
    on_change=self.set_crop,
)
```

<img src="gallery/CropBox.png" alt="CropBox" width="600">

### PaintBox

A picture that the user paints on.

*   `label` and `file` are as in `Picture`.
*   `size` is the width and height in pixels of the paint. The file may be
    a picture of another size, in the same shape.
*   `paint` has one byte for each of these pixels, row by row from the top
    left. It is 0 where there is no paint, 1 for the first of `colours`, 2
    for the second, and so on. Empty bytes stand for no paint at all.
*   `colours` are written as in "#ff0000". The picture stays visible
    through them.
*   `colour` is what the user paints with now, counted from 1, and 0 rubs
    paint out. `brush` is how wide the round brush is, in pixels of `size`.
    The app shows its own parts to choose them, such as a `Slider`.
*   `on_change` gets the whole new `paint` when the user lets go. The paint
    goes back if the app does not keep it. The user can go on while the app
    works, so the bytes also hold the strokes that it has not answered yet,
    and may belong to a picture that the app has just replaced.

```python
PaintBox(
    "Two cats",
    "cats.png",
    size=(320, 180),
    paint=self._paint,
    colours=("#ff0000", "#00c000"),
    colour=1,
    brush=20,
    on_change=self.set_paint,
)
```

<img src="gallery/PaintBox.png" alt="PaintBox" width="600">

### Frame

An HTML page of the app, shown inside the page.

`file` is the path of the file in the app's own folder. dreamland does not
look into the texts that the app and the page in the frame send each other:

*   `text` goes to the page in the frame when it has loaded, and again when
    `text` changes.
*   `messages` is a dict from an id to a text, for small changes. Each text
    goes to the page in the frame when its id is new or the text has
    changed. After each `text`, all of them go there again.
*   A text that the page in the frame posts to its parent goes to
    `on_message`. The answer is `true`, and then the page in the frame
    must show the change itself, because it does not get the new `text`.
    Or, if the app did not do what was asked, the answer is `false`,
    followed by `text`.
*   The page in the frame may also post `{id, text}`, with an id of its
    own choosing. `text` goes to `on_message` as above, and the answer
    is `{id, accepted}`, so the page need not match answers by order.

dreamland also gives the page in the frame the colours, fonts and corners
of the look, as CSS variables such as `--dreamland-accent`. The font's
file is not part of that, so the page shows Verdana.

```python
Frame(
    "Page in a frame",
    "index.html",
    text=self.title,
    on_message=self.set_title,
)
```

<img src="gallery/Frame.png" alt="Frame" width="600">
