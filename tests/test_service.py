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
    assert len(day["steps"]) == 1
    assert day["ski_minutes"] == 4.0
    assert day["covered_percent"] == 100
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
