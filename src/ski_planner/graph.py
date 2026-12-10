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

VALID_EDGE_TYPES = {"lift", "run"}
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
    raise NotImplementedError("load_graph is not implemented yet")
