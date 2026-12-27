"""Plan a ski day, and a whole trip, that covers new ground.

A day is a chain of steps. A step = (maybe some rides to get into position),
ride the lift, ski down to the bottom of ANY lift. Each step is chosen by value
per minute. A minute on a run we have not skied yet is worth 1, a minute on a
run we already skied is worth REPEAT_WEIGHT. When choosing the way, a run we
already skied "feels" SEEN_PENALTY times longer, so the plan takes a new run
whenever there is one. A step must bring at least MIN_NEW_MINUTES of new
skiing (counting the whole step). When no such step is left the day ends, or, with
`keep_skiing`, goes on with runs we know: the ones skied least today come first.
If `home` is given, a step is only allowed when we can still get back home
(by ski, walk or lift) in the time that is left.
If `hours` is given, no lift is taken after its last ride, also not on the way home,
and a lift that is not running yet costs waiting time.
Bad weather (`DayClock.weather`) makes some runs worth less, so the plan looks elsewhere first.
"""

from collections import Counter
from dataclasses import dataclass, replace

from ski_planner.cost import edge_cost
from ski_planner.graph import Edge, Graph
from ski_planner.hours import ALWAYS, Hours, is_ride
from ski_planner.paths import build_outgoing, path_to, shortest_tree
from ski_planner.profile import Profile
from ski_planner.weather import CALM, Conditions

REPEAT_WEIGHT = 0.2
SEEN_PENALTY = 3.0
MIN_NEW_MINUTES = 1.0


def run_key(edge: Edge) -> tuple:
    """Identity of a run, independent of its status."""
    return (edge.source, edge.target, edge.type, edge.difficulty)


@dataclass(frozen=True)
class Step:
    rides: tuple[Edge, ...]  # every lift taken in this step, in order
    end: str  # node where this step ends (bottom of the next lift)
    ski_minutes: float  # runs skied in this step
    dead_minutes: float  # lift rides and walks
    new_runs: int  # runs in this step that were not skied before
    new_minutes: float  # skiing time on those new runs
    edges: tuple[Edge, ...] = ()  # every edge of the step, in order (used by the map)

    @property
    def lift(self) -> Edge:
        """The lift whose way down ends the step (the last ride)."""
        return self.rides[-1]

    @property
    def total_minutes(self) -> float:
        return self.ski_minutes + self.dead_minutes


@dataclass(frozen=True)
class DayPlan:
    steps: tuple[Step, ...]
    seen: frozenset  # every run skied so far (this day and the days before)
    home_minutes: float = 0.0  # time to get back home after the last step

    @property
    def ski_minutes(self) -> float:
        return sum(step.ski_minutes for step in self.steps)

    @property
    def dead_minutes(self) -> float:
        return sum(step.dead_minutes for step in self.steps)


@dataclass(frozen=True)
class DayClock:
    """What the planner needs to know about this day. Times are minutes since midnight."""

    start: float = 0.0
    hours: Hours = ALWAYS
    lunch_at: float = 0.0  # lunch is taken between two steps, once the clock reaches this time
    lunch_minutes: float = 0.0
    weather: Conditions = CALM


def time_after(edges, at: float, hours: Hours, profile: Profile) -> float | None:
    """The time after these edges when we start at `at`, or None if we miss a last ride."""
    for edge in edges:
        if is_ride(edge):
            at = hours.board(edge, at)
            if at is None:
                return None
        at += edge_cost(edge, profile)
    return at


