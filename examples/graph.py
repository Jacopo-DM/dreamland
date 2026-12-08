"""A node editor app that shows element_51's canvas in a frame.

Its nodes run on the computer, slowly, so that their results can be seen to
come in one after the other.

Run `sh examples/graph/copy.sh` once, then `uv run dreamland run
examples/graph.py`.
"""

import math
import time
from collections.abc import Mapping
from functools import partial
from graphlib import CycleError, TopologicalSorter
from typing import Annotated, Literal, override
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, TypeAdapter

from dreamland import Button, Frame, LocalApp, Page, UserError

# How long each node pretends to work, in seconds.
PAUSE = 0.5


class Item(BaseModel):
    """A record of the graph that nobody changes and that has no extra field."""

    # JSON cannot hold an infinite number, so the saved graph must not either.
    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)


class Port(Item):
    name: str
    kind: str


class NodeType(Item):
    name: str
    inputs: tuple[Port, ...]
    outputs: tuple[Port, ...]
    defaults: Mapping[str, float]


class PlacedNode(Item):
    id: str
    node_type: str
    x: float
    y: float
    values: Mapping[str, float]


class PortRef(Item):
    node: str
    port: str


class Link(Item):
    source: PortRef
    target: PortRef


class Outcome(Item):
    """What became of one node in a run."""

    node: str
    status: Literal["ok", "error", "skipped"]
    outputs: Mapping[str, float] = Field(default_factory=dict)
    error: str | None = None


class Result(Item):
    """The message that makes the canvas show what nodes put out.

    A partial one leaves the other nodes as they are. Any other ends the run.
    """

    op: str = "run_result"
    outcomes: tuple[Outcome, ...]
    partial: bool


class Graph(Item):
    nodes: tuple[PlacedNode, ...]
    links: tuple[Link, ...]

    def require(self, node: str) -> None:
        if all(each.id != node for each in self.nodes):
            message = f"There is no node {node}."
            raise UserError(message)

    def in_order(self) -> tuple[PlacedNode, ...]:
        """Sort the nodes, so that each comes after those it needs.

        Returns
        -------
        tuple[PlacedNode, ...]
            The nodes.

        Raises
        ------
        UserError
            If some nodes need each other.
        """
        nodes = {node.id: node for node in self.nodes}
        order: TopologicalSorter[str] = TopologicalSorter()
        for id_ in nodes:
            order.add(id_)
        for link in self.links:
            order.add(link.target.node, link.source.node)
        try:
            return tuple(nodes[id_] for id_ in order.static_order())
        except CycleError as error:
            message = "Nodes cannot need each other."
            raise UserError(message) from error

    def run(self, node: PlacedNode, done: Mapping[str, float]) -> Outcome:
        """Work out the output of one node.

        Parameters
        ----------
        node : PlacedNode
            The node.
        done : Mapping[str, float]
            The outputs of the nodes that have run.

        Returns
        -------
        Outcome
            Its output, or why it has none.
        """
        kind = next(each for each in NODE_TYPES if each.name == node.node_type)
        values = {**kind.defaults, **node.values}
        for link in self.links:
            if link.target.node != node.id:
                continue
            if link.source.node not in done:
                return Outcome(node=node.id, status="skipped")
            values[link.target.port] = done[link.source.node]
        # A number adds up its one input, so its output is that input.
        total = sum(values[port.name] for port in kind.inputs)
        if math.isinf(total):
            error = "The result is too large."
            return Outcome(node=node.id, status="error", error=error)
        return Outcome(node=node.id, status="ok", outputs={"out": total})


class AddNode(Item):
    kind: Literal["add_node"]
    id: str
    node_type: str
    x: float
    y: float

    def apply(self, graph: Graph) -> Graph:
        if any(node.id == self.id for node in graph.nodes):
            message = f"There already is a node {self.id}."
            raise UserError(message)
        node = PlacedNode(
            id=self.id, node_type=self.node_type, x=self.x, y=self.y, values={}
        )
        return Graph(nodes=(*graph.nodes, node), links=graph.links)


class MoveNode(Item):
    kind: Literal["move_node"]
    id: str
    x: float
    y: float

    def apply(self, graph: Graph) -> Graph:
        graph.require(self.id)
        place = {"x": self.x, "y": self.y}
        nodes = tuple(
            node.model_copy(update=place) if node.id == self.id else node
            for node in graph.nodes
        )
        return Graph(nodes=nodes, links=graph.links)


class AddLink(Item):
    kind: Literal["add_link"]
    source: PortRef
    target: PortRef

    def apply(self, graph: Graph) -> Graph:
        graph.require(self.source.node)
        graph.require(self.target.node)
        if any(link.target == self.target for link in graph.links):
            message = (
                f"{self.target.node}.{self.target.port} is already linked."
            )
            raise UserError(message)
        link = Link(source=self.source, target=self.target)
        changed = Graph(nodes=graph.nodes, links=(*graph.links, link))
        changed.in_order()
        return changed


class DeleteNode(Item):
    kind: Literal["delete_node"]
    id: str

    def apply(self, graph: Graph) -> Graph:
        graph.require(self.id)
        return Graph(
            nodes=tuple(node for node in graph.nodes if node.id != self.id),
            links=tuple(
                link
                for link in graph.links
                if self.id not in {link.source.node, link.target.node}
            ),
        )


