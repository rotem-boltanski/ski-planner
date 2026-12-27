"""Show which hours every lift of an area gets, to compare with the official timetable.

    python scripts/check_hours.py [area] [YYYY-MM-DD]
"""

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from ski_planner import service  # noqa: E402
from ski_planner.hours import hours_for, ride_key  # noqa: E402

area = sys.argv[1] if len(sys.argv) > 1 else "avoriaz"
day = date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else date.today()
graph = service._graph_of(area)
lifts = [e for e in graph.edges if e.type == "lift"]


def name_of(edge):
    return service._ride_name(graph, edge, area)


hours = hours_for(service.AREAS[area], lifts, name_of, day)
if hours.source is None:
    sys.exit(f"there is no timetable for {area}")
print(f"{hours.source['source']}, {day}")
for name, edge in sorted(((name_of(e), e) for e in lifts), key=lambda x: x[0]):
    first, last = hours.rides[ride_key(edge)]
    note = "  <- not in the timetable, careful guess" if name in hours.guessed else ""
    print(f"{service._clock(first)}-{service._clock(last)}  {name} ({edge.lift_type}){note}")
print(f"{len(lifts)} lifts, {len(hours.guessed)} names not in the timetable")
