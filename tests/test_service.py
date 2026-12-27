import json

import pytest

from ski_planner import service


def write_toy_area(tmp_path):
    data = {
        "nodes": [
            {"id": "base", "name": "Base", "elevation": 1000},
            {"id": "top", "name": "Top", "elevation": 1500},
        ],
        "edges": [
            {"from": "base", "to": "top", "type": "lift", "lift_type": "chair_lift",
             "difficulty": None, "minutes": 5, "status": "unknown"},
            {"from": "top", "to": "base", "type": "run", "lift_type": None,
             "difficulty": "blue", "minutes": 4, "status": "unknown"},
        ],
    }
    path = tmp_path / "toy_graph.json"
    path.write_text(json.dumps(data))
    return str(path)


@pytest.fixture
def toy(tmp_path, monkeypatch):
    monkeypatch.setitem(service.AREAS, "toy", write_toy_area(tmp_path))
    return "toy"


def test_planning_mode_assumes_everything_is_open(toy):
    result = service.plan_for(toy, days=1, minutes_per_day=60)
    assert result["mode"] == "planning"
    assert "assumed open" in result["note"]
    day = result["days"][0]
    assert [step["new_runs"] for step in day["steps"]] == [1, 0, 0, 0, 0, 0]
    assert day["ski_minutes"] == 24.0
    assert day["covered_percent"] == 100
    assert day["home_minutes"] == 0.0
    assert result["start"]["name"] == "Base"


def test_live_mode_refuses_unknown_status(toy):
    result = service.plan_for(toy, days=1, minutes_per_day=60, live=True)
    assert result["mode"] == "live"
    assert result["note"] is None
    assert result["days"][0]["steps"] == []


def test_unknown_area_is_refused():
    with pytest.raises(service.UnknownAreaError):
        service.plan_for("narnia")


def test_bad_numbers_are_refused(toy):
    with pytest.raises(ValueError):
        service.plan_for(toy, level=9)
    with pytest.raises(ValueError):
        service.plan_for(toy, discipline="skateboard")
    with pytest.raises(ValueError):
        service.plan_for(toy, days=0)


def test_known_area_without_a_built_graph(monkeypatch):
    monkeypatch.setitem(service.AREAS, "missing", "/nonexistent/graph.json")
    with pytest.raises(service.GraphNotBuiltError):
        service.plan_for("missing")


def test_planning_answers_are_remembered_but_live_answers_are_not(toy):
    first = service.plan_for(toy, days=1, minutes_per_day=60)
    assert service.plan_for(toy, days=1, minutes_per_day=60) is first
    live = service.plan_for(toy, days=1, minutes_per_day=60, live=True)
    assert service.plan_for(toy, days=1, minutes_per_day=60, live=True) is not live


def test_starts_list_and_default(toy):
    result = service.starts_for(toy)
    assert result["default_id"] == "base"
    assert result["starts"] == [{"id": "base", "name": "Base", "elevation_m": 1000}]


def test_unknown_start_is_refused(toy):
    with pytest.raises(ValueError):
        service.plan_for(toy, days=1, minutes_per_day=60, start_id="nowhere")


def test_dates_and_clock_times_are_returned(toy):
    result = service.plan_for(
        toy, days=2, date_text="2099-02-27", start_time="09:00", end_time="10:00"
    )
    first, second = result["days"]
    assert first["date"] == "2099-02-27"
    assert second["date"] == "2099-02-28"
    assert first["starts_at"] == "09:00"
    assert first["steps"][0]["at"] == "09:00"
    assert first["steps"][1]["at"] == "09:09"
    assert first["back_at"] <= "10:00"
    assert result["end"]["name"] == "Base"


def test_bad_dates_and_times_are_refused(toy):
    with pytest.raises(ValueError):
        service.plan_for(toy, date_text="2000-01-01")
    with pytest.raises(ValueError):
        service.plan_for(toy, date_text="27/02/2099")
    with pytest.raises(ValueError):
        service.plan_for(toy, start_time="25:00")
    with pytest.raises(ValueError):
        service.plan_for(toy, start_time="10:00", end_time="09:00")


def test_unknown_end_is_refused(toy):
    with pytest.raises(ValueError):
        service.plan_for(toy, days=1, minutes_per_day=60, end_id="nowhere")


@pytest.fixture
def mapped(tmp_path, monkeypatch):
    data = {
        "nodes": [
            {"id": "n_6.0_46.0", "name": "Base", "elevation": 1000},
            {"id": "n_6.01_46.01", "name": "Top", "elevation": 1500},
        ],
        "edges": [
            {"from": "n_6.0_46.0", "to": "n_6.01_46.01", "type": "lift", "lift_type": "chair_lift",
             "difficulty": None, "minutes": 5, "status": "unknown"},
            {"from": "n_6.01_46.01", "to": "n_6.0_46.0", "type": "run", "lift_type": None,
             "difficulty": "blue", "minutes": 4, "status": "unknown"},
        ],
    }
    path = tmp_path / "mapped_graph.json"
    path.write_text(json.dumps(data))
    monkeypatch.setitem(service.AREAS, "mapped", str(path))
    return "mapped"


