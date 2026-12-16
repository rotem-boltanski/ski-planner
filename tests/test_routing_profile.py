from pathlib import Path

import pytest

from ski_planner.graph import Edge, Graph, Node, load_graph
from ski_planner.profile import SPEED_FACTOR, Discipline, Profile
from ski_planner.routing import shortest_path

TOY_RESORT = Path(__file__).parent.parent / "data" / "toy_resort.json"


def run(source, target, difficulty, minutes):
    return Edge(
        source=source,
        target=target,
        type="run",
        difficulty=difficulty,
        minutes=minutes,
        status="open",
    )


def lift(source, target, minutes, lift_type="chair"):
    return Edge(
        source=source,
        target=target,
        type="lift",
        difficulty=None,
        minutes=minutes,
        status="open",
        lift_type=lift_type,
    )


def make_graph(node_ids, edges):
    nodes = {nid: Node(id=nid, name=nid, elevation=0) for nid in node_ids}
    return Graph(nodes=nodes, edges=edges)


def skier(level):
    return Profile(discipline=Discipline.SKI, level=level)


def test_run_time_depends_on_the_skier_level():
    graph = make_graph(["a", "b"], [run("a", "b", "blue", 10)])

    minutes_level_2, _ = shortest_path(graph, "a", "b", skier(2))
    minutes_level_5, _ = shortest_path(graph, "a", "b", skier(5))

    assert minutes_level_2 == pytest.approx(10 * SPEED_FACTOR[2])
    assert minutes_level_5 == pytest.approx(10 * SPEED_FACTOR[5])


def test_beginner_cannot_use_a_run_that_is_too_hard():
    graph = make_graph(["a", "b"], [run("a", "b", "black", 3)])

    assert shortest_path(graph, "a", "b", skier(1)) is None
    assert shortest_path(graph, "a", "b", skier(4)) is not None


def test_route_depends_on_the_skier():
    # A short black run (a -> c) and a long way around on green runs (a -> b -> c).
    graph = make_graph(
        ["a", "b", "c"],
        [
            run("a", "c", "black", 2),
            run("a", "b", "green", 6),
            run("b", "c", "green", 6),
        ],
    )

    expert_route = shortest_path(graph, "a", "c", skier(5))
    beginner_route = shortest_path(graph, "a", "c", skier(1))

    assert expert_route[1] == ["a", "c"]
    assert beginner_route[1] == ["a", "b", "c"]


def test_lift_time_is_the_same_for_every_level():
    graph = make_graph(["a", "b"], [lift("a", "b", 8)])

    assert shortest_path(graph, "a", "b", skier(1))[0] == pytest.approx(8)
    assert shortest_path(graph, "a", "b", skier(5))[0] == pytest.approx(8)


def test_snowboarder_avoids_a_slow_drag_lift():
    # Drag lift: 5 min (6.25 for a snowboarder). Chair via an extra node: 3 + 3 = 6 min.
    graph = make_graph(
        ["a", "b", "c"],
        [
            lift("a", "b", 5, lift_type="drag"),
            lift("a", "c", 3),
            lift("c", "b", 3),
        ],
    )
    snowboarder = Profile(discipline=Discipline.SNOWBOARD, level=3)

    assert shortest_path(graph, "a", "b", skier(3))[1] == ["a", "b"]
    assert shortest_path(graph, "a", "b", snowboarder)[1] == ["a", "c", "b"]


def test_toy_resort_for_a_beginner():
    graph = load_graph(TOY_RESORT)

    # The only way down from the summit to the base is a red run, so a level 1
    # skier can go up but cannot come back to the base from the top.
    assert shortest_path(graph, "base", "top", skier(1)) is not None
    assert shortest_path(graph, "top", "base", skier(1)) is None
    assert shortest_path(graph, "top", "base", skier(3)) is not None
