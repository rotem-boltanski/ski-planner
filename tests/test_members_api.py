import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from ski_planner import members_api, service
from ski_planner.store import Store


@pytest.fixture
def client():
    store = Store()
    app = FastAPI()
    app.include_router(members_api.router)
    app.dependency_overrides[members_api.get_store] = lambda: store
    yield TestClient(app)
    store.close()


def _add(client, name="Dana", level=3, **extra):
    return client.post("/members", json={"name": name, "level": level, **extra})


def test_create_list_change_delete(client):
    created = _add(client, notes="knee").json()
    assert created["name"] == "Dana"
    assert client.get("/members").json()[0]["notes"] == "knee"
    changed = client.patch(f"/members/{created['id']}", json={"level": 4}).json()
    assert (changed["level"], changed["notes"]) == (4, "knee")
    assert client.delete(f"/members/{created['id']}").status_code == 204
    assert client.get("/members").json() == []


def test_bad_input_and_duplicates(client):
    assert _add(client, level=9).status_code == 422
    assert _add(client).status_code == 201
    assert _add(client).status_code == 409
    assert client.delete("/members/99").status_code == 404
    assert client.post("/members/99/done", json={"area": "a", "run_keys": []}).status_code == 404


def test_group_plan_uses_weakest_level_and_shared_history(client, monkeypatch):
    dana = _add(client, "Dana", 4).json()["id"]
    avi = _add(client, "Avi", 2, discipline="snowboard").json()["id"]
    client.post("/group/done", json={"member_ids": [dana, avi], "area": "avoriaz", "run_keys": ["a", "b"]})
    client.post(f"/members/{dana}/done", json={"area": "avoriaz", "run_keys": ["c"]})
    seen_args = {}

    def fake_plan_for(area, **kwargs):
        seen_args.update(kwargs)
        return {"area": area, "days": []}

    monkeypatch.setattr(service, "plan_for", fake_plan_for)
    answer = client.get("/group/plan", params={"area": "avoriaz", "member_ids": f"{dana},{avi}"}).json()
    assert seen_args["level"] == 2
    assert seen_args["discipline"] == "snowboard"
    assert seen_args["seen"] == frozenset({"a", "b"})  # "c" was done by Dana only
    assert answer["runs_done_before"] == 2
    assert [m["name"] for m in answer["group"]] == ["Dana", "Avi"]


def test_group_plan_errors(client):
    assert client.get("/group/plan", params={"area": "avoriaz", "member_ids": "x"}).status_code == 422
    assert client.get("/group/plan", params={"area": "avoriaz", "member_ids": "99"}).status_code == 404


def test_trips_hold_shared_choices_and_who_comes(client):
    dana = _add(client, "Dana", 3).json()["id"]
    avi = _add(client, "Avi", 2).json()["id"]
    settings = {"area": "bansko", "days": 4, "start_time": "09:00", "end_time": "16:00", "lunch_minutes": 60}
    created = client.post("/groups", json={"name": "Friends", "settings": settings, "member_ids": [dana, avi]})
    assert created.status_code == 201
    trip = created.json()
    assert trip["settings"] == settings
    assert trip["member_ids"] == sorted([dana, avi])
    changed = client.put(f"/groups/{trip['id']}", json={"settings": {"area": "avoriaz", "days": 5}, "member_ids": [dana]}).json()
    assert (changed["name"], changed["settings"], changed["member_ids"]) == ("Friends", {"area": "avoriaz", "days": 5}, [dana])
    assert [g["name"] for g in client.get("/groups").json()] == ["Friends"]
    assert client.delete(f"/groups/{trip['id']}").status_code == 204
    assert len(client.get("/members").json()) == 2  # people stay when a trip goes


def test_trip_errors(client):
    assert client.post("/groups", json={"name": "T", "settings": {"days": 99}}).status_code == 422
    assert client.post("/groups", json={"name": "T", "settings": {"level": 3}}).status_code == 422  # personal data is not a trip setting
    assert client.post("/groups", json={"name": "T", "member_ids": [99]}).status_code == 404
    assert client.post("/groups", json={"name": "T"}).status_code == 201
    assert client.post("/groups", json={"name": "T"}).status_code == 409
    assert client.put("/groups/99", json={"name": "X"}).status_code == 404
    assert client.delete("/groups/99").status_code == 404


