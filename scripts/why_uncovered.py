"""Why does a trip plan leave some runs uncovered?

Usage (from the project folder):
    PYTHONPATH=src python scripts/why_uncovered.py data/avoriaz_graph.json "Prodains Express" 3 ski 5 360

Classes:
  A  the run cannot be reached at all from the start
  B  reachable, but it cannot be part of a lap that returns to the SAME lift bottom
  C  it could be part of such a lap, but the plan did not choose it
"""

import sys
from collections import Counter
from datetime import date

from ski_planner.cost import edge_cost
from ski_planner.graph import Graph, load_graph
from ski_planner.paths import build_outgoing
from ski_planner.plan import plan_trip, run_key
from ski_planner.profile import Discipline, Profile
from ski_planner.status import edge_for_day


def reach(outgoing, start):
    found = {start}
    stack = [start]
    while stack:
        node = stack.pop()
        for edge in outgoing.get(node, []):
            if edge.target not in found:
                found.add(edge.target)
                stack.append(edge.target)
    return found


def main(path, start_text, level, discipline, days, minutes):
    graph = load_graph(path)
    graph.edges = [edge_for_day(e, date.max, date.today()) for e in graph.edges]
    profile = Profile(Discipline(discipline), int(level))
    starts = [n for n in graph.nodes.values() if start_text.lower() in n.name.lower()]
    if not starts:
        sys.exit("no node with that name")
    start = min(starts, key=lambda n: n.elevation)

    plans = plan_trip(graph, profile, start.id, int(days), float(minutes))
    covered = plans[-1].seen

    usable = Graph(graph.nodes, [e for e in graph.edges if edge_cost(e, profile) is not None])
    outgoing = build_outgoing(usable)
    reach_cache = {}

    def reach_of(node):
        if node not in reach_cache:
            reach_cache[node] = reach(outgoing, node)
        return reach_cache[node]

    lifts = [e for e in usable.edges if e.type == "lift"]
    from_start = reach_of(start.id)

    classes = Counter()
    examples = {"A": [], "B": [], "C": []}
    runs = {run_key(e): e for e in usable.edges if e.type == "run"}
    for key, run in runs.items():
        if key in covered:
            continue
        if run.source not in from_start:
            label = "A"
        elif not any(
            run.source in reach_of(lift.target) and lift.source in reach_of(run.target)
            for lift in lifts
        ):
            label = "B"
        else:
            label = "C"
        classes[label] += 1
        if len(examples[label]) < 5:
            a, b = graph.nodes[run.source], graph.nodes[run.target]
            examples[label].append(f"{a.elevation:.0f} m -> {b.elevation:.0f} m {run.difficulty} {run.minutes:.1f} min")

    print(f"covered {len(covered)} of {len(runs)} runs; not covered {sum(classes.values())}")
    for label in "ABC":
        print(f"\n{label}: {classes[label]}")
        for example in examples[label]:
            print(f"    {example}")


if __name__ == "__main__":
    if len(sys.argv) != 7:
        sys.exit('usage: python scripts/why_uncovered.py GRAPH_JSON "START" LEVEL ski|snowboard DAYS MINUTES')
    main(*sys.argv[1:])
