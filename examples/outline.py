"""An editor app with a canvas that the keyboard works on.

Run `uv run dreamland run examples/outline.py`.
"""

from functools import partial
from typing import override

from pydantic import BaseModel, ConfigDict, PrivateAttr

from dreamland import (
    Button,
    Frame,
    LocalApp,
    Page,
    Question,
    Search,
    Section,
    Text,
    TextBox,
    UserError,
)

HELP = (
    "Arrow keys: select. F2 or Option+R: rename. "
    "E: edit the text, then Escape. Command+K: find. Delete: delete. "
    "Command+Z: undo."
)
MOST_UNDO = 100


class Item(BaseModel):
    """A record that nobody changes and that has no extra field."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class Node(Item):
    id: str
    title: str
    parent: str | None
    text: str = ""


class Drawn(Item):
    """A node as the canvas draws it."""

    id: str
    title: str
    parent: str | None
    depth: int


class Drawing(Item):
    nodes: tuple[Drawn, ...]
    selected: str | None


class State(Item):
    """What undo brings back."""

    nodes: tuple[Node, ...]
    selected: str | None


# A node comes after its parent, and before the next node of its parent.
FIRST = (
    Node(id="house", title="House", parent=None, text="What the house needs."),
    Node(id="kitchen", title="Kitchen", parent="house"),
    Node(id="sink", title="Sink", parent="kitchen", text="It drips."),
    Node(id="oven", title="Oven", parent="kitchen"),
    Node(id="garden", title="Garden", parent="house"),
    Node(id="pond", title="Pond", parent="garden", text="Three fish."),
)


class Outline(LocalApp):
    nodes: tuple[Node, ...] = FIRST
    selected: str | None = "house"

    _before: list[State] = PrivateAttr(default_factory=list)
    # What is over the page: "rename", "find", "delete" or nothing.
    _over: str = PrivateAttr(default="")

    @override
    def page(self) -> Page:
        node = self.find_selected()
        return Page(
            "Outline",
            Text(HELP, kind="quiet"),
            fill=Frame(
                "Canvas",
                "index.html",
                text=self.draw(),
                on_message=self.select,
            ),
            # The id in the label keeps what is typed with its own node.
            side=None
            if node is None
            else Section(
                node.title,
                TextBox(
                    f"Text of {node.id}",
                    text=node.text,
                    on_enter=partial(self.set_text, node.id),
                    key="e",
                    kind="lines",
                ),
                as_typed=True,
            ),
            keys={
                "ArrowDown": partial(self.step, 1),
                "ArrowUp": partial(self.step, -1),
                "ArrowLeft": self.select_parent,
                "ArrowRight": self.select_child,
                "F2": partial(self.ask, "rename"),
                "Alt+r": partial(self.ask, "rename"),
                "Delete": partial(self.ask, "delete"),
                "Backspace": partial(self.ask, "delete"),
                "Mod+k": self.look,
                "Mod+z": self.undo,
            },
            over=self.over(node),
        )

    def over(self, node: Node | None) -> Question | Search | None:
        if self._over == "find":
            return Search(
                "Find a node",
                {each.id: each.title for each in self.nodes},
                on_choose=self.select,
                on_cancel=self.close,
            )
        if node is None:
            return None
        if self._over == "rename":
            return Question(
                f"Rename {node.title}",
                TextBox(
                    "New name",
                    text=node.title,
                    button="Rename",
                    on_enter=partial(self.rename, node.id),
                ),
                Button("Cancel", self.close),
                on_cancel=self.close,
            )
        if self._over == "delete":
            gone = len(self.below(node.id))
            return Question(
                f"Delete {node.title}?",
                Text(f"Nodes that go: {gone}."),
                (
                    Button(
                        "Delete", partial(self.delete, node.id), kind="main"
                    ),
                    Button("Cancel", self.close),
                ),
                on_cancel=self.close,
            )
        return None

    def draw(self) -> str:
        depths: dict[str | None, int] = {None: -1}
        drawn: list[Drawn] = []
        for node in self.nodes:
            depths[node.id] = depths[node.parent] + 1
            drawn.append(
                Drawn(
                    id=node.id,
                    title=node.title,
                    parent=node.parent,
                    depth=depths[node.id],
                )
            )
        drawing = Drawing(nodes=tuple(drawn), selected=self.selected)
        return drawing.model_dump_json()

    def find_selected(self) -> Node | None:
        return next((n for n in self.nodes if n.id == self.selected), None)

    def require(self, id_: str) -> None:
        # Another tab may have deleted it.
        if all(node.id != id_ for node in self.nodes):
            message = "That node is gone."
            raise UserError(message)

    def select(self, id_: str) -> None:
        self.require(id_)
        self._over = ""
        self.selected = id_

    def step(self, by: int) -> None:
        ids = [node.id for node in self.nodes]
        if not ids:
            return
        place = 0
        if self.selected in ids:
            place = ids.index(self.selected) + by
        self.selected = ids[max(0, min(place, len(ids) - 1))]

    def select_parent(self) -> None:
        node = self.find_selected()
        if node is not None and node.parent is not None:
            self.selected = node.parent

    def select_child(self) -> None:
        node = self.find_selected()
        children = [n.id for n in self.nodes if node and n.parent == node.id]
        if children:
            self.selected = children[0]

    def ask(self, what: str) -> None:
        if self.find_selected() is None:
            message = "Select a node first."
            raise UserError(message)
        self._over = what

    def look(self) -> None:
        self._over = "find"

    def close(self) -> None:
        self._over = ""

    def rename(self, id_: str, title: str) -> None:
        if not title.strip():
            message = "A node needs a name."
            raise UserError(message)
        self.change_node(id_, "title", title.strip())
        self._over = ""

    def set_text(self, id_: str, text: str) -> None:
        self.change_node(id_, "text", text)

    def change_node(self, id_: str, field: str, value: str) -> None:
        self.require(id_)
        nodes = tuple(
            node.model_copy(update={field: value}) if node.id == id_ else node
            for node in self.nodes
        )
        # Otherwise, undo would seem to do nothing.
        if nodes != self.nodes:
            self.remember()
            self.nodes = nodes

    def below(self, id_: str) -> set[str]:
        """Find a node and all nodes under it.

        Returns
        -------
        set[str]
            Their ids.
        """
        found = {id_}
        for node in self.nodes:
            if node.parent in found:
                found.add(node.id)
        return found

    def delete(self, id_: str) -> None:
        self.require(id_)
        self.remember()
        gone = self.below(id_)
        self.selected = next(n.parent for n in self.nodes if n.id == id_)
        self.nodes = tuple(n for n in self.nodes if n.id not in gone)
        self._over = ""

    def remember(self) -> None:
        state = State(nodes=self.nodes, selected=self.selected)
        self._before = [*self._before, state][-MOST_UNDO:]

    def undo(self) -> None:
        if not self._before:
            message = "There is nothing to undo."
            raise UserError(message)
        state = self._before.pop()
        self.nodes, self.selected = state.nodes, state.selected
