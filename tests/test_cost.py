import pytest

from ski_planner.cost import edge_cost
from ski_planner.graph import Edge
from ski_planner.profile import SPEED_FACTOR, Discipline, Profile


def make_run(difficulty, minutes=5, status="open"):
    return Edge(
        source="a",
        target="b",
        type="run",
        difficulty=difficulty,
        minutes=minutes,
        status=status,
    )


def make_lift(lift_type, minutes=5, status="open"):
    return Edge(
        source="a",
        target="b",
        type="lift",
        difficulty=None,
        minutes=minutes,
        status=status,
        lift_type=lift_type,
    )


def skier(level):
    return Profile(discipline=Discipline.SKI, level=level)


def snowboarder(level):
    return Profile(discipline=Discipline.SNOWBOARD, level=level)


def test_closed_edge_cannot_be_used():
    assert edge_cost(make_run("green", status="closed"), skier(5)) is None
    assert edge_cost(make_lift("gondola", status="closed"), skier(5)) is None


def test_unknown_status_edge_cannot_be_used():
    assert edge_cost(make_run("green", status="unknown"), skier(5)) is None
    assert edge_cost(make_lift("gondola", status="unknown"), skier(5)) is None


def test_lift_time_does_not_depend_on_level():
    lift = make_lift("gondola", minutes=8)

    assert edge_cost(lift, skier(1)) == pytest.approx(8)
    assert edge_cost(lift, skier(5)) == pytest.approx(8)


def test_run_time_is_scaled_by_level():
    run = make_run("blue", minutes=5)

    assert edge_cost(run, skier(2)) == pytest.approx(5 * SPEED_FACTOR[2])
    assert edge_cost(run, skier(5)) == pytest.approx(5 * SPEED_FACTOR[5])


def test_run_above_level_cannot_be_used():
    assert edge_cost(make_run("red"), skier(1)) is None
    assert edge_cost(make_run("black"), skier(2)) is None
    assert edge_cost(make_run("black"), skier(3)) is None


def test_run_at_or_below_level_can_be_used():
    assert edge_cost(make_run("red"), skier(3)) is not None
    assert edge_cost(make_run("green"), skier(1)) is not None


def test_run_with_missing_difficulty_cannot_be_used():
    assert edge_cost(make_run(None), skier(5)) is None


def test_snowboarder_is_slower_on_easy_runs():
    run = make_run("blue", minutes=5)

    expected = 5 * SPEED_FACTOR[3] * 1.2
    assert edge_cost(run, snowboarder(3)) == pytest.approx(expected)
    assert edge_cost(run, skier(3)) == pytest.approx(5 * SPEED_FACTOR[3])


def test_snowboarder_has_no_extra_time_on_hard_runs():
    run = make_run("red", minutes=5)

    assert edge_cost(run, snowboarder(3)) == pytest.approx(5 * SPEED_FACTOR[3])


def test_snowboarder_is_slower_on_drag_lifts():
    drag = make_lift("drag", minutes=5)
    platter = make_lift("platter", minutes=4)
    gondola = make_lift("gondola", minutes=8)

    assert edge_cost(drag, snowboarder(3)) == pytest.approx(5 * 1.25)
    assert edge_cost(platter, snowboarder(3)) == pytest.approx(4 * 1.25)
    assert edge_cost(gondola, snowboarder(3)) == pytest.approx(8)
    assert edge_cost(drag, skier(3)) == pytest.approx(5)