def test_plan_steps_carry_map_segments(mapped):
    result = service.plan_for(mapped, days=1, minutes_per_day=60)
    segments = result["days"][0]["steps"][0]["segments"]
    assert [s["type"] for s in segments] == ["lift", "run"]
    assert segments[0]["from"] == [6.0, 46.0]


def test_map_lists_lifts_and_runs(mapped):
    data = service.map_for(mapped)
    assert {s["type"] for s in data["segments"]} == {"lift", "run"}


def test_map_has_nodes_with_heights_and_names(mapped):
    data = service.map_for(mapped)
    assert {"p": [6.0, 46.0], "e": 1000, "n": "Base"} in data["nodes"]


def test_start_has_a_map_position(mapped):
    result = service.plan_for(mapped, days=1, minutes_per_day=60)
    assert result["start"]["position"] == [6.0, 46.0]


@pytest.fixture
def two_loops(tmp_path, monkeypatch):
    def lift(top):
        return {"from": "base", "to": top, "type": "lift", "lift_type": "chair_lift",
                "difficulty": None, "minutes": 5, "status": "unknown"}

    def run(top):
        return {"from": top, "to": "base", "type": "run", "lift_type": None,
                "difficulty": "blue", "minutes": 4, "status": "unknown"}

    data = {
        "nodes": [
            {"id": "base", "name": "Base", "elevation": 1000},
            {"id": "top1", "name": "Top1", "elevation": 1500},
            {"id": "top2", "name": "Top2", "elevation": 1500},
        ],
        "edges": [lift("top1"), run("top1"), lift("top2"), run("top2")],
    }
    path = tmp_path / "loops_graph.json"
    path.write_text(json.dumps(data))
    monkeypatch.setitem(service.AREAS, "loops", str(path))
    return "loops"


def test_lunch_goes_between_steps_and_shifts_the_clock(two_loops):
    result = service.plan_for(
        two_loops, days=1, minutes_per_day=120, lunch_minutes=60, lunch_time="09:05"
    )
    day = result["days"][0]
    assert day["steps"][1]["new_runs"] == 1
    assert day["lunch"] == {"at": "09:09", "minutes": 60, "after_step": 0, "place": "Base"}
    assert day["steps"][1]["at"] == "10:09"
    assert day["steps"][2]["at"] == "10:18" and day["steps"][2]["new_runs"] == 0


def test_no_lunch_means_none(two_loops):
    day = service.plan_for(two_loops, days=1, minutes_per_day=120)["days"][0]
    assert day["lunch"] is None


def test_lunch_that_leaves_no_time_is_refused(toy):
    with pytest.raises(ValueError):
        service.plan_for(toy, minutes_per_day=90, lunch_minutes=60)


def test_default_start_is_the_station_that_reaches_the_most(tmp_path, monkeypatch):
    def lift(a, b):
        return {"from": a, "to": b, "type": "lift", "lift_type": "chair_lift",
                "difficulty": None, "minutes": 5, "status": "unknown"}

    data = {
        "nodes": [
            {"id": "tiny", "name": "Tiny", "elevation": 900},
            {"id": "tinytop", "name": "Tiny top", "elevation": 910},
            {"id": "base", "name": "Base", "elevation": 1000},
            {"id": "top", "name": "Top", "elevation": 1500},
            {"id": "top2", "name": "Top two", "elevation": 1800},
        ],
        "edges": [lift("tiny", "tinytop"), lift("base", "top"), lift("top", "top2")],
    }
    path = tmp_path / "reach_graph.json"
    path.write_text(json.dumps(data))
    monkeypatch.setitem(service.AREAS, "reach", str(path))
    assert service.starts_for("reach")["default_id"] == "base"


def test_default_start_must_be_a_place_we_can_come_back_to(tmp_path, monkeypatch):
    def edge(a, b, kind):
        return {"from": a, "to": b, "type": kind, "lift_type": "chair_lift" if kind == "lift" else None,
                "difficulty": None if kind == "lift" else "blue", "minutes": 5, "status": "unknown"}

    nodes = [{"id": i, "name": i, "elevation": e} for i, e in (("summit", 2100), ("top", 2000), ("base", 1000))]
    path = tmp_path / "oneway_graph.json"  # "summit" reaches everything, but nothing leads back to it
    path.write_text(json.dumps({"nodes": nodes, "edges": [
        edge("summit", "top", "lift"), edge("top", "base", "run"), edge("base", "top", "lift")]}))
    monkeypatch.setitem(service.AREAS, "oneway", str(path))
    assert service.starts_for("oneway")["default_id"] == "base"
