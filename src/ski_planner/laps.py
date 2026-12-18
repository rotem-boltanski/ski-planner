"""Laps: the building block of a ski day.

A lap = ride one lift up, then come back down to the bottom of that same lift.
Skiing time (runs) is what we want; the lift ride and any walking are dead time.
"""

from dataclasses import dataclass

from ski_planner.cost import edge_cost
from ski_planner.graph import Edge, Graph
from ski_planner.profile import Profile
from ski_planner.routing import shortest_path


@dataclass(frozen=True)
class Lap:
    lift: Edge
    ski_minutes: float
    dead_minutes: float
    nodes: tuple[str, ...]  # the way down, from the lift top to the lift bottom

    @property
    def total_minutes(self) -> float:
        return self.ski_minutes + self.dead_minutes

    @property
    def ski_ratio(self) -> float:
        """Share of the lap spent skiing (1.0 = no dead time at all)."""
        return self.ski_minutes / self.total_minutes


def lap_for_lift(graph: Graph, lift: Edge, profile: Profile) -> Lap | None:
    """Best lap for this lift and skier, or None if the lap cannot be done."""
    lift_minutes = edge_cost(lift, profile)
    if lift_minutes is None:
        return None
    result = shortest_path(graph, lift.target, lift.source, profile)
    if result is None:
        return None
    _, nodes = result

    # Cheapest usable edge for every pair of nodes (same choice Dijkstra made).
    cheapest = {}
    for edge in graph.edges:
        cost = edge_cost(edge, profile)
        if cost is None:
            continue
        key = (edge.source, edge.target)
        if key not in cheapest or cost < cheapest[key][0]:
            cheapest[key] = (cost, edge)

    ski_minutes = 0.0
    dead_minutes = lift_minutes
    for a, b in zip(nodes, nodes[1:]):
        cost, edge = cheapest[(a, b)]
        if edge.type == "run":
            ski_minutes += cost
        else:
            dead_minutes += cost  # walks (and any lift on the way) are dead time
    return Lap(lift, ski_minutes, dead_minutes, tuple(nodes))


def all_laps(graph: Graph, profile: Profile) -> list[Lap]:
    """Every possible lap, the ones with the most skiing per minute first."""
    laps = []
    for edge in graph.edges:
        if edge.type == "lift":
            lap = lap_for_lift(graph, edge, profile)
            if lap is not None:
                laps.append(lap)
    return sorted(laps, key=lambda lap: lap.ski_ratio, reverse=True)
