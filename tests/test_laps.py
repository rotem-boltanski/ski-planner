import pytest

from ski_planner.graph import Edge, Graph, Node
from ski_planner.laps import all_laps, lap_for_lift
from ski_planner.profile import Discipline, Profile

PROFILE = Profile(Discipline.SKI, 3)


def lift(source, target, minutes, status="open"):
    return Edge(source, target, "lift", None, minutes, status, "chair_lift")


def run(source, target, minutes, difficulty="blue"):
    return Edge(source, target, "run", difficulty, minutes, "open")


def make_graph(edges):
    nodes = {
        "base": Node("base", "Base", 1000),
        "top": Node("top", "Top", 1500),
        "mid": Node("mid", "Mid", 1200),
    }
    return Graph(nodes=nodes, edges=edges)


def test_lap_takes_the_fastest_way_down_and_splits_the_time():
    up = lift("base", "top", 5)
    graph = make_graph([up, run("top", "base", 6, "green"), run("top", "base", 4, "blue")])
    lap = lap_for_lift(graph, up, PROFILE)
    assert lap.ski_minutes == pytest.approx(4)
    assert lap.dead_minutes == pytest.approx(5)
    assert lap.total_minutes == pytest.approx(9)


def test_closed_lift_has_no_lap():
    up = lift("base", "top", 5, status="closed")
    graph = make_graph([up, run("top", "base", 4)])
    assert lap_for_lift(graph, up, PROFILE) is None


def test_no_way_down_means_no_lap():
    up = lift("base", "top", 5)
    graph = make_graph([up])
    assert lap_for_lift(graph, up, PROFILE) is None


def test_walk_back_counts_as_dead_time():
    up = lift("base", "top", 5)
    walk = Edge("top", "base", "walk", None, 3, "open")
    graph = make_graph([up, walk])
    lap = lap_for_lift(graph, up, PROFILE)
    assert lap.ski_minutes == 0
    assert lap.dead_minutes == pytest.approx(8)


def test_all_laps_puts_the_most_skiing_per_minute_first():
    long_lift = lift("base", "top", 5)
    short_lift = lift("base", "mid", 2)
    graph = make_graph(
        [long_lift, run("top", "base", 4), short_lift, run("mid", "base", 6)]
    )
    laps = all_laps(graph, PROFILE)
    assert [lap.lift for lap in laps] == [short_lift, long_lift]
    assert laps[0].ski_ratio > laps[1].ski_ratio