class DeleteLink(Item):
    kind: Literal["delete_link"]
    source: PortRef
    target: PortRef

    def apply(self, graph: Graph) -> Graph:
        gone = Link(source=self.source, target=self.target)
        if gone not in graph.links:
            message = "That link is already gone."
            raise UserError(message)
        links = tuple(link for link in graph.links if link != gone)
        return Graph(nodes=graph.nodes, links=links)


class SetValue(Item):
    """What was typed into an input, or None if its box was emptied."""

    kind: Literal["set_value"]
    node: str
    port: str
    value: float | None

    def apply(self, graph: Graph) -> Graph:
        graph.require(self.node)
        nodes = tuple(
            self.put(node) if node.id == self.node else node
            for node in graph.nodes
        )
        return Graph(nodes=nodes, links=graph.links)

    def put(self, node: PlacedNode) -> PlacedNode:
        values = {
            port: value
            for port, value in node.values.items()
            if port != self.port
        }
        if self.value is not None:
            values[self.port] = self.value
        return node.model_copy(update={"values": values})


class Run(Item):
    """The wish to run the graph."""

    kind: Literal["run"]


# The canvas checks an edit too, but another tab may have changed the graph.
type Wish = (
    AddNode | MoveNode | DeleteNode | AddLink | DeleteLink | SetValue | Run
)
WISH: TypeAdapter[Wish] = TypeAdapter(
    Annotated[Wish, Field(discriminator="kind")]
)


class Snapshot(Item):
    """The message that makes the canvas show a graph."""

    op: str = "snapshot"
    version: int = 2
    theme: str = "antimony"
    node_types: tuple[NodeType, ...]
    graph: Graph


NODE_TYPES = (
    NodeType(
        name="number",
        inputs=(Port(name="value", kind="float"),),
        outputs=(Port(name="out", kind="float"),),
        defaults={"value": 1},
    ),
    NodeType(
        name="add",
        inputs=(Port(name="a", kind="float"), Port(name="b", kind="float")),
        outputs=(Port(name="out", kind="float"),),
        defaults={"a": 0, "b": 0},
    ),
)

# The view starts at zoom 1 with no pan, so these places are on screen.
FIRST = Graph(
    nodes=(
        PlacedNode(id="n1", node_type="number", x=40, y=40, values={}),
        PlacedNode(id="n2", node_type="add", x=340, y=160, values={}),
    ),
    links=(
        Link(
            source=PortRef(node="n1", port="out"),
            target=PortRef(node="n2", port="a"),
        ),
    ),
)


class Editor(LocalApp):
    graph: Graph = FIRST

    # The run whose results show or are still to come.
    _run: str = PrivateAttr(default="")
    _running: bool = PrivateAttr(default=False)
    _messages: dict[str, str] = PrivateAttr(default_factory=dict)

    @override
    def page(self) -> Page:
        snapshot = Snapshot(node_types=NODE_TYPES, graph=self.graph)
        return Page(
            "Graph",
            Button("Start over", self.start_over),
            fill=Frame(
                "Canvas",
                "element_51/index.html",
                text=snapshot.model_dump_json(),
                messages=self._messages,
                on_message=self.hear,
            ),
        )

    def hear(self, text: str) -> None:
        wish = WISH.validate_json(text)
        if isinstance(wish, Run):
            self.run()
        elif isinstance(wish, MoveNode):
            self.graph = wish.apply(self.graph)
        else:
            self.replace(wish.apply(self.graph))

    def run(self) -> None:
        self._run = uuid4().hex
        self._running = True
        self._messages = {}
        self.in_background(partial(self.work, self._run, self.graph))

    def work(self, run: str, graph: Graph) -> None:
        outcomes: list[Outcome] = []
        done: dict[str, float] = {}
        try:
            for node in graph.in_order():
                time.sleep(PAUSE)
                outcome = graph.run(node, done)
                outcomes.append(outcome)
                if outcome.status == "ok":
                    done[node.id] = outcome.outputs["out"]
                with self.change():
                    if self._run != run:
                        return
                    self.tell(node.id, outcome, partial=True)
        finally:
            # Also after an error, because the canvas waits for the end.
            with self.change():
                if self._run == run:
                    self.tell("end", *outcomes, partial=False)
                    self._running = False

    def tell(self, name: str, *outcomes: Outcome, partial: bool) -> None:
        result = Result(outcomes=outcomes, partial=partial)
        # Two runs may have equal results, so each has ids of its own.
        self._messages[f"{self._run} {name}"] = result.model_dump_json()

    def replace(self, graph: Graph) -> None:
        """Take another graph, for which the results no longer hold."""
        self.graph = graph
        self._messages = {}
        self._run = uuid4().hex
        if self._running:
            # The canvas waits for the end of the run.
            self.tell("end", partial=False)
            self._running = False

    def start_over(self) -> None:
        before = self.graph
        self.replace(FIRST)
        undo = Button("Undo", lambda: self.put_back(before))
        self.show("The graph is back to its first two nodes.", undo)

    def put_back(self, graph: Graph) -> None:
        # Undo would drop the newer changes, which may be from another tab.
        if self.graph != FIRST:
            message = "It is too late to undo: the graph has changed since."
            raise UserError(message)
        self.replace(graph)
