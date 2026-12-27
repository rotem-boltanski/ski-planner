"""Load a ski resort graph from a JSON file.

JSON format (see data/toy_resort.json for a full example):

    {
      "nodes": [{"id": "base", "name": "Base", "elevation": 1000}, ...],
      "edges": [
        {"from": "base", "to": "mid", "type": "lift", "lift_type": "gondola",
         "difficulty": null, "minutes": 8, "status": "open"},
        ...
      ]
    }

Note: in the JSON an edge uses the keys "from" and "to", while the Edge
dataclass below calls them `source` and `target` (`from` is a reserved word
in Python, so it cannot be a field name).
"""

from dataclasses import dataclass
from pathlib import Path
import json

VALID_EDGE_TYPES = {"lift", "run", "walk"}
VALID_STATUSES = {"open", "closed", "unknown"}


class GraphFormatError(ValueError):
    """Raised when a graph file is not valid (bad JSON, missing fields, ...)."""


@dataclass(frozen=True)
class Node:
    id: str
    name: str
    elevation: float


@dataclass(frozen=True)
class Edge:
    source: str
    target: str
    type: str  # "lift" or "run"
    difficulty: str | None  # e.g. "green", "blue", "red", "black"; None for lifts
    minutes: float
    status: str  # "open", "closed" or "unknown"
    lift_type: str | None = None  # e.g. "gondola"; None for runs


@dataclass
class Graph:
    nodes: dict[str, Node]  # node id -> Node
    edges: list[Edge]


def load_graph(path: str | Path) -> Graph:
    """Read a graph JSON file and return a validated Graph.

    TODO (Rotem): implement this function. Run `pytest` and make the tests in
    tests/test_graph_loading.py pass one at a time.

    Rules the tests expect:
    - A missing file raises FileNotFoundError (Python does this for you).
    - Invalid JSON, a missing required field, a duplicate node id, an edge that
      points to an unknown node, an invalid status or edge type, or
      non-positive minutes all raise GraphFormatError.
    """
    with open(path) as f:
        try:
            raw = json.load(f)
        except json.JSONDecodeError as e:
            raise GraphFormatError(f"invalid JSON: {e}") from e

    try:
        nodes = {}
        for n in raw["nodes"]:
            if n["id"] in nodes:
                raise GraphFormatError(f"duplicate node id: {n['id']}")
            nodes[n["id"]] = Node(
                id=n["id"],
                name=n["name"],
                elevation=n["elevation"],
            )

        edges = []
        for e in raw["edges"]:
            if e["from"] not in nodes or e["to"] not in nodes:
                raise GraphFormatError(
                    f"edge {e['from']} -> {e['to']} uses an unknown node"
                )
            if e["type"] not in VALID_EDGE_TYPES:
                raise GraphFormatError(f"invalid edge type: {e['type']}")
            if e["status"] not in VALID_STATUSES:
                raise GraphFormatError(f"invalid status: {e['status']}")
            if e["minutes"] <= 0:
                raise GraphFormatError("minutes must be positive")

            edges.append(
                Edge(
                    source=e["from"],
                    target=e["to"],
                    type=e["type"],
                    difficulty=e.get("difficulty"),
                    minutes=e["minutes"],
                    status=e["status"],
                    lift_type=e.get("lift_type"),
                )
            )
    except KeyError as e:
        raise GraphFormatError(f"missing required field: {e}") from e

    return Graph(nodes=nodes, edges=edges)