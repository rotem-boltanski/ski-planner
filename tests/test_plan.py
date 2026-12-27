import pytest

from ski_planner.graph import Edge, Graph, Node
from ski_planner.plan import plan_day, plan_trip, run_key
from ski_planner.profile import Discipline, Profile

PROFILE = Profile(Discipline.SKI, 3)


def lift(source, target, minutes):
    return Edge(source, target, "lift", None, minutes, "open", "chair_lift")


def run(source, target, minutes, difficulty="blue"):
    return Edge(source, target, "run", difficulty, minutes, "open")


def make_graph(edges):
    nodes = {
        "base": Node("base", "Base", 1000),
        "top": Node("top", "Top", 1500),
        "mid": Node("mid", "Mid", 1200),
    }
    return Graph(nodes=nodes, edges=edges)


def rides_of(plan):
    """Every lift ride of the plan, in order."""
    return [ride for step in plan.steps for ride in step.rides]


LONG_LIFT = lift("base", "top", 5)
SHORT_LIFT = lift("base", "mid", 2)
LONG_RUN = run("top", "base", 4)
SHORT_RUN = run("mid", "base", 6)
GRAPH = make_graph([LONG_LIFT, LONG_RUN, SHORT_LIFT, SHORT_RUN])


def test_day_moves_to_new_ground_instead_of_repeating():
    plan = plan_day(GRAPH, PROFILE, "base", 18)
    assert rides_of(plan) == [SHORT_LIFT, LONG_LIFT]


def test_runs_already_skied_are_skipped_first():
    seen = frozenset({run_key(SHORT_RUN)})
    plan = plan_day(GRAPH, PROFILE, "base", 9, seen=seen)
    assert plan.steps[0].lift == LONG_LIFT


def test_nothing_fits_gives_an_empty_plan():
    plan = plan_day(GRAPH, PROFILE, "base", 3)
    assert plan.steps == ()
    assert plan.ski_minutes == 0


def test_plan_reports_ski_and_dead_minutes():
    plan = plan_day(GRAPH, PROFILE, "base", 8)
    assert plan.ski_minutes == pytest.approx(6)
    assert plan.dead_minutes == pytest.approx(2)
    assert plan.steps[0].new_runs == 1


def test_trip_covers_new_runs_each_day():
    plans = plan_trip(GRAPH, PROFILE, "base", days=2, minutes_per_day=9)
    first, second = (plan.steps[0].lift for plan in plans)
    assert [first, second] == [SHORT_LIFT, LONG_LIFT]


def test_second_day_takes_the_other_run_from_the_same_top():
    fast = run("top", "base", 4)
    slow = run("top", "base", 5, "green")
    graph = make_graph([LONG_LIFT, fast, slow])
    plans = plan_trip(graph, PROFILE, "base", days=2, minutes_per_day=10)
    assert plans[0].seen == frozenset({run_key(fast)})
    assert plans[1].seen == frozenset({run_key(fast), run_key(slow)})


def test_day_stays_empty_when_nothing_new_is_left():
    everything = frozenset({run_key(LONG_RUN), run_key(SHORT_RUN)})
    plan = plan_day(GRAPH, PROFILE, "base", 100, seen=everything)
    assert plan.steps == ()


def test_a_step_may_ride_a_lift_just_to_get_into_position():
    # a -lift-> b, run b->c, c -lift-> d, run d->c: no way back to a
    first = lift("a", "b", 5)
    second = lift("c", "d", 4)
    graph = Graph(
        nodes={
            "a": Node("a", "A", 1000),
            "b": Node("b", "B", 1500),
            "c": Node("c", "C", 1200),
            "d": Node("d", "D", 1700),
        },
        edges=[first, run("b", "c", 3), second, run("d", "c", 3)],
    )
    plan = plan_day(graph, PROFILE, "a", 20)
    assert rides_of(plan) == [first, second]
    assert plan.steps[-1].end == "c"
    assert plan.ski_minutes == pytest.approx(6)


def test_a_step_is_refused_when_there_is_no_way_back_home():
    first = lift("a", "b", 5)
    second = lift("c", "d", 4)
    graph = Graph(
        nodes={
            "a": Node("a", "A", 1000),
            "b": Node("b", "B", 1500),
            "c": Node("c", "C", 1200),
            "d": Node("d", "D", 1700),
        },
        edges=[first, run("b", "c", 3), second, run("d", "c", 3)],
    )
    assert plan_day(graph, PROFILE, "a", 20).steps != ()
    assert plan_day(graph, PROFILE, "a", 20, home="a").steps == ()


def test_a_day_can_end_somewhere_else():
    graph = Graph(
        nodes={
            "a": Node("a", "A", 1000),
            "b": Node("b", "B", 1500),
            "c": Node("c", "C", 1200),
            "d": Node("d", "D", 1700),
        },
        edges=[lift("a", "b", 5), run("b", "c", 3), lift("c", "d", 4), run("d", "c", 3)],
    )
    plans = plan_trip(graph, PROFILE, "a", 1, 20, end="c")
    assert plans[0].steps != ()
    assert plans[0].home_minutes == 0.0


def test_keep_skiing_fills_the_day_with_known_runs():
    everything = frozenset(run_key(e) for e in GRAPH.edges if e.type == "run")
    assert plan_day(GRAPH, PROFILE, "base", 100, seen=everything).steps == ()
    plan = plan_day(GRAPH, PROFILE, "base", 100, seen=everything, keep_skiing=True)
    assert plan.ski_minutes > 0 and all(step.new_runs == 0 for step in plan.steps)
    assert plan.ski_minutes + plan.dead_minutes <= 100
    first = plan_day(GRAPH, PROFILE, "base", 100, keep_skiing=True)
    assert first.steps[0].new_runs > 0  # new runs still come first
