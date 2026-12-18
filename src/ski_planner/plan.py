"""Plan a ski day, and a whole trip, that covers new ground.

A day is a chain: ride a lift, ski down to the bottom of ANY lift, ride that
one, and so on. Each step picks the best (lift, way down) by value per minute.
A minute on a run we have not skied yet is worth 1, a minute on a run we
already skied is worth REPEAT_WEIGHT. When choosing the way, a run we already
skied "feels" SEEN_PENALTY times longer, so the plan takes a new run whenever
there is one. A step must bring at least MIN_NEW_MINUTES of new skiing,
otherwise the day simply ends. Lifts are never part of a way between lifts:
every ride is a step of its own.
"""

from dataclasses import dataclass

from ski_planner.cost import edge_cost
from ski_planner.graph import Edge, Graph
from ski_planner.paths import build_outgoing, path_to, shortest_tree
from ski_planner.profile import Profile

REPEAT_WEIGHT = 0.2
SEEN_PENALTY = 3.0
MIN_NEW_MINUTES = 1.0


def run_key(edge: Edge) -> tuple:
    """Identity of a run, independent of its status."""
    return (edge.source, edge.target, edge.type, edge.difficulty)


@dataclass(frozen=True)
class Step:
    lift: Edge
    end: str  # node where this step ends (bottom of the next lift)
    ski_minutes: float  # runs skied (on the way to the lift and on the way down)
    dead_minutes: float  # the lift ride and walks
    new_runs: int  # runs in this step that were not skied before
    new_minutes: float  # skiing time on those new runs

    @property
    def total_minutes(self) -> float:
        return self.ski_minutes + self.dead_minutes


@dataclass(frozen=True)
class DayPlan:
    steps: tuple[Step, ...]
    seen: frozenset  # every run skied so far (this day and the days before)

    @property
    def ski_minutes(self) -> float:
        return sum(step.ski_minutes for step in self.steps)

    @property
    def dead_minutes(self) -> float:
        return sum(step.dead_minutes for step in self.steps)


def plan_day(
    graph: Graph,
    profile: Profile,
    start: str,
    minutes: float,
    seen: frozenset = frozenset(),
    repeat_weight: float = REPEAT_WEIGHT,
    min_new_minutes: float = MIN_NEW_MINUTES,
) -> DayPlan:
    """Greedy day: keep adding the best (lift, way down) that still fits."""
    outgoing = build_outgoing(graph)
    lifts = [e for e in graph.edges if e.type == "lift" and edge_cost(e, profile) is not None]
    lift_bottoms = sorted({lift.source for lift in lifts})
    seen = set(seen)
    current = start
    remaining = minutes
    steps = []

    def feel(edge):
        """Weight used to CHOOSE a way: real minutes, seen runs feel longer, no lifts."""
        if edge.type == "lift":
            return None
        cost = edge_cost(edge, profile)
        if cost is None:
            return None
        if edge.type == "run" and run_key(edge) in seen:
            return cost * SEEN_PENALTY
        return cost

    while True:
        _, came_now = shortest_tree(graph, current, feel, outgoing)
        best = None
        for lift in lifts:
            to_lift = path_to(came_now, current, lift.source)
            if to_lift is None:
                continue
            _, came_down = shortest_tree(graph, lift.target, feel, outgoing)
            for end in lift_bottoms:
                down = path_to(came_down, lift.target, end)
                if down is None:
                    continue
                edges = to_lift + [lift] + down
                total = sum(edge_cost(e, profile) for e in edges)
                if total > remaining:
                    continue
                new_edges = {
                    run_key(e): edge_cost(e, profile)
                    for e in edges
                    if e.type == "run" and run_key(e) not in seen
                }
                new_minutes = sum(new_edges.values())
                if new_minutes < min_new_minutes:
                    continue
                gain = sum(
                    edge_cost(e, profile) * (repeat_weight if run_key(e) in seen else 1.0)
                    for e in edges
                    if e.type == "run"
                )
                score = gain / total
                if best is None or score > best[0]:
                    best = (score, lift, end, edges, total, len(new_edges), new_minutes)
        if best is None:
            break

        _, lift, end, edges, total, new_runs, new_minutes = best
        ski = sum(edge_cost(e, profile) for e in edges if e.type == "run")
        steps.append(Step(lift, end, ski, total - ski, new_runs, new_minutes))
        seen.update(run_key(e) for e in edges if e.type == "run")
        remaining -= total
        current = end

    return DayPlan(tuple(steps), frozenset(seen))


def plan_trip(
    graph: Graph,
    profile: Profile,
    start: str,
    days: int,
    minutes_per_day: float,
    repeat_weight: float = REPEAT_WEIGHT,
    min_new_minutes: float = MIN_NEW_MINUTES,
) -> list[DayPlan]:
    """Several days in a row; each day remembers what the days before skied."""
    seen = frozenset()
    plans = []
    for _ in range(days):
        plan = plan_day(graph, profile, start, minutes_per_day, seen, repeat_weight, min_new_minutes)
        plans.append(plan)
        seen = plan.seen
    return plans
