"""Are our lift ride times believable? Compare them with LiftRadar's real lift lengths.

Usage (from the project folder):
    PYTHONPATH=src python scripts/compare_lift_times.py data/avoriaz_graph.json data/raw/avoriaz_details.json

For every lift we can match by its bottom and top heights (+-3 m) we print the length,
our ride time, and the speed those two imply. Speeds outside a normal range for the
lift type are marked with !!. This only reports, it changes nothing.
"""

import json
import sys

from ski_planner.graph import load_graph

# Plausible ride speeds in metres per second, by lift type (generous ranges).
SPEED_RANGE = {
    "gondola": (3.5, 8.0),
    "cable_car": (3.5, 12.0),
    "chair_lift": (1.5, 6.0),
    "drag_lift": (1.5, 4.0),
    "platter": (1.5, 3.5),
    "t-bar": (1.5, 4.0),
    "rope_tow": (0.8, 3.0),
    "magic_carpet": (0.5, 1.5),
}
HEIGHT_TOLERANCE = 3  # metres


def main(graph_path, details_path):
    graph = load_graph(graph_path)
    with open(details_path) as f:
        details = json.load(f)

    rows = []
    for lift in details["lifts"]:
        bottom, top = lift.get("map_bottom_m"), lift.get("map_top_m")
        length = lift.get("length_m") or lift.get("map_length_m")
        if bottom is None or top is None or not length:
            continue
        for edge in graph.edges:
            if edge.type != "lift":
                continue
            if (
                abs(graph.nodes[edge.source].elevation - bottom) <= HEIGHT_TOLERANCE
                and abs(graph.nodes[edge.target].elevation - top) <= HEIGHT_TOLERANCE
            ):
                speed = length / (edge.minutes * 60)
                rows.append((speed, lift["name"], edge.lift_type, length, edge.minutes))
                break

    print(f"{len(rows)} lifts matched with a length\n")
    print(f"  {'name':26} {'type':13} {'length':>7} {'our min':>8} {'speed m/s':>10}")
    flagged = 0
    for speed, name, lift_type, length, minutes in sorted(rows):
        low, high = SPEED_RANGE.get(lift_type, (0, 99))
        mark = "  !!" if not low <= speed <= high else ""
        flagged += bool(mark)
        print(f"  {name[:26]:26} {str(lift_type)[:13]:13} {length:7.0f} {minutes:8.1f} {speed:10.1f}{mark}")
    print(f"\n{flagged} of {len(rows)} outside the normal range for their type")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: python scripts/compare_lift_times.py GRAPH_JSON LIFTRADAR_JSON")
    main(*sys.argv[1:])
