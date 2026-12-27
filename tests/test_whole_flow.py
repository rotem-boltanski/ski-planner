"""The real planner behind the real API: plan, save what was skied, plan again."""

import json

import pytest
from fastapi.testclient import TestClient

from ski_planner import members_api, service
from ski_planner.api import app
from ski_planner.store import Store

DAY = "2099-02-27"


@pytest.fixture
def client(tmp_path, monkeypatch):
    def edge(a, b, kind, minutes, **extra):
        return {"from": a, "to": b, "type": kind, "lift_type": None, "difficulty": None,
                "minutes": minutes, "status": "unknown", **extra}

    nodes = [("base", "Base", 1000), ("mid", "Mid", 1400), ("top", "Top", 1800)]
    data = {
        "nodes": [{"id": i, "name": n, "elevation": e} for i, n, e in nodes],
        "edges": [
            edge("base", "mid", "lift", 6, lift_type="chair_lift"),
            edge("mid", "top", "lift", 6, lift_type="chair_lift"),
            edge("mid", "base", "run", 5, difficulty="green"),
            edge("mid", "base", "run", 5, difficulty="blue"),
            edge("top", "mid", "run", 5, difficulty="blue"),
            edge("top", "mid", "run", 4, difficulty="black"),
        ],
    }
    path = tmp_path / "flow_graph.json"
    path.write_text(json.dumps(data))
    monkeypatch.setitem(service.AREAS, "flow", str(path))
    store = Store()
    app.dependency_overrides[members_api.get_store] = lambda: store
    yield TestClient(app)
    app.dependency_overrides.clear()
    store.close()


def _person(client, name, level):
    return client.post("/members", json={"name": name, "level": level}).json()["id"]


def test_saved_runs_are_not_planned_again(client):
    dana = _person(client, "Dana", 2)
    ask = {"area": "flow", "member_ids": str(dana), "days": 1, "minutes_per_day": 120}
    first = client.get("/group/plan", params=ask).json()["days"][0]
    assert len(first["run_keys"]) == 3  # everything but the black run
    saved = client.post("/group/done", json={"member_ids": [dana], "area": "flow", "run_keys": first["run_keys"]})
    assert saved.status_code == 200
    second = client.get("/group/plan", params=ask).json()
    assert second["runs_done_before"] == 3
    assert second["days"][0]["steps"] == []


@pytest.mark.parametrize("split", ["together", "morning", "afternoon", "day", "hours"])
def test_a_day_with_a_lesson_and_teams(client, split):
    dana, avi = _person(client, "Dana", 4), _person(client, "Avi", 2)
    lesson = {"kind": "lesson", "title": "Lesson", "member_ids": [avi], "dates": [DAY], "start": "10:30", "end": "12:00", "place_id": "mid"}
    settings = {"area": "flow", "date": DAY, "days": 1, "start_id": "base", "start_time": "09:00", "end_time": "16:00",
                "lunch_minutes": 60, "lunch_time": "12:30", "split": split, "split_start": "13:30", "split_end": "15:00", "meet_id": "mid", "events": [lesson]}
    trip = client.post("/groups", json={"name": "T", "settings": settings, "member_ids": [dana, avi]}).json()
    answer = client.get(f"/groups/{trip['id']}/schedule", params={"date": DAY, "days": 1})
    assert answer.status_code == 200
    day = answer.json()["days"][0]
    keys = [k for b in day["blocks"] if b["kind"] == "ski" and dana in b["who"] for k in b["run_keys"]]
    assert "top->mid:black" in keys  # only possible while Avi is not with Dana
    assert len(keys) == len(set(keys))
    for block in day["blocks"]:
        if block["kind"] == "ski":
            assert block["at"] < block["until"] and block["back_at"] <= block["until"]
            assert "top->mid:black" not in block["run_keys"] or avi not in block["who"]
