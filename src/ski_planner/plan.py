"""Plan a ski day, and a whole trip, that covers new ground.

Each step picks the lift with the most value per minute. A minute on a run we
have not skied yet is worth 1, a minute on a run we already skied is worth
REPEAT_WEIGHT. When choosing the way down, a run we already skied "feels"
SEEN_PENALTY times longer, so the plan takes a new run whenever there is one.
"""

from dataclasses import dataclass

from ski_planner.cost import edge_cost
from ski_planner.graph import Edge, Graph
from ski_planner.paths import build_outgoing, cheapest_path
from ski_planner.profile import Profile

REPEAT_WEIGHT = 0.2
SEEN_PENALTY = 3.0


def run_key(edge: Edge) -> tuple:
    """Identity of a run, independent of its status."""
    return (edge.source, edge.target, edge.type, edge.difficulty)


@dataclass(frozen=True)
class Step:
    lift: Edge
    ski_minutes: float  # runs skied (on the way to the lift and on the way down)
    dead_minutes: float  # the lift ride and walks
    new_runs: int  # runs in this step that were not skied before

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
) -> DayPlan:
    """Greedy day: keep adding the best lift (with its way down) that still fits."""
    outgoing = build_outgoing(graph)
    lifts = [e for e in graph.edges if e.type == "lift" and edge_cost(e, profile) is not None]
    seen = set(seen)
    current = start
    remaining = minutes
    steps = []

    def feel(edge):
        """Weight used to CHOOSE a way: real minutes, but seen runs feel longer."""
        cost = edge_cost(edge, profile)
        if cost is None:
            return None
        if edge.type == "run" and run_key(edge) in seen:
            return cost * SEEN_PENALTY
        return cost

    while True:
        best = None
        for lift in lifts:
            to_lift = cheapest_path(graph, current, lift.source, feel, outgoing)
            if to_lift is None:
                continue
            down = cheapest_path(graph, lift.target, lift.source, feel, outgoing)
            if down is None:
                continue
            edges = to_lift[1] + [lift] + down[1]
            total = sum(edge_cost(e, profile) for e in edges)
            if total > remaining:
                continue
            gain = sum(
                edge_cost(e, profile) * (repeat_weight if run_key(e) in seen else 1.0)
                for e in edges
                if e.type == "run"
            )
            if gain <= 0:
                continue
            score = gain / total
            if best is None or score > best[0]:
                best = (score, lift, edges, total)
        if best is None:
            break

        _, lift, edges, total = best
        ski = sum(edge_cost(e, profile) for e in edges if e.type == "run")
        new_runs = len({run_key(e) for e in edges if e.type == "run" and run_key(e) not in seen})
        steps.append(Step(lift, ski, total - ski, new_runs))
        seen.update(run_key(e) for e in edges if e.type == "run")
        remaining -= total
        current = lift.source

    return DayPlan(tuple(steps), frozenset(seen))


def plan_trip(
    graph: Graph,
    profile: Profile,
    start: str,
    days: int,
    minutes_per_day: float,
    repeat_weight: float = REPEAT_WEIGHT,
) -> list[DayPlan]:
    """Several days in a row; each day remembers what the days before skied."""
    seen = frozenset()
    plans = []
    for _ in range(days):
        plan = plan_day(graph, profile, start, minutes_per_day, seen, repeat_weight)
        plans.append(plan)
        seen = plan.seen
    return plans
