import json

import pytest
from fastapi.testclient import TestClient

from ski_planner import service
from ski_planner.api import app

client = TestClient(app)


@pytest.fixture
def toy(tmp_path, monkeypatch):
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
    monkeypatch.setitem(service.AREAS, "toy", str(path))


def test_areas_lists_the_known_areas():
    assert "avoriaz" in client.get("/areas").json()["areas"]


def test_plan_returns_the_days(toy):
    response = client.get("/plan", params={"area": "toy", "days": 1, "minutes_per_day": 60})
    assert response.status_code == 200
    body = response.json()
    assert body["days"][0]["ski_minutes"] == 4.0
    assert body["note"]


def test_unknown_area_is_404():
    assert client.get("/plan", params={"area": "narnia"}).status_code == 404


def test_bad_level_is_422(toy):
    assert client.get("/plan", params={"area": "toy", "level": 9}).status_code == 422


def test_unbuilt_graph_is_503(monkeypatch):
    monkeypatch.setitem(service.AREAS, "missing", "/nonexistent/graph.json")
    assert client.get("/plan", params={"area": "missing"}).status_code == 503
