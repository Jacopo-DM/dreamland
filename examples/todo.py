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
    Record,
    TextBox,
    UserError,
)


class Task(Record):
    text: str
    done: bool = False


class Todo(App):
    tasks: list[Task] = Field(default_factory=list)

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
                    Button("Delete", partial(self.delete, task), kind="remove"),
                )
                for task in tasks
            }),
        )

    def add(self, text: str) -> None:
        if not text.strip():
            message = "Type a task first."
            raise UserError(message)
        self.tasks.append(Task(text=text))

    def delete(self, task: Task) -> None:
        place = self.tasks.index(task)
        del self.tasks[place]
        undo = Button("Undo", lambda: self.tasks.insert(place, task))
        self.show(f"Deleted: {task.text}", undo)
