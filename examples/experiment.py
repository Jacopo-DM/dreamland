"""A made-up training run, whose plots grow while it runs.

Run it with: uv run dreamland run examples/experiment.py.

A new epoch comes every second, up to 300. The loss falls from about 2.3, so
its plot has a log scale, and the reward starts below 0. Each line has a band
for the spread over five seeds.
"""

import math
from typing import override

from pydantic import PrivateAttr

from dreamland import (
    LocalApp,
    Number,
    Page,
    Plot,
    PlotLine,
    ProgressBar,
    Section,
)

EPOCHS = 300
SEEDS = 5


class Run:
    """Stands in for a training run, which a real app would read from disk."""

    def __init__(self) -> None:
        self.epochs: list[int] = []
        self.loss: list[float] = []
        self.reward: list[float] = []

    def step(self) -> None:
        epoch = len(self.epochs) + 1
        # A wobble that looks like noise and is the same at each start.
        wobble = math.sin(epoch * 12.9898) * 0.5
        self.epochs.append(epoch)
        self.loss.append(2.2 * math.exp(-epoch / 30) + 0.03 + 0.01 * wobble)
        self.reward.append(-60 + 95 * (1 - math.exp(-epoch / 70)) + 4 * wobble)


def band(values: list[float], share: float) -> tuple[list[float], list[float]]:
    """Make up the spread over the seeds, as a share of each value.

    Returns
    -------
    tuple[list[float], list[float]]
        The low and the high edge of the band.
    """
    low = [value - abs(value) * share for value in values]
    high = [value + abs(value) * share for value in values]
    return low, high


class Experiment(LocalApp):
    _run: Run = PrivateAttr(default_factory=Run)

    @override
    def model_post_init(self, context: object) -> None:
        for _ in range(40):
            self._run.step()
        self.every(1, self.tick)

    @override
    def page(self) -> Page:
        run = self._run
        done = len(run.epochs)
        loss_low, loss_high = band(run.loss, 0.18)
        reward_low, reward_high = band(run.reward, 0.12)
        return Page(
            "Experiment",
            (
                Number(
                    "Epoch",
                    f"{done} of {EPOCHS}",
                    ProgressBar("Epochs", done=done, total=EPOCHS),
                ),
                Number("Best loss", f"{min(run.loss):.3f}"),
            ),
            Section(
                "Training",
                Plot(
                    "Loss",
                    run.epochs,
                    [
                        PlotLine(
                            f"mean of {SEEDS} seeds",
                            run.loss,
                            low=loss_low,
                            high=loss_high,
                            band=f"min to max of {SEEDS} seeds",
                        )
                    ],
                    x_label="epoch",
                    y_label="cross-entropy loss",
                    scale="log",
                ),
                Plot(
                    "Reward",
                    run.epochs,
                    [
                        PlotLine(
                            "reward",
                            run.reward,
                            low=reward_low,
                            high=reward_high,
                            band=f"min to max of {SEEDS} seeds",
                            colour="emerald",
                        )
                    ],
                    x_label="epoch",
                    y_label="mean reward",
                ),
                kind="read",
            ),
        )

    def tick(self) -> None:
        if len(self._run.epochs) < EPOCHS:
            with self.change():
                self._run.step()
