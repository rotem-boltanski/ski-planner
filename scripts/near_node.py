"""Why is a node cut off? Show the nearest other nodes of every node with a given name.

Usage (from the project folder):
    python scripts/near_node.py data/avoriaz_graph.json "Prodains Express"

For each matching node it prints its 6 nearest nodes: horizontal distance, height difference,
and what kind of edges touch them. Read-only.
"""

import json
import math
import sys


def lon_lat(node_id: str) -> tuple[float, float]:
    _, lon, lat = node_id.split("_")  # ids look like n_6.7784_46.1872
    return float(lon), float(lat)


def distance_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    mean_lat = math.radians((a[1] + b[1]) / 2)
    dx = math.radians(b[0] - a[0]) * 6371000 * math.cos(mean_lat)
    dy = math.radians(b[1] - a[1]) * 6371000
    return math.hypot(dx, dy)


def main(path: str, text: str) -> None:
    graph = json.load(open(path))
    nodes = {n["id"]: n for n in graph["nodes"]}
    kinds: dict[str, set[str]] = {n: set() for n in nodes}
    for e in graph["edges"]:
        kinds[e["from"]].add(f'{e["type"]} out')
        kinds[e["to"]].add(f'{e["type"]} in')

    matches = [n for n in nodes.values() if text.lower() in n["name"].lower()]
    if not matches:
        sys.exit(f"no node has a name containing {text!r}")
    for node in matches:
        print(f'== {node["name"]}  {node["elevation"]:.0f} m  ({", ".join(sorted(kinds[node["id"]]))})')
        here = lon_lat(node["id"])
        others = sorted(
            (n for n in nodes.values() if n["id"] != node["id"]),
            key=lambda n: distance_m(here, lon_lat(n["id"])),
        )
        for other in others[:6]:
            d = distance_m(here, lon_lat(other["id"]))
            dz = other["elevation"] - node["elevation"]
            print(f'   {d:6.0f} m away, {dz:+5.0f} m height  {other["name"]:26} '
                  f'({", ".join(sorted(kinds[other["id"]]))})')


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: python scripts/near_node.py <graph json> <part of a node name>")
    main(sys.argv[1], sys.argv[2])
