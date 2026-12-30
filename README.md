<div align="center">

<a id="dreamland"></a>

# <img src="https://raw.githubusercontent.com/Jacopo-DM/dreamland/main/docs/logo.png" alt="dreamland logo: a sleeping cloud with three buttons on a pink and purple tile" width="160"><br>dreamland

Build apps with one look for the Mac, the iPhone and the web, in Python.

[![CI][ci-shield]][ci-url]
[![Docs][docs-shield]][docs-run-url]
[![PyPI][pypi-shield]][pypi-url]
[![License][license-shield]][license-url]
[![Last commit][commit-shield]][commit-url]

[![Python][tool-python-shield]][tool-python-url]
[![pydantic][tool-pydantic-shield]][tool-pydantic-url]
[![TypeScript][tool-typescript-shield]][tool-typescript-url]
[![React][tool-react-shield]][tool-react-url]
[![Swift][tool-swift-shield]][tool-swift-url]
[![uv][tool-uv-shield]][tool-uv-url]

[Docs][docs-url] · [All parts][parts-url] · [Report a bug][issues-url]

<img src="https://raw.githubusercontent.com/Jacopo-DM/dreamland/main/docs/gallery/Page.png" alt="A dreamland app in the browser: a sidebar with two pages and a shelf, two numbers, two panels and a purple button" width="100%">

</div>

## Installation

