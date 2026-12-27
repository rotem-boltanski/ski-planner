"""Lift hours: reading the timetable, and never taking a lift after its last ride."""

import json
from datetime import date, timedelta

import pytest

from ski_planner import service
from ski_planner.graph import Edge, Graph, Node
from ski_planner.hours import ALWAYS, Hours, hours_for, ride_key, words_of
from ski_planner.plan import DayClock, plan_day
from ski_planner.profile import Discipline, Profile

PROFILE = Profile(Discipline.SKI, 3)
UP = Edge("base", "top", "lift", None, 10, "open", "chair_lift")
FAR_UP = Edge("top", "peak", "lift", None, 10, "open", "chair_lift")
GRAPH = Graph(
    {i: Node(i, i.title(), e) for i, e in (("base", 1000), ("top", 1500), ("peak", 1900))},
    [UP, FAR_UP, Edge("top", "base", "run", "blue", 10, "open"), Edge("top", "base", "run", "green", 10, "open"),
     Edge("peak", "top", "run", "blue", 10, "open")],
)


def day(start, minutes, rides, **more):
    clock = DayClock(start, Hours({ride_key(e): times for e, times in rides.items()}), **more)
    return plan_day(GRAPH, PROFILE, "base", minutes, home="base", clock=clock)


def lifts(plan):
    return [ride.source for step in plan.steps for ride in step.rides]


def test_no_lift_after_its_last_ride():
    assert "top" in lifts(day(600, 300, {FAR_UP: (540, 960)}))
    assert "top" not in lifts(day(600, 300, {FAR_UP: (540, 605)}))
    assert lifts(day(600, 300, {UP: (540, 599)})) == []


def test_the_last_ride_itself_is_still_fine():
    assert lifts(day(600, 25, {UP: (540, 600)})) == ["base"]


def test_waiting_for_the_first_ride_counts_as_time():
    plan = day(530, 60, {UP: (540, 960)})
    assert plan.steps[0].dead_minutes >= 10 + 10
    assert day(500, 40, {UP: (540, 960)}).steps == ()


def test_lunch_moves_the_clock():
    rides = {UP: (540, 640)}
    assert len(day(600, 300, rides).steps) > len(day(600, 300, rides, lunch_at=610, lunch_minutes=60).steps)


def test_the_way_home_must_be_open_too():
    # the only way back from the valley is a lift that closes early
    graph = Graph({i: Node(i, i, 0) for i in ("home", "ridge", "valley")}, [
        Edge("home", "ridge", "lift", None, 10, "open", "chair_lift"),
        Edge("ridge", "valley", "run", "blue", 10, "open"),
        Edge("valley", "home", "lift", None, 10, "open", "chair_lift"),
    ])
    back = ride_key(graph.edges[2])
    plan = lambda last: plan_day(graph, PROFILE, "home", 200, home="home", clock=DayClock(600, Hours({back: (540, last)})))
    assert plan(700).steps
    assert plan(615).steps == ()


# --- the timetable file ---------------------------------------------------------


@pytest.fixture
def table(tmp_path):
    lifts = [
        {"name": "Prodains Express", "words": ["prodains"], "kind": "cabin", "opens": "08:45", "last_ride": "17:15"},
        {"name": "Prodains", "words": ["prodains"], "kind": "drag", "opens": "08:30", "last_ride": "12:00"},
        {"name": "Super", "words": ["super", "morzine"], "opens": "08:30", "last_ride": "16:15", "last_ride_down": "17:15"},
    ]
    later = [{**x, "last_ride": "17:45"} for x in lifts]
    (tmp_path / "x_hours.json").write_text(json.dumps({
        "source": "s", "url": "u", "checked": "2026-12-27", "other_lifts": {"opens": "09:15", "last_ride": "16:00"},
        "periods": [{"from": "2026-12-11", "to": "2027-02-05", "lifts": lifts},
                    {"from": "2027-02-06", "to": "2027-04-18", "lifts": later}]}))
    return str(tmp_path / "x_graph.json")


def ride(name, lift_type, kind="lift"):
    return Edge(name, "end", kind, None, 5, "open", lift_type)


def test_lifts_are_found_by_name_type_and_direction(table):
    edges = [ride("Tph Prodains 3S", "cable_car"), ride("Tk Prodains", "platter"), ride("Tlc Super-Morzine", "gondola"),
             ride("Tlc Super-Morzine", "gondola", "walk"), ride("Mystery", "chair_lift"), Edge("a", "b", "walk", None, 5, "open")]
    hours = hours_for(table, edges, lambda e: e.source, date(2027, 1, 10))
    assert [hours.rides.get(ride_key(e)) for e in edges] == [
        (525, 1035), (510, 720), (510, 975), (510, 1035), (555, 960), None]
    assert hours.guessed == ("Mystery",)
    assert hours.source["covers_day"]


def test_the_period_follows_the_date(table):
    edge = ride("Super Morzine", "gondola")
    last = lambda day: hours_for(table, [edge], lambda e: e.source, day)
    assert last(date(2027, 2, 6)).rides[ride_key(edge)][1] == 1065
    assert last(date(2027, 2, 5)).rides[ride_key(edge)][1] == 975
    assert not last(date(2028, 1, 1)).source["covers_day"] and not last(None).source["covers_day"]


def test_an_area_without_a_timetable_has_no_limits(tmp_path):
    assert hours_for(str(tmp_path / "none_graph.json"), [UP], lambda e: "x", date(2027, 1, 1)) is ALWAYS


def test_the_real_avoriaz_timetable_is_complete_and_sane():
    table = json.load(open("data/avoriaz_hours.json", encoding="utf-8"))
    first, second = table["periods"]
    assert date.fromisoformat(first["to"]) + timedelta(days=1) == date.fromisoformat(second["from"])
    assert [x["name"] for x in first["lifts"]] == [x["name"] for x in second["lifts"]]
    for a, b in zip(first["lifts"], second["lifts"]):
        assert "08:00" <= a["opens"] <= "09:30" and "12:00" <= a["last_ride"] <= b["last_ride"] <= "18:00"
        assert set(a["words"]) <= words_of(a["name"])


def test_the_plan_says_where_the_hours_come_from(tmp_path, monkeypatch):
    def edge(a, b, kind, **extra):
        return {"from": a, "to": b, "type": kind, "lift_type": None, "difficulty": None, "minutes": 5, "status": "unknown", **extra}
    (tmp_path / "h_graph.json").write_text(json.dumps({
        "nodes": [{"id": "a", "name": "Zore", "elevation": 1}, {"id": "b", "name": "b", "elevation": 2}],
        "edges": [edge("a", "b", "lift", lift_type="chair_lift"), edge("b", "a", "run", difficulty="blue")]}))
    (tmp_path / "h_hours.json").write_text(json.dumps({
        "source": "s", "url": "u", "checked": "2026-12-27", "other_lifts": {"opens": "09:00", "last_ride": "10:00"},
        "periods": [{"from": "2099-01-01", "to": "2099-04-01", "lifts": []}]}))
    monkeypatch.setitem(service.AREAS, "h", str(tmp_path / "h_graph.json"))
    ask = lambda start: service.plan_for("h", days=1, minutes_per_day=60, date_text="2099-02-01", start_time=start)["days"][0]
    assert ask("09:00")["hours"] == {"source": "s", "url": "u", "checked": "2026-12-27", "covers_day": True, "guessed": ["Zore"]}
    assert ask("10:01")["steps"] == []
