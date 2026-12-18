from datetime import date

import pytest

from ski_planner.graph import Edge
from ski_planner.status import PLANNING_NOTE, edge_for_day, status_for_day

TODAY = date(2027, 2, 20)
TOMORROW = date(2027, 2, 21)


def make_edge(status):
    return Edge(
        source="a",
        target="b",
        type="lift",
        difficulty=None,
        minutes=5,
        status=status,
        lift_type="chair_lift",
    )


@pytest.mark.parametrize("status", ["open", "closed", "unknown"])
def test_today_keeps_the_live_status(status):
    assert status_for_day(make_edge(status), TODAY, TODAY) == status


@pytest.mark.parametrize("status", ["open", "closed", "unknown"])
def test_future_day_is_assumed_open(status):
    assert status_for_day(make_edge(status), TOMORROW, TODAY) == "open"


def test_past_day_is_refused():
    with pytest.raises(ValueError):
        status_for_day(make_edge("open"), date(2027, 2, 19), TODAY)


def test_edge_for_day_returns_a_copy_and_keeps_the_original():
    original = make_edge("closed")
    planned = edge_for_day(original, TOMORROW, TODAY)
    assert planned.status == "open"
    assert original.status == "closed"
    assert planned.minutes == original.minutes


def test_planning_note_tells_the_user_to_check():
    assert "assumed open" in PLANNING_NOTE
    assert "Check the real status" in PLANNING_NOTE
