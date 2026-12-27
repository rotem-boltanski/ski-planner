import json

from ski_planner import service


def test_runs_that_were_skied_are_not_planned_again(tmp_path, monkeypatch):
    def edge(a, b, kind, **extra):
        return {"from": a, "to": b, "type": kind, "lift_type": None, "difficulty": None,
                "minutes": 4, "status": "unknown", **extra}

    data = {
        "nodes": [
            {"id": "base", "name": "Base", "elevation": 1000},
            {"id": "top", "name": "Top", "elevation": 1500},
        ],
        "edges": [
            edge("base", "top", "lift", lift_type="chair_lift"),
            edge("top", "base", "run", difficulty="blue"),
        ],
    }
    path = tmp_path / "hist_graph.json"
    path.write_text(json.dumps(data))
    monkeypatch.setitem(service.AREAS, "hist", str(path))

    first = service.plan_for("hist", days=1, minutes_per_day=240)
    keys = first["days"][0]["run_keys"]
    assert keys

    second = service.plan_for("hist", days=1, minutes_per_day=240, seen=frozenset(keys))
    steps = second["days"][0]["steps"]
    assert steps and all(s["new_runs"] == 0 for s in steps)  # nothing new is left, so ski the known run again
