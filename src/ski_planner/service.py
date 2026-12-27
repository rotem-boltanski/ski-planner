"""Plan a trip for one ski area and return plain data (ready to become JSON).

The web layer (api.py) only calls these functions and turns errors into HTTP codes.
"""

import re
from dataclasses import replace
from datetime import date, timedelta
from functools import lru_cache

from ski_planner.cost import edge_cost
from ski_planner.graph import Graph, Node, load_graph
from ski_planner.hours import CABINS, hours_for, is_ride
from ski_planner.names import readable
from ski_planner.paths import shortest_tree
from ski_planner.plan import DayClock, plan_trip, run_key
from ski_planner.profile import Discipline, Profile
from ski_planner.shapes import relief_for, shape_of
from ski_planner.status import PLANNING_NOTE, edge_for_day
from ski_planner.weather import CALM, DayWeather, weather_for

# area name -> graph file (built by scripts/build_area_graph.py). Relative to the project folder.
AREAS = {
    "avoriaz": "data/avoriaz_graph.json",
    "bansko": "data/bansko_graph.json",
}

# Where most people stay; used as the default start (else: the station that reaches the most of the resort).
DEFAULT_STARTS = {"avoriaz": "Plateau", "bansko": "Bansko-Chalin"}

TIME_PATTERN = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
# node ids look like n_6.7784_46.1872 (longitude, latitude)
POSITION_PATTERN = re.compile(r"^n_(-?\d+(?:\.\d+)?)_(-?\d+(?:\.\d+)?)$")


class UnknownAreaError(ValueError):
    """The area name is not in AREAS."""


class GraphNotBuiltError(RuntimeError):
    """The area is known but its graph file has not been built yet."""


@lru_cache(maxsize=8)
def _load_graph(path: str) -> Graph:
    graph = load_graph(path)
    return Graph({i: replace(n, name=readable(n.name)) for i, n in graph.nodes.items()}, graph.edges)


def _graph_of(area: str) -> Graph:
    if area not in AREAS:
        raise UnknownAreaError(f"unknown area '{area}'; choose one of {sorted(AREAS)}")
    try:
        return _load_graph(AREAS[area])
    except FileNotFoundError:
        raise GraphNotBuiltError(f"the graph for '{area}' has not been built yet") from None


def rides_down(edges) -> list:
    """The same cabin lifts in the other direction. Chairs and drag lifts are not counted on for that.

    They are "walk" edges (dead time, not a new lift to ski from) that keep their lift type and status.
    """
    return [replace(e, source=e.target, target=e.source, type="walk")
            for e in edges if e.type == "lift" and e.lift_type in CABINS]


def _lift_bottoms(graph: Graph) -> list[Node]:
    ids = {e.source for e in graph.edges if e.type == "lift"}
    return sorted((graph.nodes[i] for i in ids), key=lambda n: (n.name, n.elevation))


def _reach(pairs, start_id: str) -> set[str]:
    """The nodes that can be reached from here, for (from, to) pairs. Ignores status and difficulty."""
    outgoing = {}
    for source, target in pairs:
        outgoing.setdefault(source, []).append(target)
    seen = {start_id}
    stack = [start_id]
    while stack:
        for target in outgoing.get(stack.pop(), []):
            if target not in seen:
                seen.add(target)
                stack.append(target)
    return seen


def _default_start(area: str, graph: Graph, bottoms: list[Node]) -> Node:
    """The configured hotel area if there is one, else the station that reaches the most of the resort."""
    text = DEFAULT_STARTS.get(area, "").lower()
    matching = [n for n in bottoms if text and text in n.name.lower()]
    if matching:
        return min(matching, key=lambda n: n.elevation)
    there = [(e.source, e.target) for e in graph.edges]
    back = [(target, source) for source, target in there]

    def usefulness(node):
        reached = _reach(there, node.id)
        return len(reached & _reach(back, node.id)), len(reached), -node.elevation  # a day must also end here

    return max(bottoms, key=usefulness)


