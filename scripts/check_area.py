"""One report for a built area graph: is it connected well enough to plan with?

Usage (from the project folder):
    PYTHONPATH=src python scripts/check_area.py data/avoriaz_graph.json

No human needed when it says PASS. When it says REVIEW it lists the few suspicious lifts and the
exact command to look at each one. Status is ignored (all edges count): this checks the SHAPE.

How it decides:
- hub = the lift station from which you can reach the most places (found automatically).
- "entrance" lift = its bottom has nothing leading into it (a valley start). Fine, not suspicious.
- "suspicious" lift = its bottom DOES have edges leading in, but you still cannot reach it from the hub.
"""

import sys
from collections import Counter, defaultdict

from ski_planner.graph import load_graph


def reach(start: str, out: dict[str, list[str]]) -> set[str]:
    seen, todo = {start}, [start]
    while todo:
        for nxt in out[todo.pop()]:
            if nxt not in seen:
                seen.add(nxt)
                todo.append(nxt)
    return seen


def main(path: str) -> None:
    graph = load_graph(path)
    out = defaultdict(list)
    has_incoming = set()
    for e in graph.edges:
        out[e.source].append(e.target)
        has_incoming.add(e.target)

    kinds = Counter(e.type for e in graph.edges)
    lifts = [e for e in graph.edges if e.type == "lift"]
    print(f"{len(graph.nodes)} nodes, {len(graph.edges)} edges: "
          f"{kinds['lift']} lifts, {kinds['run']} runs, {kinds['walk']} walks")
    if kinds["walk"] > 3 * (kinds["lift"] + kinds["run"]):
        print("WARNING: walks are more than 3x the real edges; check for shortcuts")

    best_start, best_set = None, set()
    for bottom in {e.source for e in lifts}:
        found = reach(bottom, out)
        if len(found) > len(best_set):
            best_start, best_set = bottom, found
    hub = graph.nodes[best_start]
    print(f"hub: {hub.name} ({hub.elevation:.0f} m), reaches {len(best_set)} of {len(graph.nodes)} nodes")

    entrances, suspicious = [], []
    for e in lifts:
        if e.source in best_set:
            continue
        (suspicious if e.source in has_incoming else entrances).append(e)

    def names(edges):
        return sorted({f"{graph.nodes[e.source].name} ({graph.nodes[e.source].elevation:.0f} m)" for e in edges})

    print(f"lifts reachable from the hub: {len(lifts) - len(entrances) - len(suspicious)} of {len(lifts)}")
    print(f"entrance lifts (nothing leads in, fine): {', '.join(names(entrances)) or 'none'}")
    if not suspicious:
        print("PASS: every lift is reachable or is a valley entrance")
        return
    print(f"REVIEW: {len(suspicious)} suspicious lifts (edges lead into them, but the hub cannot reach them):")
    for name in names(suspicious):
        short = name.split(" (")[0]
        print(f"  {name}")
        print(f'     look: PYTHONPATH=src python scripts/closest_gap.py {path} "{hub.name}" "{short}"')


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python scripts/check_area.py GRAPH_JSON")
    main(sys.argv[1])
