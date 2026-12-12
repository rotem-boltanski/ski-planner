from pathlib import Path

import pytest

from ski_planner.graph import Edge, Graph, Node, load_graph
from ski_planner.routing import shortest_path

TOY_RESORT = Path(__file__).parent.parent / "data" / "toy_resort.json"


def make_graph(node_ids, edges):
    """Build a small graph. `edges` are (source, target, minutes[, status])."""
    nodes = {nid: Node(id=nid, name=nid, elevation=0) for nid in node_ids}
    edge_list = []
    for item in edges:
        source, target, minutes = item[0], item[1], item[2]
        status = item[3] if len(item) > 3 else "open"
        edge_list.append(
            Edge(
                source=source,
                target=target,
                type="run",
                difficulty="blue",
                minutes=minutes,
                status=status,
            )
        )
    return Graph(nodes=nodes, edges=edge_list)


def test_start_equals_goal():
    graph = make_graph(["a"], [])

    assert shortest_path(graph, "a", "a") == (0, ["a"])


def test_simple_path():
    graph = make_graph(["a", "b", "c"], [("a", "b", 3), ("b", "c", 4)])

    assert shortest_path(graph, "a", "c") == (7, ["a", "b", "c"])


def test_chooses_the_shorter_of_two_routes():
    graph = make_graph(
        ["a", "b", "c"],
        [("a", "c", 10), ("a", "b", 2), ("b", "c", 3)],
    )

    assert shortest_path(graph, "a", "c") == (5, ["a", "b", "c"])


def test_edges_are_directed():
    graph = make_graph(["a", "b"], [("b", "a", 1)])

    assert shortest_path(graph, "a", "b") is None
    assert shortest_path(graph, "b", "a") == (1, ["b", "a"])


def test_closed_edge_is_not_used():
    graph = make_graph(
        ["a", "b", "c"],
        [("a", "c", 1, "closed"), ("a", "b", 4), ("b", "c", 4)],
    )

    assert shortest_path(graph, "a", "c") == (8, ["a", "b", "c"])


def test_unknown_status_edge_is_not_used():
    graph = make_graph(
        ["a", "b"],
        [("a", "b", 1, "unknown")],
    )

    assert shortest_path(graph, "a", "b") is None


def test_no_route_returns_none():
    graph = make_graph(["a", "b", "c"], [("a", "b", 1)])

    assert shortest_path(graph, "a", "c") is None


def test_unknown_node_raises_value_error():
    graph = make_graph(["a"], [])

    with pytest.raises(ValueError):
        shortest_path(graph, "a", "nowhere")
    with pytest.raises(ValueError):
        shortest_path(graph, "nowhere", "a")


def test_toy_resort_routes():
    graph = load_graph(TOY_RESORT)

    assert shortest_path(graph, "base", "top") == (14, ["base", "mid", "top"])
    assert shortest_path(graph, "restaurant", "ridge") == (
        23,
        ["restaurant", "base", "mid", "top", "ridge"],
    )
    assert shortest_path(graph, "restaurant", "cliff") is None