def starts_for(area: str) -> dict:
    """The lift stations a day can start or end at, and the default one."""
    graph = _graph_of(area)
    bottoms = _lift_bottoms(graph)
    if not bottoms:
        raise ValueError(f"'{area}' has no lifts")
    default = _default_start(area, graph, bottoms)
    return {
        "default_id": default.id,
        "starts": [{"id": n.id, "name": n.name, "elevation_m": round(n.elevation)} for n in bottoms],
    }


def _minutes_of(clock: str) -> int:
    if not TIME_PATTERN.match(clock):
        raise ValueError("a time must look like 09:00")
    hours, minutes = clock.split(":")
    return int(hours) * 60 + int(minutes)


def _clock(minutes: float) -> str:
    total = int(round(minutes))
    return f"{(total // 60) % 24:02d}:{total % 60:02d}"


def _first_day(text: str | None) -> date | None:
    if text is None:
        return None
    try:
        day = date.fromisoformat(text)
    except ValueError:
        raise ValueError("the date must look like 2027-02-27") from None
    if day < date.today():
        raise ValueError("the date is in the past")
    return day


def _lift_info(graph: Graph, lift) -> dict:
    bottom = graph.nodes[lift.source]
    top = graph.nodes[lift.target]
    return {
        "name": bottom.name,
        "from_m": round(bottom.elevation),
        "to_m": round(top.elevation),
        "minutes": round(lift.minutes, 1),
    }


def _ride_name(graph: Graph, edge, area: str) -> str:
    """The name of a lift: its own if we know it, else the name of its bottom station."""
    bottom = edge.source if edge.type == "lift" else edge.target
    return shape_of(edge, AREAS[area]).get("name") or graph.nodes[bottom].name


def _hours_info(graph: Graph, plan, hours, area: str) -> dict | None:
    """Where the lift hours of this day come from, or None if we do not know any."""
    if hours.source is None:
        return None
    used = {_ride_name(graph, e, area) for step in plan.steps for e in step.edges if is_ride(e)}
    return {**hours.source, "guessed": sorted(used & set(hours.guessed))}


def _position(node_id: str):
    match = POSITION_PATTERN.match(node_id)
    if match is None:
        return None
    return [float(match.group(1)), float(match.group(2))]


def _node_info(node: Node) -> dict:
    return {
        "id": node.id,
        "name": node.name,
        "elevation_m": round(node.elevation),
        "position": _position(node.id),
    }


@lru_cache(maxsize=8)
def _middle_and_heights(path: str):
    """Where to ask for the weather: the middle of the lifts, at their lowest, middle and highest station."""
    graph = _load_graph(path)
    stations = [graph.nodes[i] for i in {i for e in graph.edges if e.type == "lift" for i in (e.source, e.target)}]
    places = [p for p in (_position(n.id) for n in stations) if p is not None]
    if not places:
        return None, ()
    low, high = min(n.elevation for n in stations), max(n.elevation for n in stations)
    middle = tuple(round(sum(p[i] for p in places) / len(places), 3) for i in (0, 1))
    return middle, (low, (low + high) / 2, high)


def weather_of(area: str, days: list[date | None]) -> list[DayWeather | None]:
    """The weather of these days in the area (None where we cannot know what to ask for)."""
    _graph_of(area)  # raises the usual errors for a wrong area
    return weather_for(*_middle_and_heights(AREAS[area]), days)


def _segments(edges, area: str) -> list[dict]:
    """Lines for drawing the map: with the real shape and name ("path", "name") where we know them."""
    result = []
    for edge in edges:
        start, end = _position(edge.source), _position(edge.target)
        if start is None or end is None:
            continue
        result.append({"type": edge.type, "difficulty": edge.difficulty, "from": start, "to": end,
                       **shape_of(edge, AREAS[area])})
    return result


def map_for(area: str) -> dict:
    """All lifts and runs of the area as line segments, and the heights (the map background)."""
    graph = _graph_of(area)
    nodes = []
    for node in graph.nodes.values():
        position = _position(node.id)
        if position is None:
            continue
        name = "" if node.name == node.id else node.name
        nodes.append({"p": position, "e": round(node.elevation), "n": name})
    return {
        "area": area,
        "segments": _segments((e for e in graph.edges if e.type in ("lift", "run")), area),
        "nodes": nodes,
        "relief": relief_for(area),
    }


