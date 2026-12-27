"""The shared password: nothing personal can be read without it."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from ski_planner import access, api

PASSWORD = "snow-snow-snow"
HTML = {"accept": "text/html"}


def client_for(password=PASSWORD, **options):
    app = FastAPI()
    access.protect(app, password, on_internet=False)
    app.get("/members")(lambda: ["Dana"])
    return TestClient(app, follow_redirects=False, **options)


def test_everything_is_closed_before_the_login():
    client = client_for()
    assert client.get("/members").status_code == 401
    for path in ("/docs", "/openapi.json", "/members/", "/anything", "//login", "/login/../members", "/static/icon.svg/../x"):
        assert client.get(path).status_code == 401, path
    page = client.get("/members", headers=HTML)
    assert (page.status_code, page.headers["location"]) == (303, "/login")
    assert client.get("/login").status_code == 200 and client.get("/health").json() == {"ok": True}


def test_login_and_stay_logged_in():
    client = client_for()
    wrong = client.post("/login", data={"password": "nope"})
    assert wrong.status_code == 401 and "not the right password" in wrong.text and not wrong.cookies
    right = client.post("/login", data={"password": f" {PASSWORD} "})
    assert right.status_code == 303 and "httponly" in right.headers["set-cookie"].lower()
    assert client.get("/members").json() == ["Dana"]


def test_a_huge_form_is_not_read():
    assert client_for().post("/login", data={"password": "x" * 5000}).status_code == 401


def test_the_cookie_is_https_only_on_https():
    answer = client_for(base_url="https://ski.example").post("/login", data={"password": PASSWORD})
    assert "secure" in answer.headers["set-cookie"].lower()


def test_a_changed_or_old_cookie_does_not_work(monkeypatch):
    gate = access.Gate(PASSWORD)
    cookie = gate.new_cookie()
    until, signature = cookie.split(".")
    assert gate.knows(cookie)
    for bad in (None, "", ".", "x.y", f"{int(until) + 1}.{signature}", f"{until}.", f"²{until}.{signature}", f"{until}.é"):
        assert not gate.knows(bad)
    assert not access.Gate("another-password").knows(cookie)
    monkeypatch.setattr(access.time, "time", lambda: int(until) + 1)
    assert not gate.knows(cookie)


def test_guessing_is_stopped_but_people_stay_logged_in():
    client = client_for()
    client.post("/login", data={"password": PASSWORD})
    for _ in range(access.WRONG_TRIES):
        client.post("/login", data={"password": "guess"})
    assert client.post("/login", data={"password": PASSWORD}).status_code == 429
    assert client.get("/members").status_code == 200


@pytest.mark.parametrize("password", ["", "short"])
def test_never_on_the_internet_without_a_good_password(password):
    with pytest.raises(RuntimeError):
        access.protect(FastAPI(), password, on_internet=True)


def test_at_home_the_site_is_open():
    client = client_for("")
    assert client.get("/members").status_code == 200 and client.get("/login").status_code == 404
    assert TestClient(api.app).get("/health").status_code == 200
