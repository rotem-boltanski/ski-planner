"""Experiment: what happens if we treat nearby points as the same place?

For several distances R (metres) it merges nodes that are closer than R horizontally
and within 20 m in height, and prints how the graph connects. It changes no files.

Usage (from the project folder):
    python scripts/try_snapping.py data/avoriaz_graph.json
"""

import json
import math
import sys
from collections import Counter, deque

MAX_HEIGHT_DIFF_M = 20.0


def lon_lat(node_id: str) -> tuple[float, float]:
    _, lon, lat = node_id.split("_")  # ids look like n_6.7784_46.1872
    return float(lon), float(lat)


def distance_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    mean_lat = math.radians((a[1] + b[1]) / 2)
    dx = math.radians(b[0] - a[0]) * 6371000 * math.cos(mean_lat)
    dy = math.radians(b[1] - a[1]) * 6371000
    return math.hypot(dx, dy)


def analyse(graph: dict, radius: float) -> None:
    nodes = graph["nodes"]
    pos = {n["id"]: lon_lat(n["id"]) for n in nodes}
    elev = {n["id"]: n["elevation"] for n in nodes}
    name = {n["id"]: n["name"] for n in nodes}

    parent = {n["id"]: n["id"] for n in nodes}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    ids = list(parent)
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            if abs(elev[a] - elev[b]) <= MAX_HEIGHT_DIFF_M and distance_m(pos[a], pos[b]) <= radius:
                parent[find(a)] = find(b)

    merged = {find(n) for n in ids}
    edges = [(find(e["from"]), find(e["to"])) for e in graph["edges"]]
    loops = sum(a == b for a, b in edges)
    edges = [(a, b) for a, b in edges if a != b]

    # Groups ignoring direction
    g_parent = {n: n for n in merged}

    def g_find(x: str) -> str:
        while g_parent[x] != x:
            g_parent[x] = g_parent[g_parent[x]]
            x = g_parent[x]
        return x

    for a, b in edges:
        g_parent[g_find(a)] = g_find(b)
    sizes = sorted(Counter(g_find(n) for n in merged).values(), reverse=True)

    # Reach by following directions from the lowest node
    out: dict[str, list[str]] = {n: [] for n in merged}
    for a, b in edges:
        out[a].append(b)
    lowest = find(min(ids, key=lambda n: elev[n]))  # same start point for every R
    seen = {lowest}
    queue = deque([lowest])
    while queue:
        for nxt in out[queue.popleft()]:
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)

    print(f"R = {radius:4.0f} m: {len(merged):3} nodes, {len(sizes):3} groups "
          f"(biggest {sizes[:3]}), reach from {name[min(ids, key=lambda n: elev[n])]}: {len(seen)}, "
          f"edges that became loops: {loops}")


def main(path: str) -> None:
    graph = json.load(open(path))
    for radius in (10, 25, 50, 100):
        analyse(graph, radius)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python scripts/try_snapping.py <graph json>")
    main(sys.argv[1])
