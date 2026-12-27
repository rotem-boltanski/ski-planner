import json
from types import SimpleNamespace

import pytest

from ski_planner import service, shapes
from ski_planner.graph import Edge
from ski_planner.shapes import load_shapes, relief_for, shape_of, simplify

TOP, BEND, LOW = [6.8, 46.2, 2000], [6.81, 46.195, 1800], [6.8, 46.19, 1600]


def feature(points, **properties):
    return {"type": "Feature", "properties": properties, "geometry": {"type": "LineString", "coordinates": points}}


def edge(kind, start, end, difficulty=None, lift_type=None):
    name = "n_{0[0]:.4f}_{0[1]:.4f}".format
    return SimpleNamespace(type=kind, difficulty=difficulty, lift_type=lift_type, source=name(start), target=name(end))


@pytest.fixture
def area(tmp_path, monkeypatch):
    graph = {
        "nodes": [{"id": edge("lift", p, p).source, "name": n, "elevation": p[2]} for n, p in (("Top", TOP), ("Low", LOW))],
        "edges": [
            {"from": edge("lift", LOW, TOP).source, "to": edge("lift", LOW, TOP).target, "type": "lift",
             "lift_type": "chair_lift", "difficulty": None, "minutes": 5, "status": "unknown"},
            {"from": edge("run", TOP, LOW).source, "to": edge("run", TOP, LOW).target, "type": "run",
             "lift_type": None, "difficulty": "blue", "minutes": 4, "status": "unknown"},
        ],
    }
    path = tmp_path / "shapely_graph.json"
    path.write_text(json.dumps(graph))
    (tmp_path / "shapely_lifts.geojson").write_text(json.dumps({"features": [feature([TOP, LOW], name="Chair")]}))
    (tmp_path / "shapely_runs.geojson").write_text(
        json.dumps({"features": [feature([TOP, BEND, LOW], name="Curvy", difficulty="easy")]}))
    monkeypatch.setitem(service.AREAS, "shapely", str(path))
    return str(path)


def test_simplify_keeps_bends_and_drops_points_on_the_line():
    halfway = [6.805, 46.1975, 1900]
    assert simplify([TOP, halfway, BEND, LOW]) == [TOP, BEND, LOW]


def test_a_run_gets_its_curve_and_name(area):
    found = shape_of(edge("run", TOP, LOW, "blue"), area)
    assert found == {"path": [TOP[:2], BEND[:2], LOW[:2]], "name": "Curvy"}


def test_a_lift_drawn_from_the_top_is_turned_around(area):
    assert shape_of(edge("lift", LOW, TOP), area)["path"] == [LOW[:2], TOP[:2]]


def test_unknown_edges_and_missing_files_have_no_shape(area, tmp_path):
    assert shape_of(edge("walk", TOP, LOW), area) == {}
    assert load_shapes(str(tmp_path / "other_graph.json")) == {}


def test_the_map_carries_shapes(area):
    segments = service.map_for("shapely")["segments"]
    assert {s["name"] for s in segments} == {"Chair", "Curvy"}
    assert max(len(s["path"]) for s in segments) == 3


def test_relief_only_when_the_picture_is_there(tmp_path, monkeypatch):
    monkeypatch.setattr(shapes, "STATIC", tmp_path)
    assert relief_for("avoriaz") is None
    (tmp_path / "relief-avoriaz.jpg").write_bytes(b"x")
    assert relief_for("avoriaz")["url"] == "/static/relief-avoriaz.jpg"
    assert relief_for("nowhere") is None


def test_a_cabin_lift_can_be_ridden_down(area):
    down = shape_of(edge("walk", TOP, LOW, lift_type="gondola"), area)
    assert down == {"path": [TOP[:2], LOW[:2]], "name": "Chair", "down": True}


def test_only_cabin_lifts_go_down():
    def lift(kind):
        return Edge("low", "top", "lift", None, 6, "open", kind)

    down = service.rides_down([lift("gondola"), lift("chair_lift"), Edge("top", "low", "run", "blue", 4, "open")])
    assert down == [Edge("top", "low", "walk", None, 6, "open", "gondola")]