def _compute_plan(
    area, level, discipline, days, minutes_per_day, live, start_id, end_id, date_text, start_time,
    lunch_minutes, lunch_time, seen=frozenset(), weather=(),
):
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
        raise ValueError("a ski day must be between 1 and 10 hours")
    first_day = _first_day(date_text)
    start_minutes = _minutes_of(start_time)
    lunch_start = _minutes_of(lunch_time)
    if not 0 <= lunch_minutes <= 180:
        raise ValueError("lunch must be between 0 and 180 minutes")
    ski_budget = minutes_per_day - lunch_minutes  # minutes left for lifts, runs and walks
    if ski_budget < 60:
        raise ValueError("the day is too short for this lunch break")

    base = _graph_of(area)
    if live:
        graph = base
    else:  # never change the cached graph: build a new one with the assumed statuses
        today = date.today()
        graph = Graph(base.nodes, [edge_for_day(e, date.max, today) for e in base.edges])

    graph = Graph(graph.nodes, [*graph.edges, *rides_down(graph.edges)])

    bottoms = _lift_bottoms(graph)
    if not bottoms:
        raise ValueError(f"'{area}' has no lifts")
    by_id = {n.id: n for n in bottoms}
    if start_id is None:
        start = _default_start(area, graph, bottoms)
    elif start_id in by_id:
        start = by_id[start_id]
    else:
        raise ValueError("unknown start station")
    if end_id is None:
        end = start
    elif end_id in by_id:
        end = by_id[end_id]
    else:
        raise ValueError("unknown end station")

    profile = Profile(discipline_value, level)

    # Skiing time we can reach from the start at all (lifts, runs and walks).
    reachable, _ = shortest_tree(graph, start.id, lambda e: edge_cost(e, profile))
    run_minutes = {
        run_key(e): edge_cost(e, profile)
        for e in graph.edges
        if e.type == "run" and edge_cost(e, profile) is not None and e.source in reachable
    }
    total = sum(run_minutes.values())

    # the history holds texts, the planner compares keys
    seen = frozenset(run_key(e) for e in graph.edges if e.type == "run" and _key_text(run_key(e)) in seen)
    skied = set(seen)  # grows with every step, to count what is new
    dates = [first_day + timedelta(days=n) if first_day else None for n in range(days)]
    hours = [hours_for(AREAS[area], graph.edges, lambda e: _ride_name(graph, e, area), day) for day in dates]
    weather = weather or (None,) * days
    clocks = [DayClock(start_minutes, h, lunch_start, lunch_minutes, w.conditions if w else CALM)
              for h, w in zip(hours, weather)]
    plans = plan_trip(graph, profile, start.id, days, ski_budget, end=end.id, seen=seen, clocks=clocks, keep_skiing=True)
    result_days = []
    for number, plan in enumerate(plans, start=1):
        covered = sum(run_minutes[k] for k in plan.seen if k in run_minutes)
        clock = start_minutes  # minutes since midnight, moves forward step by step
        steps = []
        lunch = None
        for step in plan.steps:
            new_pieces = [e for e in step.edges if e.type == "run" and run_key(e) not in skied]
            skied.update(run_key(e) for e in new_pieces)
            # lunch goes between two steps, once the clock has reached lunch time
            if lunch is None and lunch_minutes and steps and clock >= lunch_start:
                lunch = {
                    "at": _clock(clock),
                    "minutes": lunch_minutes,
                    "after_step": len(steps) - 1,
                    "place": steps[-1]["ends_at"]["name"],
                }
                clock += lunch_minutes
            steps.append(
                {
                    "at": _clock(clock),
                    "rides": [_lift_info(graph, ride) for ride in step.rides],
                    "ends_at": {
                        "name": graph.nodes[step.end].name,
                        "elevation_m": round(graph.nodes[step.end].elevation),
                    },
                    "ski_minutes": round(step.ski_minutes, 1),
                    "dead_minutes": round(step.dead_minutes, 1),
                    "new_runs": len({shape_of(e, AREAS[area]).get("name") or run_key(e) for e in new_pieces}),
                    "segments": _segments(step.edges, area),
                }
            )
            clock += step.total_minutes
        result_days.append(
            {
                "day": number,
                "date": (first_day + timedelta(days=number - 1)).isoformat() if first_day else None,
                "starts_at": _clock(start_minutes),
                "back_at": _clock(clock + plan.home_minutes),
                "ski_minutes": round(plan.ski_minutes, 1),
                "dead_minutes": round(plan.dead_minutes, 1),
                "new_ski_minutes": round(sum(s.new_minutes for s in plan.steps), 1),
                "home_minutes": round(plan.home_minutes, 1),
                "covered_percent": round(100 * covered / total) if total else 0,
                "steps": steps,
                "lunch": lunch,
                "run_keys": _run_keys(plan),
                "hours": _hours_info(graph, plan, hours[number - 1], area),
                "weather": weather[number - 1].as_dict() if weather[number - 1] else None,
            }
        )

    return {
        "area": area,
        "mode": "live" if live else "planning",
        "note": None if live else PLANNING_NOTE,
        "start": _node_info(start),
        "end": _node_info(end),
        "reachable_ski_minutes": round(total),
        "days": result_days,
    }


