"""Two corrections to the lifts of OpenSkiData, used when a graph is built.

- A lift that is not in use any more must not be part of a plan.
- A lift with a middle station is drawn as two lines, and each carries the ride time of the
  whole lift. The time is shared between them, or the ride would count twice.
"""

from math import cos, hypot, radians

TOUCHING_M = 60  # the pieces of one lift meet this close to each other


def in_use(lift: dict) -> bool:
    """False for disused, abandoned, planned lifts. "operating" does not mean open today."""
    return (lift["properties"].get("status") or "operating") == "operating"


def _metres(a, b) -> float:
    return hypot((a[0] - b[0]) * 111_320 * cos(radians(a[1])), (a[1] - b[1]) * 110_540)


def _length(lift: dict) -> float:
    points = lift["geometry"]["coordinates"]
    return sum(_metres(a, b) for a, b in zip(points, points[1:]))


def _names(lift: dict) -> set[str]:
    return {part.strip().lower() for part in (lift["properties"].get("name") or "").split(",") if part.strip()}


def _ends(lift: dict):
    points = lift["geometry"]["coordinates"]
    return sorted((points[0], points[-1]), key=lambda p: p[2])  # bottom, top


def _same_lift(a: dict, b: dict) -> bool:
    """Two pieces in a row of one lift: same type and time, a name in common, and the top of one at the bottom of the other."""
    p, q = a["properties"], b["properties"]
    if (p.get("liftType"), p.get("duration")) != (q.get("liftType"), q.get("duration")) or not _names(a) & _names(b):
        return False
    (low_a, top_a), (low_b, top_b) = _ends(a), _ends(b)
    return min(_metres(top_a, low_b), _metres(top_b, low_a)) <= TOUCHING_M


def ride_seconds(lifts: list[dict]) -> list[float | None]:
    """The ride time of every lift, in the same order. None where OpenStreetMap has none."""
    usable = [f["geometry"]["type"] == "LineString" and bool(f["properties"].get("duration")) for f in lifts]
    result = []
    for i, lift in enumerate(lifts):
        if not usable[i]:
            result.append(None)
            continue
        others = [f for j, f in enumerate(lifts) if j != i and usable[j] and _same_lift(lift, f)]
        whole = _length(lift) + sum(_length(f) for f in others)
        result.append(lift["properties"]["duration"] * (_length(lift) / whole if whole else 1))
    return result
