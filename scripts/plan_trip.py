"""Plan a whole trip: several ski days that cover as many different runs as possible.

Usage (from the project folder):
    PYTHONPATH=src python scripts/plan_trip.py data/avoriaz_graph.json "Prodains Express" 3 ski 5 360
Arguments: GRAPH, START text, LEVEL (1-5), ski|snowboard, DAYS, MINUTES per day.
Start = the lowest node whose name contains START (the valley station).
Planning mode: every lift and run is assumed open (see ski_planner.status).
"""

import sys
from datetime import date

from ski_planner.cost import edge_cost
from ski_planner.graph import load_graph
from ski_planner.plan import plan_trip, run_key
from ski_planner.profile import Discipline, Profile
from ski_planner.status import PLANNING_NOTE, edge_for_day


def main(path, start_text, level, discipline, days, minutes):
    graph = load_graph(path)
    graph.edges = [edge_for_day(e, date.max, date.today()) for e in graph.edges]
    profile = Profile(Discipline(discipline), int(level))
    starts = [n for n in graph.nodes.values() if start_text.lower() in n.name.lower()]
    if not starts:
        sys.exit("no node with that name")
    start = min(starts, key=lambda n: n.elevation)

    plans = plan_trip(graph, profile, start.id, int(days), float(minutes))
    print(PLANNING_NOTE)
    print(f"start: {start.name} ({start.elevation:.0f} m)")
    total_runs = len({run_key(e) for e in graph.edges if e.type == "run" and edge_cost(e, profile) is not None})
    for number, plan in enumerate(plans, start=1):
        new = sum(step.new_runs for step in plan.steps)
        print(f"\nDay {number}: {len(plan.steps)} lifts, ski {plan.ski_minutes:.0f} min, dead {plan.dead_minutes:.0f} min, {new} new runs")
        for step in plan.steps:
            bottom = graph.nodes[step.lift.source]
            top = graph.nodes[step.lift.target]
            print(f"  {bottom.name[:24]:24} {bottom.elevation:5.0f} -> {top.elevation:5.0f} m  ski {step.ski_minutes:4.1f}  dead {step.dead_minutes:4.1f}  new {step.new_runs}")
        print(f"  runs covered so far: {len(plan.seen)} of {total_runs}")


if __name__ == "__main__":
    if len(sys.argv) != 7:
        sys.exit('usage: python scripts/plan_trip.py GRAPH_JSON "START" LEVEL ski|snowboard DAYS MINUTES')
    main(*sys.argv[1:])
