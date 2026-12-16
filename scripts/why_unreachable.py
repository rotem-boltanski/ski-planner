"""Why can't we get to a place? Shows, for every node with that name, who points into it.

Usage (from the project folder):
    PYTHONPATH=src python scripts/why_unreachable.py data/avoriaz_graph.json "Prodains Express" "Proclou"

Status is ignored (all edges count). For each node whose name contains the second text:
is it reachable from the start, and which edges lead into it (and are THEY reachable)?
"""

import sys
from collections import defaultdict

from ski_planner.graph import load_graph


def main(path: str, start_text: str, target_text: str) -> None:
    graph = load_graph(path)
    out = defaultdict(list)
    incoming = defaultdict(list)
    for e in graph.edges:
        out[e.source].append(e)
        incoming[e.target].append(e)

    starts = [n.id for n in graph.nodes.values() if start_text.lower() in n.name.lower()]
    seen = set(starts)
    todo = list(starts)
    while todo:
        node = todo.pop()
        for e in out[node]:
            if e.target not in seen:
                seen.add(e.target)
                todo.append(e.target)
    print(f"reachable from '{start_text}': {len(seen)} of {len(graph.nodes)} nodes")

    for n in sorted(graph.nodes.values(), key=lambda n: n.elevation):
        if target_text.lower() not in n.name.lower():
            continue
        flag = "REACHABLE" if n.id in seen else "not reachable"
        print(f"\n{n.name}  {n.elevation:.0f} m  [{flag}]  out: {len(out[n.id])}  in: {len(incoming[n.id])}")
        for e in incoming[n.id]:
            src = graph.nodes[e.source]
            mark = "yes" if e.source in seen else "no "
            kind = e.lift_type or e.difficulty or ""
            print(f"    in <- {e.type} {kind:10} from {src.name[:26]:26} {src.elevation:5.0f} m  (source reachable: {mark})")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit('usage: python scripts/why_unreachable.py GRAPH_JSON "START TEXT" "TARGET TEXT"')
    main(*sys.argv[1:])
