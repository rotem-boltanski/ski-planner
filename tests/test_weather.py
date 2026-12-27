"""The forecast becomes facts, and the facts change where the plan goes first."""

import json
from datetime import date, timedelta

import pytest

from ski_planner import service, weather
from ski_planner.graph import Edge, Graph, Node
from ski_planner.plan import DayClock, plan_day
from ski_planner.profile import Discipline, Profile
from ski_planner.weather import CALM, Conditions, judge, weather_for

HEIGHTS = (1000, 1500, 2000)
TODAY = date.today()


def rows(temperature=-5, **changes):
    normal = {"temperature_2m": temperature, "rain": 0, "snowfall": 0, "weather_code": 1, "visibility": 20000, "wind_gusts_10m": 20}
    return [{**normal, **changes} for _ in range(8)]


def day(temperatures=(-1, -4, -7), **changes):
    return judge({h: rows(t, **changes) for h, t in zip(HEIGHTS, temperatures)})


def answer(days=16, **changes):
    """Like Open-Meteo: one item for every height, hourly lists that start at midnight today."""
    times = [f"{TODAY + timedelta(days=d)}T{h:02d}:00" for d in range(days) for h in range(24)]
    row = rows(**changes)[0]
    return [{"hourly": {"time": times, **{k: [v] * len(times) for k, v in row.items()}}} for _ in HEIGHTS]


def test_a_normal_day_changes_nothing():
    result = day()
    assert (result.kind, result.conditions, result.advice) == ("normal", CALM, ())
    assert result.levels == ((1000, -1, -1), (1500, -4, -4), (2000, -7, -7))


@pytest.mark.parametrize("changes, kind", [
    ({"wind_gusts_10m": 55}, "wind"),
    ({"wind_gusts_10m": 80}, "storm"),
    ({"wind_gusts_10m": 55, "snowfall": 2}, "storm"),
    ({"weather_code": 95}, "storm"),
    ({"visibility": 300}, "fog"),
    ({"snowfall": 2}, "normal"),
])
def test_kinds_of_days(changes, kind):
    result = day(**changes)
    assert result.kind == kind and result.advice
    assert (result.conditions.avoid_above == 1750) == (kind != "normal")
    assert not any("closed" in text and "Expect" not in text for text in result.advice)  # never states a fact about lifts


def test_warm_day_softens_the_lower_runs_only():
    assert day((9, 5, 1)).conditions.soft_below == 1500
    assert day((7, 3, -1)).conditions.soft_below == 1250
    assert day((12, 9, 6)).conditions.soft_below == 2000
    assert day((4, 1, -2)).conditions.soft_below is None


def test_missing_values():
    assert day(wind_gusts_10m=None, visibility=None).kind == "normal"
    assert day(temperature_2m=None).state == "unavailable"


def test_forecast_is_kept_and_far_days_are_not_asked_for(monkeypatch):
    calls = []
    monkeypatch.setattr(weather, "_download", lambda *a: calls.append(a) or answer())
    days = [TODAY, TODAY + timedelta(days=15), TODAY + timedelta(days=16), None]
    states = [w and w.state for w in weather_for((6.7, 46.2), HEIGHTS, days)]
    assert states == ["forecast", "forecast", "too_early", None] and len(calls) == 1
    weather_for((6.7, 46.2), HEIGHTS, [TODAY + timedelta(days=60)])
    assert len(calls) == 1


@pytest.mark.parametrize("bad", [{"error": True, "reason": "no"}, [], [{}] * 3, "x"])
def test_a_bad_answer_is_not_a_forecast(monkeypatch, bad):
    monkeypatch.setattr(weather, "_download", lambda *_: bad)
    assert weather_for((6.7, 46.2), HEIGHTS, [TODAY])[0].state == "unavailable"


def test_only_the_place_is_sent(monkeypatch):
    monkeypatch.undo()  # the real _download, with a fake connection
    asked = []

    class Connection:
        def __enter__(self): return self
        def __exit__(self, *_): pass
        def read(self): return b"[]"

    monkeypatch.setattr(weather.urllib.request, "urlopen", lambda url, timeout: asked.append(url) or Connection())
    assert weather._download((6.77, 46.19), HEIGHTS) == []
    assert "latitude=46.190,46.190,46.190&longitude=6.770,6.770,6.770&elevation=1000,1500,2000&hourly=" in asked[0]


def two_hills():
    """From "base": a chair to the high hill and a chair to the low one, with a blue run down from each."""
    nodes = {n.id: n for n in (Node("base", "Base", 1500), Node("high", "High", 2000), Node("low", "Low", 1700))}
    edges = [Edge("base", top, "lift", None, 5, "open", "chair_lift") for top in ("high", "low")]
    edges += [Edge("high", "base", "run", "blue", 9, "open"), Edge("low", "base", "run", "blue", 5, "open")]
    return Graph(nodes, edges)


def first_hill(conditions, at=9 * 60):
    plan = plan_day(two_hills(), Profile(Discipline.SKI, 3), "base", 60, clock=DayClock(start=at, weather=conditions))
    assert len(plan.steps) == 2  # the other hill is still used later
    return plan.steps[0].lift.target


def test_the_plan_goes_low_in_wind_and_high_on_a_warm_afternoon():
    assert first_hill(CALM) == "high"
    assert first_hill(Conditions(avoid_above=1800, exposed_above=1800)) == "low"
    assert first_hill(Conditions(soft_below=1900)) == "high"
    assert first_hill(Conditions(soft_below=1900), at=13 * 60) == "high"

    hills = two_hills()
    warm = Conditions(soft_below=2000, bottom=1500)
    high, low = (warm.run_worth(run, hills, 13 * 60) for run in hills.edges[2:])
    assert low < high < 1 == warm.run_worth(hills.edges[2], hills, 9 * 60)


def test_the_plan_shows_the_weather_and_is_made_again_when_it_changes(tmp_path, monkeypatch):
    def lift(a, b):
        return {"from": a, "to": b, "type": "lift", "lift_type": "chair_lift", "difficulty": None, "minutes": 5, "status": "unknown"}

    base, top = "n_6.70_46.20", "n_6.71_46.20"
    data = {"nodes": [{"id": base, "name": "Base", "elevation": 1000}, {"id": top, "name": "Top", "elevation": 2000}],
            "edges": [lift(base, top), {**lift(top, base), "type": "run", "lift_type": None, "difficulty": "blue"}]}
    path = tmp_path / "hill_graph.json"
    path.write_text(json.dumps(data))
    monkeypatch.setitem(service.AREAS, "hill", str(path))
    ask = dict(days=1, minutes_per_day=60, date_text=TODAY.isoformat())
    assert service.plan_for("hill", **ask)["days"][0]["weather"] == {"state": "unavailable"}
    monkeypatch.setattr(weather, "_kept", {})
    monkeypatch.setattr(weather, "_download", lambda *_: answer(wind_gusts_10m=60))
    shown = service.plan_for("hill", **ask)["days"][0]["weather"]
    assert (shown["kind"], shown["gusts_kmh"], shown["source"]) == ("wind", 60, "Open-Meteo")
    assert [level["elevation_m"] for level in shown["levels"]] == [1000, 1500, 2000]