def _key_text(key: tuple) -> str:
    """A run key as text, so it survives JSON and fits into the history database."""
    source, target, _, difficulty = key
    return f"{source}->{target}:{difficulty}"


def _run_keys(plan) -> list[str]:
    """The runs skied on this day, in order, without repeats (to save into the history)."""
    keys = []
    for step in plan.steps:
        for edge in step.edges:
            text = _key_text(run_key(edge))
            if edge.type == "run" and text not in keys:
                keys.append(text)
    return keys


@lru_cache(maxsize=32)
def _cached(
    area, path, level, discipline, days, minutes_per_day, start_id, end_id, date_text, start_time,
    lunch_minutes, lunch_time, seen, weather,
):
    return _compute_plan(
        area, level, discipline, days, minutes_per_day, False, start_id, end_id, date_text, start_time,
        lunch_minutes, lunch_time, seen, weather,
    )


def plan_for(
    area: str,
    level: int = 3,
    discipline: str = "ski",
    days: int = 3,
    minutes_per_day: int = 360,
    live: bool = False,
    start_id: str | None = None,
    end_id: str | None = None,
    date_text: str | None = None,
    start_time: str = "09:00",
    end_time: str | None = None,
    lunch_minutes: int = 0,
    lunch_time: str = "12:30",
    seen: frozenset = frozenset(),
) -> dict:
    """Plan `days` ski days in `area` that cover as many different runs as possible.

    Each day starts at `start_id` at `start_time` and ends at `end_id` (default: the start).
    If `end_time` is given the day lasts from start_time to end_time, and
    `minutes_per_day` is ignored. `date_text` ("2027-02-27") is the first day.
    `lunch_minutes` (0 = none) is taken out of the day and placed once the clock
    reaches `lunch_time`.

    live=False: planning mode, every lift and run is assumed open (a normal day).
                Answers are remembered, because planning is slow. The cache key holds
                the graph file path, so another file means a new answer.
    live=True:  only edges known to be open today are used (unknown stays refused).
                Never remembered, because live status changes.
    """
    if end_time is not None:
        minutes_per_day = _minutes_of(end_time) - _minutes_of(start_time)
        if minutes_per_day <= 0:
            raise ValueError("the end time must be after the start time")
    first_day = _first_day(date_text)
    dates = [first_day + timedelta(days=n) if first_day else None for n in range(min(max(days, 0), 14))]
    weather = tuple(weather_of(area, dates))
    if live:
        return _compute_plan(
            area, level, discipline, days, minutes_per_day, True, start_id, end_id, date_text, start_time,
            lunch_minutes, lunch_time, seen, weather,
        )
    return _cached(
        area, AREAS.get(area), level, discipline, days, minutes_per_day, start_id, end_id, date_text, start_time,
        lunch_minutes, lunch_time, seen, weather,
    )
