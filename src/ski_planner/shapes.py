"""The real shape and name of every lift and run, for drawing the map.

The planner only needs to know where an edge starts and ends, so the graph file keeps no
curves. The OpenSkiData files next to it do. This module reads them and finds the shape of
an edge by its two end points. Without those files the map falls back to straight lines.
"""

import json
import math
from functools import lru_cache
from pathlib import Path

from ski_planner.junctions import cut_runs
from ski_planner.names import readable

DIFFICULTY_TO_COLOR = {
    "novice": "green",
    "easy": "blue",
    "intermediate": "red",
    "advanced": "black",
    "expert": "black",
}
TOLERANCE_M = 4.0  # a point closer than this to the simplified line is dropped

# Corners of the background pictures: west, south, east, north (see scripts/build_relief.py).
RELIEF_BOUNDS = {
    "avoriaz": (6.68, 46.13, 6.87, 46.25),
    "bansko": (23.38, 41.73, 23.54, 41.86),
}
STATIC = Path(__file__).parent / "static"


def _node_id(point) -> str:
    """The same id that scripts/build_area_graph.py gives to this place."""
    return f"n_{point[0]:.4f}_{point[1]:.4f}"


def simplify(points: list, tolerance: float = TOLERANCE_M) -> list:
    """Fewer points, same shape (Douglas-Peucker): keep a point only if it bends the line."""
    if len(points) < 3:
        return list(points)
    squeeze = math.cos(math.radians(points[0][1]))
    flat = [(p[0] * 111320 * squeeze, p[1] * 111320) for p in points]
    keep = {0, len(points) - 1}
    todo = [(0, len(points) - 1)]
    while todo:
        first, last = todo.pop()
        (ax, ay), (bx, by) = flat[first], flat[last]
        dx, dy = bx - ax, by - ay
        length2 = dx * dx + dy * dy
        worst, where = tolerance, None
        for i in range(first + 1, last):
            px, py = flat[i][0] - ax, flat[i][1] - ay
            t = min(1, max(0, (px * dx + py * dy) / length2)) if length2 else 0
            distance = math.hypot(px - t * dx, py - t * dy)
            if distance > worst:
                worst, where = distance, i
        if where is not None:
            keep.add(where)
            todo += [(first, where), (where, last)]
    return [points[i] for i in sorted(keep)]


def _features(path: Path) -> list:
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))["features"]


@lru_cache(maxsize=8)
def load_shapes(graph_path: str) -> dict:
    """{(type, difficulty, from id, to id): {"path": [[lon, lat], ...], "name": text or None}}"""
    graph_file = Path(graph_path)
    area = graph_file.name.removesuffix("_graph.json")
    shapes = {}
    lifts, runs = (_features(graph_file.with_name(f"{area}_{kind}s.geojson")) for kind in ("lift", "run"))
    # the pieces of runs that meet others half-way, and the whole runs for graphs built before runs were cut
    for kind, features in (("lift", lifts), ("run", cut_runs(runs, lifts)), ("run", runs)):
        for feature in features:
            geometry, properties = feature["geometry"], feature["properties"]
            if geometry["type"] != "LineString" or len(geometry["coordinates"]) < 2:
                continue
            path = [[round(p[0], 5), round(p[1], 5)] for p in simplify(geometry["coordinates"])]
            color = DIFFICULTY_TO_COLOR.get(properties.get("difficulty")) if kind == "run" else None
            start, end = _node_id(geometry["coordinates"][0]), _node_id(geometry["coordinates"][-1])
            name = readable(properties.get("name"))
            shapes.setdefault((kind, color, start, end), {"path": path, "name": name})
            # lifts are sometimes drawn from the top down, and some runs are open both ways
            shapes.setdefault((kind, color, end, start), {"path": path[::-1], "name": name})
    return shapes


def shape_of(edge, graph_path: str) -> dict:
    """{"path": ..., "name": ...} of an edge, or {} if we do not know its shape.

    A "walk" with a lift type is a ride down in a cabin lift (see service.rides_down): "down" is added.
    """
    shapes = load_shapes(str(graph_path))
    if edge.type == "walk" and edge.lift_type:
        return {**shapes.get(("lift", None, edge.source, edge.target), {}), "down": True}
    return shapes.get((edge.type, edge.difficulty, edge.source, edge.target), {})


def relief_for(area: str) -> dict | None:
    """The background picture of the area and its corners, or None if there is no picture."""
    if area not in RELIEF_BOUNDS or not (STATIC / f"relief-{area}.jpg").exists():
        return None
    return {"url": f"/static/relief-{area}.jpg", "bounds": list(RELIEF_BOUNDS[area])}
