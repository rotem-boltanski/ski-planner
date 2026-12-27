"""Build a graph JSON (lifts only, for now) for one ski area from OpenSkiData.

Usage (from the project folder):
    PYTHONPATH=src python scripts/build_lift_graph.py Avoriaz data/avoriaz_lifts.json
    PYTHONPATH=src python scripts/build_lift_graph.py Avoriaz data/avoriaz_lifts.json --assume-open

Reads data/raw/lifts.geojson. Every lift becomes one edge from its lower end to
its upper end. Two lift ends at the same place (same rounded coordinates) are the
same node, which is how separate lift pieces connect to each other.

Honest limits (also written to the output "notes"):
- The status of every lift is "unknown": OpenSkiData has no live status.
  Routing ignores unknown edges, so with this file there are no routes at all.
  --assume-open writes "open" instead, ONLY to experiment with routes. Never use
  that file as if it were real status.
- "minutes" is an ESTIMATE from length and lift type, not a real timetable.
"""

import json
import math
import sys
from pathlib import Path

RAW_LIFTS = Path("data/raw/lifts.geojson")

# Rough lift speeds in metres per second, by OpenSkiData liftType. Estimates only.
SPEED_M_PER_S = {
    "gondola": 5.0,
    "cable_car": 6.0,
    "chair_lift": 2.5,
    "mixed_lift": 4.0,
    "drag_lift": 2.5,
    "platter": 2.5,
    "t-bar": 2.5,
    "rope_tow": 2.0,
    "magic_carpet": 0.7,
}
DEFAULT_SPEED = 2.0
BOARDING_MINUTES = 1.0
SKIP_STATUSES = {"abandoned", "disused"}


def node_id(lon: float, lat: float) -> str:
    """Same place (to about 10 metres) -> same node id."""
    return f"n_{lon:.4f}_{lat:.4f}"


def length_m(a: list[float], b: list[float]) -> float:
    """Straight distance between two [lon, lat, elevation] points, in metres."""
    mean_lat = math.radians((a[1] + b[1]) / 2)
    dx = math.radians(b[0] - a[0]) * 6371000 * math.cos(mean_lat)
    dy = math.radians(b[1] - a[1]) * 6371000
    dz = b[2] - a[2]
    return math.sqrt(dx * dx + dy * dy + dz * dz)


def main(area_name: str, out_path: str, assume_open: bool) -> None:
    with open(RAW_LIFTS) as f:
        data = json.load(f)

    nodes: dict[str, dict] = {}
    edges: list[dict] = []
    skipped = 0
    reversed_count = 0

    for feat in data["features"]:
        props = feat["properties"]
        areas = props.get("skiAreas") or []
        if not any(a["properties"]["name"] == area_name for a in areas):
            continue
        coords = feat["geometry"]["coordinates"]
        if feat["geometry"]["type"] != "LineString" or len(coords) < 2:
            skipped += 1
            continue
        if props.get("status") in SKIP_STATUSES:
            skipped += 1
            continue

        bottom, top = coords[0], coords[-1]
        if bottom[2] > top[2]:  # never trust the order: lower end is the source
            bottom, top = top, bottom
            reversed_count += 1

        ends = []
        for point in (bottom, top):
            nid = node_id(point[0], point[1])
            nodes.setdefault(
                nid, {"id": nid, "name": props.get("name") or nid, "elevation": point[2]}
            )
            ends.append(nid)
        if ends[0] == ends[1]:
            skipped += 1
            continue

        lift_type = props.get("liftType")
        speed = SPEED_M_PER_S.get(lift_type, DEFAULT_SPEED)
        minutes = round(length_m(bottom, top) / speed / 60 + BOARDING_MINUTES, 1)
        edges.append(
            {
                "from": ends[0],
                "to": ends[1],
                "type": "lift",
                "lift_type": lift_type,
                "difficulty": None,
                "minutes": minutes,
                "status": "open" if assume_open else "unknown",
            }
        )

    out = {
        "notes": (
            "Lifts only. minutes are estimates. "
            + (
                "ASSUMED OPEN for experiments, NOT real status."
                if assume_open
                else "status is unknown for all (no live data)."
            )
        ),
        "nodes": list(nodes.values()),
        "edges": edges,
    }
    with open(out_path, "w") as f:
        json.dump(out, f, indent=1)

    print(f"{area_name}: {len(edges)} lifts, {len(nodes)} nodes")
    print(f"skipped: {skipped}, reversed (top was listed first): {reversed_count}")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--assume-open"]
    if len(args) != 2:
        sys.exit("usage: python scripts/build_lift_graph.py <ski area name> <output json> [--assume-open]")
    main(args[0], args[1], "--assume-open" in sys.argv)
