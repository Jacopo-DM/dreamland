"""A quiz about code, with made-up questions.

Run it with: uv run dreamland run examples/quiz.py.
"""

from collections.abc import Mapping
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import Literal, override

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr

from dreamland import Button, Code, LocalApp, Page, Record, Section, Text

DATA = Path(__file__).with_suffix("") / "data.json"


class Question(BaseModel):
    """A question whose answer is any one of some lines."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    file: str
    lines: tuple[int, ...]
    prompt: str
    reveal: str


class Questions(BaseModel):
    """The questions, and the texts of the files that they are about."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    files: Mapping[str, str]
    questions: tuple[Question, ...]


class Answer(Record):
    """A line that the user clicked."""

    prompt: str
    line: int
    correct: bool
    at: datetime


class Quiz(LocalApp):
    # All answers ever given. The quiz itself starts over each time.
    answers: list[Answer] = Field(default_factory=list)

    _data: Questions = PrivateAttr(
        default_factory=lambda: Questions.model_validate_json(
            DATA.read_text("utf-8")
        )
    )
    _index: int = PrivateAttr(default=0)
    _right: int = PrivateAttr(default=0)
    # The line that the user clicked for this question.
    _line: int | None = PrivateAttr(default=None)

    @override
    def page(self) -> Page:
        questions = self._data.questions
        if self._index == len(questions):
            result = f"{self._right} of {len(questions)} right."
            again = Button("Start again", self.start_again)
            return Page("Code quiz", Section("Done", Text(result), again))
        question = questions[self._index]
        return Page(
            "Code quiz",
            (
                Section(
                    f"Question {self._index + 1} of {len(questions)}",
                    Text(question.prompt),
                    *self.feedback(question),
                ),
                Section(
                    question.file,
                    self.code(question),
                    kind="read",
                    wide=True,
                    as_typed=True,
                ),
            ),
        )

    def code(self, question: Question) -> Code:
        text = self._data.files[question.file]
        if self._line is None:
            return Code(text, on_line=partial(self.answer, self._index))
        marks: dict[int, Literal["good", "error"]] = {self._line: "error"}
        for line in question.lines:
            marks[line] = "good"
        return Code(text, marks=marks, show=question.lines[0])

    def feedback(self, question: Question) -> tuple[Text | Button, ...]:
        if self._line is None:
            return ()
        last = self._index + 1 == len(self._data.questions)
        return (
            Text("Right", kind="good")
            if self._line in question.lines
            else Text("Not that line", kind="error"),
            Text(question.reveal),
            Button(
                "Finish" if last else "Next question",
                partial(self.go_on, self._index),
                kind="main",
                key="Enter",
            ),
        )

    def answer(self, index: int, line: int) -> None:
        # A quick second click, or another tab, may still mean an old question.
        if index != self._index or self._line is not None:
            return
        question = self._data.questions[self._index]
        correct = line in question.lines
        self._line = line
        self._right += correct
        self.answers.append(
            Answer(
                prompt=question.prompt,
                line=line,
                correct=correct,
                at=datetime.now(UTC),
            )
        )

    def go_on(self, index: int) -> None:
        if index != self._index:
            return
        self._index += 1
        self._line = None

    def start_again(self) -> None:
        self._index = self._right = 0
