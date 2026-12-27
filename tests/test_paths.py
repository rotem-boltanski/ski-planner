from ski_planner.graph import Edge, Graph, Node
from ski_planner.paths import cheapest_path


def run(source, target, minutes, difficulty="blue"):
    return Edge(source, target, "run", difficulty, minutes, "open")


GRAPH = Graph(
    nodes={n: Node(n, n.upper(), 1000) for n in "abc"},
    edges=[run("a", "b", 5), run("a", "b", 2, "green"), run("b", "c", 1)],
)


def minutes(edge):
    return edge.minutes


def test_same_start_and_goal_is_an_empty_path():
    assert cheapest_path(GRAPH, "a", "a", minutes) == (0.0, [])


def test_picks_the_cheapest_of_two_runs_between_the_same_nodes():
    total, path = cheapest_path(GRAPH, "a", "c", minutes)
    assert total == 3
    assert [edge.minutes for edge in path] == [2, 1]


def test_unusable_edges_and_unreachable_goals_give_none():
    no_green = lambda edge: None if edge.difficulty == "green" else edge.minutes
    total, _ = cheapest_path(GRAPH, "a", "c", no_green)
    assert total == 6
    assert cheapest_path(GRAPH, "c", "a", minutes) is None
