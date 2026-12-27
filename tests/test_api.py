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
    assert body["days"][0]["ski_minutes"] == 24.0  # one new run, then the same one again
    assert body["note"]


def test_starts_are_listed(toy):
    body = client.get("/starts", params={"area": "toy"}).json()
    assert body["default_id"] == "base"


def test_unknown_area_is_404():
    assert client.get("/plan", params={"area": "narnia"}).status_code == 404
    assert client.get("/starts", params={"area": "narnia"}).status_code == 404


def test_bad_values_are_422(toy):
    assert client.get("/plan", params={"area": "toy", "level": 9}).status_code == 422
    assert client.get("/plan", params={"area": "toy", "start_id": "nowhere"}).status_code == 422


def test_unbuilt_graph_is_503(monkeypatch):
    monkeypatch.setitem(service.AREAS, "missing", "/nonexistent/graph.json")
    assert client.get("/plan", params={"area": "missing"}).status_code == 503


def test_home_page_manifest_and_icon_are_served():
    page = client.get("/")
    assert page.status_code == 200
    assert "text/html" in page.headers["content-type"]
    assert "/plan?" in page.text
    assert client.get("/manifest.webmanifest").json()["display"] == "standalone"
    assert client.get("/static/icon-192.png").status_code == 200


def test_plan_accepts_dates_and_times(toy):
    response = client.get(
        "/plan",
        params={"area": "toy", "days": 1, "date": "2099-02-27", "start_time": "09:00", "end_time": "11:00"},
    )
    assert response.status_code == 200
    day = response.json()["days"][0]
    assert day["date"] == "2099-02-27"
    assert day["starts_at"] == "09:00"


def test_bad_date_or_time_is_422(toy):
    assert client.get("/plan", params={"area": "toy", "date": "2000-01-01"}).status_code == 422
    assert client.get("/plan", params={"area": "toy", "start_time": "9am"}).status_code == 422
    assert client.get(
        "/plan", params={"area": "toy", "start_time": "10:00", "end_time": "09:00"}
    ).status_code == 422


def test_map_endpoint(toy):
    assert client.get("/map", params={"area": "toy"}).json() == {"area": "toy", "segments": [], "nodes": [], "relief": None}


def test_map_of_unknown_area_is_404():
    assert client.get("/map", params={"area": "narnia"}).status_code == 404


def test_plan_accepts_a_lunch_break(toy):
    response = client.get(
        "/plan", params={"area": "toy", "days": 1, "minutes_per_day": 120, "lunch_minutes": 60}
    )
    assert response.status_code == 200
    assert "lunch" in response.json()["days"][0]


def test_bad_lunch_is_422(toy):
    assert client.get("/plan", params={"area": "toy", "lunch_minutes": 500}).status_code == 422
    assert client.get("/plan", params={"area": "toy", "lunch_time": "noon"}).status_code == 422
