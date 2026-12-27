"""Explain how (or whether) you can get from one place to another.

Usage (from the project folder):
    PYTHONPATH=src python scripts/explain_route.py data/avoriaz_graph.json "Prodains Express" "Lindarets"

Tries every node whose name contains the two texts, for a level-5 skier (every colour allowed),
and prints the fastest route found, step by step. If nothing is found it says so.
"""

import sys
from dataclasses import replace

from ski_planner.graph import load_graph
from ski_planner.profile import Discipline, Profile
from ski_planner.routing import shortest_path


def main(path: str, start_text: str, goal_text: str) -> None:
    graph = load_graph(path)
    # Diagnostic only: real graphs have status "unknown" everywhere (we never assume open),
    # so edge_cost would refuse every edge. Here we ask a different question: is there a PATH?
    graph.edges = [replace(e, status="open") for e in graph.edges]
    print("note: all edges treated as open (this checks the shape of the graph, not real status)")
    starts = [n.id for n in graph.nodes.values() if start_text.lower() in n.name.lower()]
    goals = [n.id for n in graph.nodes.values() if goal_text.lower() in n.name.lower()]
    print(f"{len(starts)} start nodes, {len(goals)} goal nodes")
    if not starts or not goals:
        sys.exit("no node with that name")

    profile = Profile(Discipline.SKI, 5)
    best = None
    for s in starts:
        for g in goals:
            result = shortest_path(graph, s, g, profile)
            if result is not None and (best is None or result[0] < best[0]):
                best = result

    if best is None:
        print("NO ROUTE from any start node to any goal node")
        return

    minutes, route = best
    kinds = {(e.source, e.target): e for e in graph.edges}
    print(f"best route: {minutes:.1f} min, {len(route) - 1} steps")
    for a, b in zip(route, route[1:]):
        e = kinds[(a, b)]
        label = e.lift_type or e.difficulty or ""
        print(f"  {graph.nodes[a].name[:24]:24} {graph.nodes[a].elevation:5.0f} m  --{e.type} {label} {e.minutes:.1f}min-->  {graph.nodes[b].name[:24]} {graph.nodes[b].elevation:5.0f} m")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit('usage: python scripts/explain_route.py GRAPH_JSON "START TEXT" "GOAL TEXT"')
    main(*sys.argv[1:])
