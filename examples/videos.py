"""Look up and download videos, which are pretend.

Run it with: uv run dreamland run examples/videos.py.
"""

import signal
import time
from collections.abc import Callable
from functools import partial
from itertools import starmap
from typing import Literal, override

from pydantic import Field, PrivateAttr, field_serializer

from dreamland import (
    Button,
    Checkbox,
    Dropdown,
    Fold,
    Heading,
    List,
    LocalApp,
    Page,
    Part,
    Picture,
    ProgressBar,
    Record,
    Row,
    Section,
    Text,
    TextBox,
    UserError,
)

DONE = 100
QUALITIES = {"best": "Best", "1080": "1080p", "audio": "Sound only"}
BROWSERS = {"firefox": "Firefox", "safari": "Safari", "chrome": "Chrome"}
FOLDERS = ("~/Downloads", "~/Movies")
STANDARD = "Standard"
STATES = {"running": "Downloading"}
# They are in examples/videos/.
PICTURES = {"Cats": "cats.png", "Dogs": "dogs.png", "My diary": "diary.png"}


def _stop_python() -> None:
    time.sleep(0.5)  # until the page has its answer
    signal.raise_signal(signal.SIGINT)  # as Control+C does


class Option(Record):
    group: str
    flag: str
    help: str
    kind: Literal["tick", "text", "password", "lines", "choice"] = "tick"
    choices: tuple[str, ...] = ()


OPTIONS = (
    Option(group="Video", flag="--no-playlist", help="Only the one video"),
    Option(
        group="Video",
        flag="--match-filter",
        help="Only videos that fit all of these",
        kind="lines",
    ),
    Option(
        group="Sponsors",
        flag="--sponsorblock-remove",
        help="Cut out sponsored parts",
        kind="choice",
        choices=("all", "sponsor", "intro"),
    ),
    Option(
        group="Signing in",
        flag="--username",
        help="The name of your account",
        kind="text",
    ),
    Option(
        group="Signing in",
        flag="--password",
        help="The password of your account",
        kind="password",
    ),
)


class Choices(Record):
    quality: str = "best"
    subtitles: bool = False
    languages: str = "en"
    folder: str = FOLDERS[0]
    options: dict[str, str] = Field(default_factory=dict)

    @field_serializer("options")
    @staticmethod
    def _hide_password(options: dict[str, str]) -> dict[str, str]:
        hidden = {each.flag for each in OPTIONS if each.kind == "password"}
        return {k: v for k, v in options.items() if k not in hidden}

    def without_password(self) -> "Choices":
        return Choices.model_validate(self.model_dump())


class Video(Record):
    title: str
    length: str
    ticked: bool = True
    private: bool = False


def _picture(video: Video) -> Picture:
    return Picture(video.title, PICTURES[video.title], kind="small")


class Download(Record):
    video: Video
    state: Literal[
        "waiting", "running", "paused", "finished", "failed", "cancelled"
    ] = "waiting"
    percent: int = 0

    def pause(self) -> None:
        self.state = "paused"

    def cancel(self) -> None:
        self.state = "cancelled"


