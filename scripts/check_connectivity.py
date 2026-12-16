"""How well is a built graph connected? (status is ignored: we only look at the shape.)

Usage (from the project folder):
    PYTHONPATH=src python scripts/check_connectivity.py data/avoriaz_graph.json
    PYTHONPATH=src python scripts/check_connectivity.py data/avoriaz_graph.json "Prodains Express"

The optional second argument is part of a node name: the lowest node with that name
is the starting point (default: the lowest node of the whole graph).
"""

import sys
from collections import Counter, deque

from ski_planner.graph import load_graph


def main(path: str, start_text: str | None = None) -> None:
    graph = load_graph(path)

    # Groups of nodes that touch each other, ignoring direction (union-find).
    parent = {n: n for n in graph.nodes}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for e in graph.edges:
        parent[find(e.source)] = find(e.target)
    groups = Counter(find(n) for n in graph.nodes)
    sizes = sorted(groups.values(), reverse=True)
    print(f"{len(graph.nodes)} nodes, {len(graph.edges)} edges")
    print(f"connected groups (ignoring direction): {len(groups)}")
    print("biggest group sizes:", sizes[:8])

    # What can you reach by following edge directions from the lowest node?
    outgoing = {n: [] for n in graph.nodes}
    for e in graph.edges:
        outgoing[e.source].append(e.target)
    candidates = [n for n in graph.nodes.values()
                  if start_text is None or start_text.lower() in n.name.lower()]
    if not candidates:
        sys.exit(f"no node has a name containing {start_text!r}")
    lowest = min(candidates, key=lambda n: n.elevation)
    seen = {lowest.id}
    queue = deque([lowest.id])
    while queue:
        for nxt in outgoing[queue.popleft()]:
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    print(f"from {lowest.name} ({lowest.elevation:.0f} m) you can reach "
          f"{len(seen)} of {len(graph.nodes)} nodes")

    lifts = [e for e in graph.edges if e.type == "lift"]
    cut_off = sorted({graph.nodes[e.source].name for e in lifts if e.source not in seen})
    print(f"lifts you cannot get on from there: {len(cut_off)} names of {len(lifts)} lifts")
    print("  ", ", ".join(cut_off))

    dead_ends = [n for n in graph.nodes if not outgoing[n]]
    print(f"nodes with no way out: {len(dead_ends)}")


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit("usage: python scripts/check_connectivity.py <graph json> [start node name]")
    main(sys.argv[1], sys.argv[2] if len(sys.argv) == 3 else None)
