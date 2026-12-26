"""A picture that changes 20 times a second.

Run it with: uv run dreamland run examples/film.py.
"""

import math
import time
from io import BytesIO
from threading import Event
from typing import override

from PIL import Image, ImageDraw
from pydantic import PrivateAttr

from dreamland import Button, LocalApp, Page, Picture

SIZE = WIDTH, HEIGHT = 1200, 900
# How many pictures it shows in a second, and how many make the whole film.
RATE = 20
LENGTH = 200


def draw(number: int) -> bytes:
    # Hills, with a red line that crosses them during the film.
    picture = Image.new("RGB", SIZE, "skyblue")
    pen = ImageDraw.Draw(picture)
    for x in range(WIDTH):
        pen.line((x, 500 + 90 * math.sin(x / 130), x, HEIGHT), "seagreen")
    across = WIDTH * number // LENGTH
    pen.line((across, 0, across, HEIGHT), "red", width=4)
    file = BytesIO()
    # A PNG of a photo takes longer to write than there is time for.
    picture.save(file, "JPEG", quality=90)
    return file.getvalue()


class Film(LocalApp):
    # Private, so the app does not save its data for each picture.
    _number: int = PrivateAttr(default=0)
    _picture: bytes = PrivateAttr(default=draw(0))
    _playing: Event = PrivateAttr(default_factory=Event)

    @override
    def model_post_init(self, context: object) -> None:
        super().model_post_init(context)
        self.in_background(self.run)

    @override
    def page(self) -> Page:
        button = (
            Button("Pause", self._playing.clear)
            if self._playing.is_set()
            else Button("Play", self._playing.set)
        )
        return Page("Film", Picture("Hills", self._picture), button)

    def run(self) -> None:
        due = time.monotonic()
        while self._playing.wait():
            self._number = (self._number + 1) % LENGTH
            self._picture = draw(self._number)
            self.redraw()
            # From when the last one was due, so that small delays do not add
            # up. After a pause, it does not catch up.
            due = max(due + 1 / RATE, time.monotonic())
            time.sleep(max(0, due - time.monotonic()))
