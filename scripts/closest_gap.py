"""What is the smallest missing link between where you start and a place you cannot reach?

Usage (from the project folder):
    PYTHONPATH=src python scripts/closest_gap.py data/avoriaz_graph.json "Prodains Express" "Chapelle"

Status is ignored. We take every node that could lead TO the target (following edges backwards)
but that you cannot reach from the start, and list the ones closest to the part of the map you
CAN reach: distance, height difference, and which way the walk would have to go.
"""

import math
import sys
from collections import defaultdict

from ski_planner.graph import load_graph


def metres(a: tuple[float, float], b: tuple[float, float]) -> float:
    dlat = (b[1] - a[1]) * 111_320
    dlon = (b[0] - a[0]) * 111_320 * math.cos(math.radians((a[1] + b[1]) / 2))
    return math.hypot(dlat, dlon)


def spread(start_nodes: list[str], links: dict[str, list[str]]) -> set[str]:
    seen, todo = set(start_nodes), list(start_nodes)
    while todo:
        for nxt in links[todo.pop()]:
            if nxt not in seen:
                seen.add(nxt)
                todo.append(nxt)
    return seen


def main(path: str, start_text: str, target_text: str) -> None:
    graph = load_graph(path)
    forward, backward = defaultdict(list), defaultdict(list)
    for e in graph.edges:
        forward[e.source].append(e.target)
        backward[e.target].append(e.source)

    starts = [n.id for n in graph.nodes.values() if start_text.lower() in n.name.lower()]
    targets = [n.id for n in graph.nodes.values() if target_text.lower() in n.name.lower()]
    reachable = spread(starts, forward)
    feeders = spread(targets, backward) - reachable  # could lead to the target, but we cannot reach them
    print(f"{len(reachable)} nodes reachable, {len(feeders)} nodes that lead to '{target_text}' but are cut off")

    pos = {}
    for nid in graph.nodes:
        _, lon, lat = nid.split("_")
        pos[nid] = (float(lon), float(lat))

    pairs = []
    for f in feeders:
        for r in reachable:
            pairs.append((metres(pos[f], pos[r]), r, f))
    pairs.sort()
    print("closest pairs (reachable node -> cut-off node):")
    for dist, r, f in pairs[:10]:
        a, b = graph.nodes[r], graph.nodes[f]
        print(f"  {dist:5.0f} m  height {b.elevation - a.elevation:+4.0f} m   {a.name[:24]:24} {a.elevation:5.0f} m  ->  {b.name[:24]:24} {b.elevation:5.0f} m")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit('usage: python scripts/closest_gap.py GRAPH_JSON "START TEXT" "TARGET TEXT"')
    main(*sys.argv[1:])
