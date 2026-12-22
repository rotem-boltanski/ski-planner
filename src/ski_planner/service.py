"""Plan a trip for one ski area and return plain data (ready to become JSON).

The web layer (api.py) only calls plan_for() and turns errors into HTTP codes.
"""

from datetime import date
from functools import lru_cache

from ski_planner.cost import edge_cost
from ski_planner.graph import Graph, load_graph
from ski_planner.paths import shortest_tree
from ski_planner.plan import plan_trip, run_key
from ski_planner.profile import Discipline, Profile
from ski_planner.status import PLANNING_NOTE, edge_for_day

# area name -> graph file (built by scripts/build_area_graph.py). Relative to the project folder.
AREAS = {
    "avoriaz": "data/avoriaz_graph.json",
    "bansko": "data/bansko_graph.json",
}


class UnknownAreaError(ValueError):
    """The area name is not in AREAS."""


class GraphNotBuiltError(RuntimeError):
    """The area is known but its graph file has not been built yet."""


@lru_cache(maxsize=8)
def _load_graph(path: str) -> Graph:
    return load_graph(path)


def _lift_info(graph: Graph, lift) -> dict:
    bottom = graph.nodes[lift.source]
    top = graph.nodes[lift.target]
    return {
        "name": bottom.name,
        "from_m": round(bottom.elevation),
        "to_m": round(top.elevation),
        "minutes": round(lift.minutes, 1),
    }


def plan_for(
    area: str,
    level: int = 3,
    discipline: str = "ski",
    days: int = 3,
    minutes_per_day: int = 360,
    live: bool = False,
) -> dict:
    """Plan `days` ski days in `area` that cover as many different runs as possible.

    live=False: planning mode, every lift and run is assumed open (a normal day).
    live=True:  only edges known to be open today are used (unknown stays refused).
    """
    if area not in AREAS:
        raise UnknownAreaError(f"unknown area '{area}'; choose one of {sorted(AREAS)}")
    if not 1 <= level <= 5:
        raise ValueError("level must be between 1 and 5")
    try:
        discipline_value = Discipline(discipline)
    except ValueError:
        raise ValueError("discipline must be 'ski' or 'snowboard'") from None
    if not 1 <= days <= 14:
        raise ValueError("days must be between 1 and 14")
    if not 60 <= minutes_per_day <= 600:
        raise ValueError("minutes_per_day must be between 60 and 600")

    try:
        base = _load_graph(AREAS[area])
    except FileNotFoundError:
        raise GraphNotBuiltError(f"the graph for '{area}' has not been built yet") from None

    if live:
        graph = base
    else:  # never change the cached graph: build a new one with the assumed statuses
        today = date.today()
        graph = Graph(base.nodes, [edge_for_day(e, date.max, today) for e in base.edges])

    profile = Profile(discipline_value, level)
    lift_bottoms = [graph.nodes[e.source] for e in graph.edges if e.type == "lift"]
    if not lift_bottoms:
        raise ValueError(f"'{area}' has no lifts")
    start = min(lift_bottoms, key=lambda node: node.elevation)  # the valley station

    # Skiing time we can reach from the start at all (lifts, runs and walks).
    reachable, _ = shortest_tree(graph, start.id, lambda e: edge_cost(e, profile))
    run_minutes = {
        run_key(e): edge_cost(e, profile)
        for e in graph.edges
        if e.type == "run" and edge_cost(e, profile) is not None and e.source in reachable
    }
    total = sum(run_minutes.values())

    plans = plan_trip(graph, profile, start.id, days, minutes_per_day)
    result_days = []
    for number, plan in enumerate(plans, start=1):
        covered = sum(run_minutes[k] for k in plan.seen if k in run_minutes)
        result_days.append(
            {
                "day": number,
                "ski_minutes": round(plan.ski_minutes, 1),
                "dead_minutes": round(plan.dead_minutes, 1),
                "new_ski_minutes": round(sum(s.new_minutes for s in plan.steps), 1),
                "covered_percent": round(100 * covered / total) if total else 0,
                "steps": [
                    {
                        "rides": [_lift_info(graph, ride) for ride in step.rides],
                        "ends_at": {
                            "name": graph.nodes[step.end].name,
                            "elevation_m": round(graph.nodes[step.end].elevation),
                        },
                        "ski_minutes": round(step.ski_minutes, 1),
                        "dead_minutes": round(step.dead_minutes, 1),
                        "new_runs": step.new_runs,
                    }
                    for step in plan.steps
                ],
            }
        )

    return {
        "area": area,
        "mode": "live" if live else "planning",
        "note": None if live else PLANNING_NOTE,
        "start": {"name": start.name, "elevation_m": round(start.elevation)},
        "reachable_ski_minutes": round(total),
        "days": result_days,
    }
