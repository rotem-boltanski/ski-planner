"""Show the best laps (lift up, ski back down) of an area for one skier.

Usage (from the project folder):
    PYTHONPATH=src python scripts/show_laps.py data/avoriaz_graph.json 3 ski
"""

import sys
from datetime import date

from ski_planner.graph import load_graph
from ski_planner.laps import all_laps
from ski_planner.profile import Discipline, Profile
from ski_planner.status import edge_for_day


def main(path, level, discipline):
    graph = load_graph(path)
    today = date.today()
    # Laps on a planning day: everything assumed open.
    graph.edges = [edge_for_day(e, date.max, today) for e in graph.edges]
    profile = Profile(Discipline(discipline), int(level))
    laps = all_laps(graph, profile)
    print(f"{len(laps)} laps found; best 10 by skiing share:")
    for lap in laps[:10]:
        bottom = graph.nodes[lap.lift.source]
        top = graph.nodes[lap.lift.target]
        print(
            f"  {bottom.name[:22]:22} {bottom.elevation:5.0f} -> {top.elevation:5.0f} m  "
            f"ski {lap.ski_minutes:5.1f} + dead {lap.dead_minutes:5.1f} min "
            f"({lap.ski_ratio:4.0%} skiing)"
        )


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit("usage: python scripts/show_laps.py GRAPH_JSON LEVEL ski|snowboard")
    main(*sys.argv[1:])
