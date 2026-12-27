"""Cut runs into pieces where another run or a lift meets them half-way.

The graph only joins the ends of runs. In OpenSkiData many runs end (or start) in the middle of
another one, and without a cut there the planner sees a dead end. The graph builder and the map
use the same function, so both know the same pieces.
"""

import math

NEAR_M = 12.0  # an end this close to a line touches it
END_M = 20.0  # no cut this close to the end of a run: the normal walk links join those
HEIGHT_M = 15.0  # a bridge or a tunnel is close on the map, but not in height


def _flat(point, squeeze: float) -> tuple[float, float]:
    return point[0] * 111320 * squeeze, point[1] * 111320


def _closest_on(line: list, at: tuple) -> tuple[float, int, float]:
    """(distance, segment number, position on the segment from 0 to 1) of the closest point on a line."""
    best = (math.inf, 0, 0.0)
    for i, ((ax, ay), (bx, by)) in enumerate(zip(line, line[1:])):
        dx, dy = bx - ax, by - ay
        length2 = dx * dx + dy * dy
        t = min(1.0, max(0.0, ((at[0] - ax) * dx + (at[1] - ay) * dy) / length2)) if length2 else 0.0
        distance = math.hypot(at[0] - ax - t * dx, at[1] - ay - t * dy)
        if distance < best[0]:
            best = (distance, i, t)
    return best


def cut_line(points: list, meeting: list) -> list[list]:
    """The pieces of one line, cut at every meeting point ([lon, lat, height]) that touches it."""
    squeeze = math.cos(math.radians(points[0][1]))
    flat = [_flat(p, squeeze) for p in points]
    cuts = {}
    for point in meeting:
        at = _flat(point, squeeze)
        if min(math.dist(at, flat[0]), math.dist(at, flat[-1])) < END_M:
            continue
        distance, i, t = _closest_on(flat, at)
        height = points[i][2] + t * (points[i + 1][2] - points[i][2])
        if distance <= NEAR_M and abs(height - point[2]) <= HEIGHT_M:
            cuts.setdefault((i, round(t, 6)), point)
    pieces, piece, previous = [], [points[0]], 0
    last_cut = flat[0]
    for (i, _), point in sorted(cuts.items(), key=lambda c: c[0]):
        if math.dist(_flat(point, squeeze), last_cut) < END_M:
            continue  # two meeting points at the same place: one cut is enough
        piece += points[previous + 1:i + 1]
        if piece[-1] != point:
            piece.append(point)
        pieces.append(piece)
        piece, previous, last_cut = [point], i, _flat(point, squeeze)
    rest = points[previous + 1:]
    if len(piece) == 1 and rest and rest[0] == piece[0]:
        rest = rest[1:]
    return [*pieces, piece + rest]


def cut_runs(runs: list[dict], lifts: list[dict]) -> list[dict]:
    """The same GeoJSON features, with every downhill run cut where runs and lifts meet it."""

    def is_line(feature):
        return feature["geometry"]["type"] == "LineString" and len(feature["geometry"]["coordinates"]) >= 2

    def is_downhill(feature):
        return is_line(feature) and "downhill" in (feature["properties"].get("uses") or ["downhill"])

    ends = [c for f in [*lifts, *runs] if is_line(f) and (f in lifts or is_downhill(f))
            for c in (f["geometry"]["coordinates"][0], f["geometry"]["coordinates"][-1])]
    result = []
    for feature in runs:
        if not is_downhill(feature) or any(len(c) < 3 for c in feature["geometry"]["coordinates"]):
            result.append(feature)
            continue
        for piece in cut_line(feature["geometry"]["coordinates"], [e for e in ends if len(e) > 2]):
            result.append({**feature, "geometry": {"type": "LineString", "coordinates": piece}})
    return result
