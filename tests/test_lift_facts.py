"""Lifts that are not in use, and the ride time of lifts with a middle station."""

import json
from pathlib import Path

import pytest

from ski_planner.graph import Edge
from ski_planner.hours import hours_for, ride_key
from ski_planner.lift_facts import in_use, ride_seconds


def lift(name, points, duration=600, kind="gondola", **more):
    return {"properties": {"name": name, "liftType": kind, "duration": duration, **more},
            "geometry": {"type": "LineString", "coordinates": points}}


LOW, MIDDLE, HIGH = [23.40, 41.8, 1000], [23.43, 41.8, 1400], [23.44, 41.8, 1600]


def test_the_time_of_one_lift_is_shared_by_length():
    low, high = lift("Town - Top, Lower part", [LOW, MIDDLE]), lift("Town - Top, Upper part", [HIGH, MIDDLE])
    assert ride_seconds([low, high]) == pytest.approx([450, 150])


@pytest.mark.parametrize("other", [
    lift("Other", [MIDDLE, HIGH]),
    lift("Same", [MIDDLE, HIGH], duration=300),
    lift("Same", [MIDDLE, HIGH], kind="chair_lift"),
    lift("Same", [LOW, HIGH]),  # side by side from the same bottom
])
def test_other_lifts_keep_their_own_time(other):
    assert ride_seconds([lift("Same", [LOW, MIDDLE]), other])[0] == 600


def test_no_time_known():
    assert ride_seconds([lift("A", [LOW, HIGH], duration=None)]) == [None]


def test_only_lifts_in_use():
    assert [in_use(lift("A", [LOW, HIGH], status=s)) for s in ("operating", None, "disused", "proposed")] == [True, True, False, False]


def test_bansko_timetable_fits_the_names_on_the_map():
    names = {
        "Банско - Бъндеришка поляна, Bansko-Chalin Valog": ("gondola", "08:30", "16:45"),
        "Chalin Valog, Chalin valog": ("chair_lift", "08:45", "16:00"),
        "Междинна – Тодорка, Banderitza 2": ("chair_lift", "09:00", "16:15"),
        "Шилигарник - Тодорка, Todorka": ("chair_lift", "08:45", "16:00"),
        "Plato": ("chair_lift", "09:00", "16:00"),
        "Stara kotva, Stare kotva": ("drag_lift", "08:45", "16:00"),
    }
    edges = {n: Edge(n, "top", "lift", None, 5, "open", kind) for n, (kind, *_) in names.items()}
    graph = Path(__file__).parent.parent / "data" / "bansko_graph.json"  # only its name is used
    hours = hours_for(str(graph), edges.values(), lambda e: e.source, None)
    clock = {n: tuple(f"{m // 60:02d}:{m % 60:02d}" for m in hours.rides[ride_key(e)]) for n, e in edges.items()}
    assert clock == {n: (first, last) for n, (_, first, last) in names.items()} and not hours.guessed
    assert json.loads(graph.with_name("bansko_hours.json").read_text())["url"].startswith("https://www.banskoski.com/")
