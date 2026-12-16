import json

import pytest

from ski_planner.cost import edge_cost
from ski_planner.graph import Edge, GraphFormatError, load_graph
from ski_planner.profile import Discipline, Profile
from ski_planner.routing import shortest_path


def make_walk(minutes=1, status="open"):
    return Edge(
        source="a",
        target="b",
        type="walk",
        difficulty=None,
        minutes=minutes,
        status=status,
    )


def skier(level):
    return Profile(discipline=Discipline.SKI, level=level)


def snowboarder(level):
    return Profile(discipline=Discipline.SNOWBOARD, level=level)


def write_graph(tmp_path, edges):
    nodes = [
        {"id": "a", "name": "A", "elevation": 1000},
        {"id": "b", "name": "B", "elevation": 1500},
        {"id": "c", "name": "C", "elevation": 1500},
        {"id": "d", "name": "D", "elevation": 1000},
    ]
    path = tmp_path / "graph.json"
    path.write_text(json.dumps({"nodes": nodes, "edges": edges}))
    return path


def edge_json(source, target, type, minutes, difficulty=None, lift_type=None, status="open"):
    return {
        "from": source,
        "to": target,
        "type": type,
        "lift_type": lift_type,
        "difficulty": difficulty,
        "minutes": minutes,
        "status": status,
    }


def test_graph_file_may_contain_walk_edges(tmp_path):
    path = write_graph(tmp_path, [edge_json("b", "c", "walk", 1)])

    graph = load_graph(path)

    assert graph.edges[0].type == "walk"


def test_unknown_edge_type_is_still_invalid(tmp_path):
    path = write_graph(tmp_path, [edge_json("b", "c", "teleport", 1)])

    with pytest.raises(GraphFormatError):
        load_graph(path)


def test_walk_time_does_not_depend_on_level_or_discipline():
    walk = make_walk(minutes=2)

    assert edge_cost(walk, skier(1)) == pytest.approx(2)
    assert edge_cost(walk, skier(5)) == pytest.approx(2)
    assert edge_cost(walk, snowboarder(3)) == pytest.approx(2)


def test_closed_or_unknown_walk_cannot_be_used():
    assert edge_cost(make_walk(status="closed"), skier(3)) is None
    assert edge_cost(make_walk(status="unknown"), skier(3)) is None


def test_route_can_use_a_walk_between_a_lift_and_a_run(tmp_path):
    # a --lift--> b --walk--> c --green run--> d
    path = write_graph(
        tmp_path,
        [
            edge_json("a", "b", "lift", 8, lift_type="gondola"),
            edge_json("b", "c", "walk", 1),
            edge_json("c", "d", "run", 5, difficulty="green"),
        ],
    )
    graph = load_graph(path)

    minutes, nodes = shortest_path(graph, "a", "d", skier(1))

    assert nodes == ["a", "b", "c", "d"]
    assert minutes == pytest.approx(8 + 1 + 5 * 1.6)


def test_without_the_walk_there_is_no_route(tmp_path):
    path = write_graph(
        tmp_path,
        [
            edge_json("a", "b", "lift", 8, lift_type="gondola"),
            edge_json("c", "d", "run", 5, difficulty="green"),
        ],
    )
    graph = load_graph(path)

    assert shortest_path(graph, "a", "d", skier(1)) is None