def plan_day(
    graph: Graph,
    profile: Profile,
    start: str,
    minutes: float,
    seen: frozenset = frozenset(),
    repeat_weight: float = REPEAT_WEIGHT,
    min_new_minutes: float = MIN_NEW_MINUTES,
    home: str | None = None,
    clock: DayClock = DayClock(),
    keep_skiing: bool = False,
) -> DayPlan:
    """Greedy day: keep adding the best step that still fits in the time left."""
    outgoing = build_outgoing(graph)
    lifts = [e for e in graph.edges if e.type == "lift" and edge_cost(e, profile) is not None]
    lift_bottoms = sorted({lift.source for lift in lifts})
    seen = set(seen)
    today = Counter()  # how often each run was skied today
    only_new = True
    current = start
    remaining = minutes
    steps = []
    now = clock.start
    lunch_left = clock.lunch_minutes
    hours = clock.hours
    weather = clock.weather

    # Minutes from every node to home: Dijkstra on the reversed graph.
    back = None
    if home is not None:
        reverse = Graph(graph.nodes, [replace(e, source=e.target, target=e.source) for e in graph.edges])
        back, came_back = shortest_tree(reverse, home, lambda e: edge_cost(e, profile))

    def way_home(node):
        """The quickest edges from a node to home, in the order we take them."""
        return [replace(e, source=e.target, target=e.source) for e in reversed(path_to(came_back, home, node))]

    def travel_weight(edge):
        """Weight to CHOOSE the way to a lift: real minutes, seen runs feel longer."""
        cost = edge_cost(edge, profile)
        if cost is None:
            return None
        if edge.type == "run":
            cost /= weather.run_worth(edge, graph, now)
            if run_key(edge) in seen:
                cost *= SEEN_PENALTY * (1 + today[run_key(edge)])
        return cost

    def down_weight(edge):
        """Same, but the way down after a lift never uses another lift."""
        if edge.type == "lift":
            return None
        return travel_weight(edge)

    def value(edge):
        """What a minute on this run is worth."""
        key = run_key(edge)
        worth = repeat_weight / (1 + today[key]) if key in seen else 1.0
        return worth * weather.run_worth(edge, graph, now)

    while True:
        if steps and lunch_left and now >= clock.lunch_at:
            now += lunch_left
            lunch_left = 0
        _, came_now = shortest_tree(graph, current, travel_weight, outgoing)
        best = None
        for lift in lifts:
            to_lift = path_to(came_now, current, lift.source)
            if to_lift is None:
                continue
            _, came_down = shortest_tree(graph, lift.target, down_weight, outgoing)
            for end in lift_bottoms:
                down = path_to(came_down, lift.target, end)
                if down is None:
                    continue
                edges = to_lift + [lift] + down
                total = sum(edge_cost(e, profile) for e in edges)
                if total > remaining:
                    continue
                if back is not None and (end not in back or total + back[end] > remaining):
                    continue  # we could not get home in time
                new_edges = {
                    run_key(e): edge_cost(e, profile)
                    for e in edges
                    if e.type == "run" and run_key(e) not in seen
                }
                new_minutes = sum(new_edges.values())
                if only_new and new_minutes < min_new_minutes:
                    continue
                gain = sum(edge_cost(e, profile) * value(e) for e in edges if e.type == "run")
                gain *= min(weather.ride_worth(e, graph) for e in edges)
                if gain <= 0:
                    continue
                if best is not None and gain / total <= best[0]:
                    continue  # waiting for a lift can only make it worse
                after = time_after(edges, now, hours, profile)
                if after is None:
                    continue  # a lift on the way has already closed
                total = after - now  # now with the time we wait for a lift to open
                if total > remaining:
                    continue
                if back is not None:
                    leave = after + (lunch_left if after >= clock.lunch_at else 0)
                    at_home = time_after(way_home(end), leave, hours, profile)
                    if at_home is None or total + at_home - leave > remaining:
                        continue
                score = gain / total
                if best is None or score > best[0]:
                    best = (score, end, edges, total, len(new_edges), new_minutes)
        if best is None:
            if only_new and keep_skiing:
                only_new = False
                continue
            break
        only_new = True  # from the next place a new run may be close again

        _, end, edges, total, new_runs, new_minutes = best
        ski = sum(edge_cost(e, profile) for e in edges if e.type == "run")
        rides = tuple(e for e in edges if e.type == "lift")
        steps.append(Step(rides, end, ski, total - ski, new_runs, new_minutes, tuple(edges)))
        skied = [run_key(e) for e in edges if e.type == "run"]
        seen.update(skied)
        today.update(skied)
        remaining -= total
        now += total
        current = end

    home_minutes = back.get(current, 0.0) if back is not None else 0.0
    return DayPlan(tuple(steps), frozenset(seen), home_minutes)


def plan_trip(
    graph: Graph,
    profile: Profile,
    start: str,
    days: int,
    minutes_per_day: float,
    repeat_weight: float = REPEAT_WEIGHT,
    min_new_minutes: float = MIN_NEW_MINUTES,
    return_home: bool = True,
    end: str | None = None,
    seen: frozenset = frozenset(),
    clocks: list[DayClock] | None = None,
    keep_skiing: bool = False,
) -> list[DayPlan]:
    """Several days in a row; each day starts at `start` and ends at `end` (default: `start`)."""
    home = end if end is not None else (start if return_home else None)
    seen = frozenset(seen)
    plans = []
    for number in range(days):
        clock = clocks[number] if clocks else DayClock()
        plan = plan_day(graph, profile, start, minutes_per_day, seen, repeat_weight, min_new_minutes, home, clock, keep_skiing)
        plans.append(plan)
        seen = plan.seen
    return plans
