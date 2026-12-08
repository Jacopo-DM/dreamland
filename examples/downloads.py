"""Pretend downloads.

Run it with: uv run dreamland run examples/downloads.py.
"""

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
