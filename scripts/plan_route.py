"""Plan one route for a given DAY, using the status rule from ski_planner.status.

Usage (from the project folder):
    PYTHONPATH=src python scripts/plan_route.py data/avoriaz_graph.json "Prodains Express" "Lindarets" 3 ski today
    PYTHONPATH=src python scripts/plan_route.py data/avoriaz_graph.json "Prodains Express" "Lindarets" 3 ski 2027-02-22

Arguments after the graph: START text, GOAL text, level (1-5), ski|snowboard, today|YYYY-MM-DD.
- today:      only edges with status "open" are used (unknown and closed are refused).
- a later day: planning mode, every edge is assumed open (a normal day). The answer says so.
If there is no route today, we also look for a route assuming everything is open and list
which of its edges are not open today (these are what blocks you).
"""

import sys
from collections import defaultdict
from datetime import date

from ski_planner.cost import edge_cost
from ski_planner.graph import load_graph
from ski_planner.profile import Discipline, Profile
from ski_planner.routing import shortest_path
from ski_planner.status import PLANNING_NOTE, edge_for_day


def best_route(graph, starts, goals, profile):
    best = None
    for s in starts:
        for g in goals:
            result = shortest_path(graph, s, g, profile)
            if result is not None and (best is None or result[0] < best[0]):
                best = result
    return best


def print_route(graph, route, profile, real_status):
    """Print the steps; return the steps whose REAL status is not open."""
    minutes, nodes = route
    pairs = defaultdict(list)
    for e in graph.edges:
        pairs[(e.source, e.target)].append(e)
    print(f"{minutes:.1f} min, {len(nodes) - 1} steps")
    blockers = []
    for a, b in zip(nodes, nodes[1:]):
        e = min(pairs[(a, b)], key=lambda e: edge_cost(e, profile) or 1e9)
        real = real_status[(a, b, e.type, e.lift_type, e.difficulty)]
        label = e.lift_type or e.difficulty or ""
        print(f"  {graph.nodes[a].name[:24]:24} {graph.nodes[a].elevation:5.0f} m --{e.type} {label} [{real}]--> "
              f"{graph.nodes[b].name[:24]} {graph.nodes[b].elevation:5.0f} m")
        if real != "open":
            blockers.append(f"{graph.nodes[a].name[:24]} -> {graph.nodes[b].name[:24]} ({e.type} {label}): {real}")
    return blockers


def main(path, start_text, goal_text, level, discipline, day_text):
    today = date.today()
    day = today if day_text == "today" else date.fromisoformat(day_text)

    graph = load_graph(path)
    real_status = {(e.source, e.target, e.type, e.lift_type, e.difficulty): e.status for e in graph.edges}
    profile = Profile(Discipline(discipline), int(level))
    starts = [n.id for n in graph.nodes.values() if start_text.lower() in n.name.lower()]
    goals = [n.id for n in graph.nodes.values() if goal_text.lower() in n.name.lower()]
    if not starts or not goals:
        sys.exit("no node with that name")

    # The one place that decides which status to use on this day.
    graph.edges = [edge_for_day(e, day, today) for e in graph.edges]

    if day == today:
        route = best_route(graph, starts, goals, profile)
        if route is not None:
            print_route(graph, route, profile, real_status)
            return
        print("NO ROUTE with the current status (only open edges are used).")
        graph.edges = [edge_for_day(e, date.max, today) for e in graph.edges]  # assume open
    else:
        print(PLANNING_NOTE)

    route = best_route(graph, starts, goals, profile)
    if route is None:
        print("No route even if everything were open: the graph has no path (see check_area.py).")
        return
    if day == today:
        print("\nIf everything were open there would be this route:")
    blockers = print_route(graph, route, profile, real_status)
    if day == today and blockers:
        print(f"\nsteps that are NOT open today ({len(blockers)}):")
        for b in blockers:
            print(f"  {b}")


if __name__ == "__main__":
    if len(sys.argv) != 7:
        sys.exit('usage: python scripts/plan_route.py GRAPH_JSON "START" "GOAL" LEVEL ski|snowboard today|YYYY-MM-DD')
    main(*sys.argv[1:])