LESSON = {"kind": "lesson", "title": "Lesson", "dates": ["2099-02-27"], "start": "10:00", "end": "12:00", "place_id": "x"}


def _trip(client, notes=""):
    dana = _add(client, "Dana", 4).json()["id"]
    avi = _add(client, "Avi", 2, notes=notes).json()["id"]
    settings = {"area": "avoriaz", "date": "2099-02-27", "days": 1, "events": [{**LESSON, "member_ids": [avi]}]}
    trip = client.post("/groups", json={"name": "T", "settings": settings, "member_ids": [dana, avi]}).json()
    return trip, dana, avi


def test_fixed_plans_are_checked_and_kept(client):
    trip, dana, avi = _trip(client)
    assert trip["settings"]["events"][0]["title"] == "Lesson"
    late = {**LESSON, "member_ids": [avi], "start": "12:00", "end": "10:00"}
    assert client.put(f"/groups/{trip['id']}", json={"settings": {"events": [late]}}).status_code == 422


def test_advice_offers_teams_and_notices_new_notes(client):
    trip, dana, avi = _trip(client, notes="Lesson at 10")
    advice = client.get(f"/groups/{trip['id']}/advice").json()
    assert [t["member_ids"] for t in advice["teams"]] == [[avi], [dana]]
    assert advice["unread_notes"] is True


def test_reading_notes_saves_nothing_and_survives_without_ai(client, monkeypatch):
    trip, _, _ = _trip(client, notes="Lesson at 10")
    monkeypatch.setattr(service, "starts_for", lambda area: {"default_id": "x", "starts": [{"id": "x", "name": "X"}]}, raising=False)
    monkeypatch.setattr(members_api.notes_ai, "read_notes", lambda *a: {"plans": [], "other": ["Bad knee"]})
    answer = client.post(f"/groups/{trip['id']}/read-notes").json()
    client.put(f"/groups/{trip['id']}", json={"settings": {**trip["settings"], "checked_notes": answer["mark"]}})
    assert client.get(f"/groups/{trip['id']}/advice").json()["unread_notes"] is False

    def broken(*a):
        raise members_api.notes_ai.NotesUnavailableError("no API key is set on the server")

    monkeypatch.setattr(members_api.notes_ai, "read_notes", broken)
    assert client.post(f"/groups/{trip['id']}/read-notes").status_code == 502


def test_schedule_uses_the_trip(client, monkeypatch):
    trip, dana, avi = _trip(client)
    got = {}
    monkeypatch.setattr(members_api.schedule, "schedule_for", lambda *a: got.update(args=a) or {"days": []})
    client.post(f"/members/{dana}/done", json={"area": "avoriaz", "run_keys": ["r"]})
    url = f"/groups/{trip['id']}/schedule"
    assert client.get(url, params={"date": "2099-02-27", "days": 1}).json() == {"days": []}
    assert got["args"][5] == {dana: {"r"}, avi: set()}
    assert client.get("/groups/99/schedule", params={"date": "2099-02-27", "days": 1}).status_code == 404


def test_asking_for_a_change_saves_nothing(client, monkeypatch):
    trip, dana, avi = _trip(client)
    monkeypatch.setattr(service, "starts_for", lambda area: {"default_id": "x", "starts": [{"id": "x", "name": "X"}]}, raising=False)
    got = {}

    def read(text, members, settings, days, stations, can_split):
        got.update(text=text, days=len(days), stations=stations, can_split=can_split)
        return {"changes": {"start_time": "10:00"}, "plans": [], "not_possible": []}

    monkeypatch.setattr(members_api.ask_ai, "read_request", read)
    answer = client.post(f"/groups/{trip['id']}/ask", json={"text": "start at 10"}).json()
    assert answer["changes"] == {"start_time": "10:00"} and got["can_split"] and got["stations"] == {"x": "X"}
    assert client.get("/groups").json()[0]["settings"] == trip["settings"]
    for text in ("", "   ", "x" * 501):
        assert client.post(f"/groups/{trip['id']}/ask", json={"text": text}).status_code == 422
    assert client.post("/groups/999/ask", json={"text": "hi"}).status_code == 404
