"""A to-do app. Run it with: uv run dreamland run examples/todo.py."""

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