class Videos(LocalApp):
    choices: Choices = Field(default_factory=Choices)
    presets: dict[str, Choices] = Field(
        default_factory=lambda: {STANDARD: Choices()}
    )
    preset: str = STANDARD
    default: str = STANDARD
    name: str = ""
    search: str = ""
    browser: str = "firefox"
    looking_up: bool = False
    # A link that needs a sign-in.
    refused: str | None = None
    found: str | None = None
    videos: list[Video] = Field(default_factory=list)
    downloads: list[Download] = Field(default_factory=list)

    _signed_in: bool = PrivateAttr(default=False)

    @override
    def model_post_init(self, context: object) -> None:
        super().model_post_init(context)
        self.looking_up = False
        for download in self.downloads:
            if download.state in {"waiting", "running"}:
                self.in_background(partial(self._run, download))

    # --- The page --- #

    @override
    def page(self) -> Page:
        return Page(
            "Videos",
            TextBox("Paste a link", button="Look up", on_enter=self.look_up),
            *self._choices_rows(),
            *([Text("Looking up…", kind="quiet")] * self.looking_up),
            *self._sign_in_again(),
            Button("Quit", self.quit),
            *self._found_section(),
            *self._downloads_section(),
        )

    def _choices_rows(self) -> list[Row]:
        choices = self.choices
        names = {
            name: f"{name} (default)" if name == self.default else name
            for name in self.presets
        }
        return [
            (
                Dropdown(
                    "Preset",
                    names,
                    chosen=self.preset,
                    on_choose=self.pick_preset,
                ),
                self._preset_fold(),
            ),
            (
                Dropdown(
                    "Quality",
                    QUALITIES,
                    chosen=choices.quality,
                    on_choose=partial(setattr, choices, "quality"),
                ),
                Checkbox(
                    "Subtitles in",
                    checked=choices.subtitles,
                    on_press=self.tick_subtitles,
                    kind="choice",
                ),
                TextBox(
                    "Languages",
                    text=choices.languages,
                    on_enter=self.set_languages,
                ),
            ),
            (
                Text(f"Save in {choices.folder}", kind="quiet"),
                Button("Change…", self.change_folder),
            ),
            self._options_fold(),
            *self._unset_buttons(),
        ]

    def _preset_fold(self) -> Fold:
        return Fold(
            "Change this preset",
            (
                Button("Save the choices in it", self.save_preset),
                Button("Make it the default", self.make_default),
                Button("Delete it", self.delete_preset),
            ),
            TextBox(
                "Name of the preset",
                text=self.name,
                on_type=partial(setattr, self, "name"),
            ),
            (
                Button("Rename it", self.rename_preset),
                Button("Save as a new preset", self.add_preset),
            ),
            Text("A preset never keeps a password.", kind="quiet"),
        )

    def _options_fold(self) -> Fold:
        rows: dict[str, Row] = {}
        for option in OPTIONS:
            if self.search.lower() in f"{option.flag} {option.help}".lower():
                rows.setdefault(option.group, Heading(option.group))
                rows[option.flag] = self._option_row(option)
        return Fold(
            "All options",
            TextBox(
                "Search, for example: sponsor",
                text=self.search,
                on_type=partial(setattr, self, "search"),
            ),
            List(rows),
        )

    def _option_row(self, option: Option) -> Row:
        flag = option.flag
        value = self.choices.options.get(flag, "")
        change = partial(self.set_option, flag)
        if option.kind == "tick":
            return Checkbox(
                flag,
                note=option.help,
                checked=bool(value),
                on_press=lambda: change("" if value else "yes"),
                kind="choice",
            )
        control: Part
        if option.kind == "choice":
            names = {"": "Not set"} | {each: each for each in option.choices}
            control = Dropdown(flag, names, chosen=value, on_choose=change)
        else:
            kind = "normal" if option.kind == "text" else option.kind
            control = TextBox(flag, text=value, on_enter=change, kind=kind)
        return (
            Text(flag, kind="code"),
            Text(option.help, kind="quiet"),
            control,
        )

    def _unset_buttons(self) -> list[Row]:
        buttons = tuple(
            Button(f"Unset {flag}", partial(self.set_option, flag, ""))
            for flag in self.choices.options
        )
        return [buttons] if buttons else []

    def _found_section(self) -> list[Section]:
        if self.found is None:
            return []
        ticked = [video for video in self.videos if video.ticked]
        return [
            Section(
                self.found,
                (
                    Checkbox(
                        "All videos",
                        checked=len(ticked) == len(self.videos),
                        on_press=self.tick_all,
                        kind="choice",
                    ),
                    Button(
                        f"Download {len(ticked)}", self.download, kind="main"
                    ),
                ),
                List({
                    video.id: (
                        _picture(video),
                        Checkbox(
                            video.title,
                            note="Needs a sign-in" if video.private else "",
                            checked=video.ticked,
                            on_press=partial(
                                setattr, video, "ticked", not video.ticked
                            ),
                            kind="choice",
                        ),
                        Text(video.length, kind="quiet"),
                    )
                    for video in self.videos
                }),
            )
        ]

    def _downloads_section(self) -> list[Section]:
        if not self.downloads:
            return []
        resume = Button("Resume all", self.resume_all)
        paused = any(each.state == "paused" for each in self.downloads)
        return [
            Section(
                "Downloads",
                *([resume] * paused),
                List({
                    each.id: self._download_row(each) for each in self.downloads
                }),
            )
        ]

    def _download_row(self, download: Download) -> Row:
        state = download.state
        row: list[Part] = [
            _picture(download.video),
            Text(download.video.title),
        ]
        if state in {"waiting", "running", "paused"}:
            # Before it has started, its length is not known.
            done = None if state == "waiting" else download.percent
            row.append(ProgressBar(download.video.title, done=done, total=DONE))
        row.append(Text(STATES.get(state, state.capitalize()), kind="quiet"))
        row += starmap(Button, self._actions(download).items())
        if state == "finished":
            file = f"{self.choices.folder}/{download.video.title}.mp4"
            row.append(Text(file, kind="quiet"))
        if state == "failed":
            row += (
                Text("The website asks for a sign-in.", kind="error"),
                *self._sign_in_row(partial(self.sign_in, download)),
            )
        return tuple(row)

    def _sign_in_row(self, again: Callable[[], None]) -> tuple[Part, ...]:
        return (
            Text("Use the sign-in of"),
            Dropdown(
                "Browser",
                BROWSERS,
                chosen=self.browser,
                on_choose=partial(setattr, self, "browser"),
            ),
            Button("Try again, signed in", again),
        )

    def _sign_in_again(self) -> list[Row]:
        if self.refused is None:
            return []
        return [self._sign_in_row(partial(self.look_up_again, self.refused))]

    # --- What the user can do --- #

    def look_up(self, link: str) -> None:
        if not link.strip():
            message = "Paste a link first."
            raise UserError(message)
        self.looking_up = True
        self.in_background(partial(self._find, link.strip()))

    def look_up_again(self, link: str) -> None:
        self._signed_in = True
        self.look_up(link)

    def _find(self, link: str) -> None:
        time.sleep(0.5)  # stands in for the real work
        with self.change():
            self.looking_up = False
            # Such a link stands for one that asks for a sign-in.
            if "private" in link and not self._signed_in:
                self.refused = link
                message = "The website asks for a sign-in."
                raise UserError(message)
            self.refused = None
            self.found = link
            self.videos = [
                Video(title="Cats", length="1:05"),
                Video(title="Dogs", length="12:40"),
                Video(title="My diary", length="3:00", private=True),
            ]

    def tick_all(self) -> None:
        ticked = not all(video.ticked for video in self.videos)
        for video in self.videos:
            video.ticked = ticked

    def download(self) -> None:
        ticked = [video for video in self.videos if video.ticked]
        if not ticked:
            message = "Tick a video first."
            raise UserError(message)
        for video in ticked:
            download = Download(video=video.model_copy())
            self.downloads.append(download)
            self.in_background(partial(self._run, download))

    def _run(self, download: Download) -> None:
        time.sleep(0.5)
        with self.change():
            if download.state not in {"waiting", "running"}:
                return
            failed = download.video.private and not self._signed_in
            download.state = "failed" if failed else "running"
        while download.state == "running":
            time.sleep(0.1)  # stands in for the real work
            with self.change():
                if download.state == "running":
                    download.percent += 1
                    if download.percent == DONE:
                        download.state = "finished"

    def _actions(self, download: Download) -> dict[str, Callable[[], None]]:
        restart = partial(self._restart, download)
        remove = partial(self.remove, download)
        match download.state:
            case "waiting":
                return {"Cancel": download.cancel}
            case "running":
                return {"Pause": download.pause, "Cancel": download.cancel}
            case "paused":
                return {"Resume": restart, "Cancel": download.cancel}
            case "finished":
                return {"Remove": remove}
            case "failed" | "cancelled":
                return {"Retry": restart, "Remove": remove}

    def _restart(self, download: Download) -> None:
        if download.state != "paused":
            download.percent = 0
        download.state = "waiting"
        self.in_background(partial(self._run, download))

    def remove(self, download: Download) -> None:
        self.downloads = [
            each for each in self.downloads if each.id != download.id
        ]

    def resume_all(self) -> None:
        for download in self.downloads:
            if download.state == "paused":
                self._restart(download)

    def sign_in(self, download: Download) -> None:
        self._signed_in = True
        self._restart(download)

    def tick_subtitles(self) -> None:
        self.choices.subtitles = not self.choices.subtitles

    def set_languages(self, text: str) -> None:
        if not text.strip():
            message = "Type a language, such as en."
            raise UserError(message)
        self.choices.languages = text.strip()

    def change_folder(self) -> None:
        # A real app would open a window to pick a folder here.
        place = FOLDERS.index(self.choices.folder) + 1
        self.choices.folder = FOLDERS[place % len(FOLDERS)]

    def set_option(self, flag: str, value: str) -> None:
        options = {k: v for k, v in self.choices.options.items() if k != flag}
        self.choices.options = options | ({flag: value} if value else {})

    def pick_preset(self, name: str) -> None:
        self.preset = name
        self.choices = self.presets[name].model_copy(deep=True)

    def save_preset(self) -> None:
        self.presets[self.preset] = self.choices.without_password()

    def make_default(self) -> None:
        self.default = self.preset

    def delete_preset(self) -> None:
        if len(self.presets) == 1:
            message = "This is the only preset."
            raise UserError(message)
        del self.presets[self.preset]
        if self.default not in self.presets:
            self.default = next(iter(self.presets))
        self.pick_preset(self.default)

    def _new_name(self) -> str:
        name = self.name.strip()
        if not name or name in self.presets:
            message = "Type a name that no preset has."
            raise UserError(message)
        self.name = ""
        return name

    def rename_preset(self) -> None:
        old, new = self.preset, self._new_name()
        self.presets = {
            new if name == old else name: choices
            for name, choices in self.presets.items()
        }
        self.preset = new
        if self.default == old:
            self.default = new

    def add_preset(self) -> None:
        name = self._new_name()
        self.presets[name] = self.choices.without_password()
        self.preset = name

    def quit(self) -> None:
        self.in_background(_stop_python)