dreamland is on [PyPI][pypi-url]. It needs [uv](https://docs.astral.sh/uv/) and Python 3.13 or newer. In your own uv project, run:

```bash
uv add dreamland
```

In an empty folder, run `uv init` first. It creates the `pyproject.toml` that `uv add` needs.

That is enough to run apps in the browser. Installing an app on a Mac or an iPhone also needs:

- a Mac with macOS 26 or newer, Xcode and [XcodeGen](https://github.com/yonaskolb/XcodeGen)
- for the iPhone, iOS 26 or newer, and Apple's paid developer account signed in to Xcode

## Usage

An app is one Python file with one class that inherits from `App`. The fields of the class are the data that the app saves, and `page()` returns what is on screen. This to-do app is [`examples/todo.py`](https://github.com/Jacopo-DM/dreamland/blob/main/examples/todo.py):

```python
from functools import partial
from typing import override

from pydantic import Field

from dreamland import (
    App,
    Button,
    Checkbox,
    List,
    Page,
    Question,
    Record,
    TextBox,
    UserError,
)


class Task(Record):
    text: str
    done: bool = False


class Todo(App):
    tasks: list[Task] = Field(default_factory=list)
    # The id of the task whose text the user is changing.
    _editing: str | None = None

    @override
    def page(self) -> Page:
        tasks = sorted(self.tasks, key=lambda task: task.done)
        return Page(
            "To do",
            TextBox("New task", button="Add", on_enter=self.add),
            List({
                task.id: (
                    Checkbox(
                        task.text,
                        checked=task.done,
                        on_change=partial(setattr, task, "done"),
                    ),
                    Button("Edit", partial(self.edit, task.id), kind="quiet"),
                    Button("Delete", partial(self.delete, task), kind="remove"),
                )
                for task in tasks
            }),
            over=self.question(),
        )

    def question(self) -> Question | None:
        for task in self.tasks:
            if task.id == self._editing:
                cancel = partial(self.edit, None)
                return Question(
                    "Edit the task",
                    TextBox(
                        "Task",
                        text=task.text,
                        button="Save",
                        on_enter=self.save,
                    ),
                    Button("Cancel", cancel),
                    on_cancel=cancel,
                )
        # Another tab may have deleted the task. Undo there must not open
        # the question again.
        self._editing = None
        return None

    def add(self, text: str) -> None:
        if not text.strip():
            message = "Type a task first."
            raise UserError(message)
        self.tasks.append(Task(text=text))

    def edit(self, task_id: str | None) -> None:
        self._editing = task_id

    def save(self, text: str) -> None:
        if not text.strip():
            message = "A task needs a text."
            raise UserError(message)
        for task in self.tasks:
            if task.id == self._editing:
                task.text = text
        self._editing = None

    def delete(self, task: Task) -> None:
        place = self.tasks.index(task)
        del self.tasks[place]
        undo = Button("Undo", lambda: self.tasks.insert(place, task))
        self.show(f"Deleted: {task.text}", undo)
```

`TextBox`, `List`, `Checkbox`, `Button` and `Question` are five of dreamland's parts. [The list of all parts][parts-url] has an example and a picture of each.

Save it as `todo.py` in your project, then open it in the browser:

```bash
uv run dreamland run todo.py
```

The app opens at `http://localhost:8051` and runs until you press Control+C. The first run downloads [Pyodide](https://pyodide.org) (9 MB), a version of Python that runs inside a web page.

To install the app in the Mac's `/Applications` folder:

```bash
uv run dreamland install todo.py mac
```

To install it on an iPhone, connect the iPhone to the Mac with a cable and unlock it:

```bash
uv run dreamland install todo.py iphone
```

An installed app works without a network. After you change the Python file, run the install command again. It replaces the app and keeps its data. The browser, the Mac and the iPhone each keep their own data, and nothing is synced between them.

The page's title becomes the name of the installed app. For an icon, make a square image of 1024 by 1024 pixels. The icon of `todo.py` is `todo/icon.png`, in a folder `todo` next to the file. The browser tab shows it too. To use another picture for the installed app, such as a project's logo, add `--icon docs/logo.png` to the install command.

Do not rename an app's Python file after you install the app. The file's name identifies the app, so the next install would be a new app without your data.

### Apps whose Python runs on the computer

The Python of an app that inherits from `App` runs inside the web page, so it cannot start other programs or use your files. An app that inherits from `LocalApp` can do both, because its Python runs on your Mac or Linux computer. It can also show a change that no click caused. In this app, [`examples/downloads.py`](https://github.com/Jacopo-DM/dreamland/blob/main/examples/downloads.py), the percentage of a pretend download goes up without a click:

```python
import time
from functools import partial
from typing import override

from pydantic import Field

from dreamland import (
    Button,
    List,
    LocalApp,
    Page,
    Record,
    TextBox,
    UserError,
)

DONE = 100


class Video(Record):
    name: str
    percent: int = 0


class Downloads(LocalApp):
    videos: list[Video] = Field(default_factory=list)

    @override
    def model_post_init(self, context: object) -> None:
        # Go on with what was not done when the app stopped.
        for video in self.videos:
            self.in_background(partial(self.download, video))

    @override
    def page(self) -> Page:
        return Page(
            "Downloads",
            TextBox("Name of a video", button="Download", on_enter=self.add),
            List({
                video.id: Button(
                    f"Remove {video.name} ({video.percent}%)",
                    partial(self.remove, video.id),
                )
                for video in self.videos
            }),
        )

    def add(self, name: str) -> None:
        if not name.strip():
            message = "Type a name first."
            raise UserError(message)
        video = Video(name=name)
        self.videos.append(video)
        self.in_background(partial(self.download, video))

    def remove(self, video_id: str) -> None:
        self.videos = [each for each in self.videos if each.id != video_id]

    def download(self, video: Video) -> None:
        while video.percent < DONE:
            time.sleep(0.1)  # stands in for the real work
            with self.change():
                # The user may have removed it.
                if video not in self.videos:
                    return
                video.percent += 1
```

`in_background` starts the slow work in a thread of its own, so the page stays usable. That work changes the app's data only inside `with self.change():`, which locks the data during the block, then saves it and shows the new page. `add` and `remove` need no such block, because dreamland does the same around every click.

Each `Record` has an `id` that is its own. The list gets its rows under these ids, so it can tell them apart when one goes away. When the app starts, dreamland reads the saved data and makes the `Downloads` object from it. pydantic then calls `model_post_init`, which goes on with the downloads that were not done.

You run such an app in the browser and install it on a Mac with the same commands as above. To install it, keep its file in a uv project that has a `uv.lock`, from which the installed app gets its packages. It differs from an `App` in three ways:

- It cannot go on an iPhone, and `dreamland install` refuses to put it there.
- Closing the window of the installed app does not stop it, so a long download goes on. Command+Q stops it. If you use a program that quits apps without windows, add the app to its exceptions.
- It keeps its data in a file on the computer. For an app that you opened with `dreamland run`, that file is `~/.local/share/dreamland/downloads/data.json`, if the app is `downloads.py`. The installed app has a file of its own.

### Apps that save nothing

Some apps only show what another part of a program knows, so they have no data to keep. Such an app keeps that part in a private attribute, whose name starts with `_`. pydantic leaves private attributes out of the data, so dreamland does not save them. In this app, `clock.py`, a `Counter` holds the seconds since the app started. It stands in for an object that a real program already has, such as the list of jobs of a worker:

```python
from collections.abc import Mapping
from typing import override

from pydantic import PrivateAttr

from dreamland import Link, LocalApp, Page, Text, serve


class Counter:
    """Stands in for an object of the program that the page only shows."""

    def __init__(self) -> None:
        self.seconds = 0


class Clock(LocalApp):
    _counter: Counter = PrivateAttr(default_factory=Counter)

    @override
    def model_post_init(self, context: object) -> None:
        self.every(1, self.tick)

    @override
    def page(self) -> Page:
        return Page(
            "Clock",
            Text(f"{self._counter.seconds} seconds"),
            Link("About this app", "about"),
        )

    @override
    def pages(self) -> Mapping[str, Page]:
        return {"about": Page("About", Text("It counts the seconds."))}

    def tick(self) -> None:
        with self.change():
            self._counter.seconds += 1


if __name__ == "__main__":
    serve(Clock, port=8062)
```

`uv run python clock.py` runs `serve`, which starts the app and opens `http://localhost:8062` in the browser. `serve` saves nothing unless it gets a file, as in `serve(Clock, port=8062, data=Path("clock.json"))`. `serve` also takes a function that makes the app, in place of the class, so that the function can hand the app an object that the program already has. `every(1, self.tick)` calls `tick` in a thread of its own, with a wait of one second after each call, and keeps going after an error, which it shows on the page. It holds the work back until dreamland shows the app, so it may be started in `model_post_init`, before the app has a page. In place of the number it takes a function that gives the wait, such as `lambda: 30 if self.is_open else 600`. When something that `page` reads changes outside `change`, for example because another part of the program fills the `Counter`, `self.redraw()` shows the page again. `self.end_program()` ends the program from inside the app, as Control+C does, so that the next start runs the newest code. An installed app ignores it. `pages` gives the app more pages, by name, and `Link("About this app", "about")` leads to the page named `about`.

To change dreamland itself, read [CONTRIBUTING.md](https://github.com/Jacopo-DM/dreamland/blob/main/CONTRIBUTING.md), which says how to set it up, test it and build it.

## License

dreamland's own code is under [Apache 2.0][license-url]. The package also contains the font Atkinson Hyperlegible Next, under the SIL Open Font License 1.1, and React and uPlot, under the MIT License. Their license texts are in the package.

[ci-shield]: https://img.shields.io/github/actions/workflow/status/Jacopo-DM/dreamland/ci.yml?label=CI
[ci-url]: https://github.com/Jacopo-DM/dreamland/actions/workflows/ci.yml
[docs-shield]: https://img.shields.io/github/actions/workflow/status/Jacopo-DM/dreamland/docs.yml?label=Docs
[docs-run-url]: https://github.com/Jacopo-DM/dreamland/actions/workflows/docs.yml
[pypi-shield]: https://img.shields.io/pypi/v/dreamland
[pypi-url]: https://pypi.org/project/dreamland/
[license-shield]: https://img.shields.io/github/license/Jacopo-DM/dreamland
[license-url]: https://github.com/Jacopo-DM/dreamland/blob/main/LICENSE
[commit-shield]: https://img.shields.io/github/last-commit/Jacopo-DM/dreamland
[commit-url]: https://github.com/Jacopo-DM/dreamland/commits
[issues-url]: https://github.com/Jacopo-DM/dreamland/issues
[docs-url]: https://jacopo-dm.github.io/dreamland/
[parts-url]: https://github.com/Jacopo-DM/dreamland/blob/main/docs/parts.md
[tool-python-shield]: https://img.shields.io/badge/Python-3.13%2B-3776AB?style=for-the-badge&logo=python&logoColor=white
[tool-python-url]: https://www.python.org
[tool-pydantic-shield]: https://img.shields.io/badge/pydantic-E92063?style=for-the-badge&logo=pydantic&logoColor=white
[tool-pydantic-url]: https://pydantic.dev
[tool-typescript-shield]: https://img.shields.io/badge/TypeScript-3178C6?style=for-the-badge&logo=typescript&logoColor=white
[tool-typescript-url]: https://www.typescriptlang.org
[tool-react-shield]: https://img.shields.io/badge/React-087EA4?style=for-the-badge&logo=react&logoColor=white
[tool-react-url]: https://react.dev
[tool-swift-shield]: https://img.shields.io/badge/Swift-F05138?style=for-the-badge&logo=swift&logoColor=white
[tool-swift-url]: https://www.swift.org
[tool-uv-shield]: https://img.shields.io/badge/uv-6340AC?style=for-the-badge&logo=uv&logoColor=white
[tool-uv-url]: https://docs.astral.sh/uv/
