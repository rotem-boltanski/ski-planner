"""Shortest routes on a ski resort graph (Dijkstra)."""

import heapq

from ski_planner.cost import edge_cost
from ski_planner.graph import Edge, Graph
from ski_planner.profile import Profile


def build_outgoing(graph: Graph) -> dict[str, list[Edge]]:
    """Map every node id to the list of edges that start at that node."""
    outgoing: dict[str, list[Edge]] = {node_id: [] for node_id in graph.nodes}
    for edge in graph.edges:
        outgoing[edge.source].append(edge)
    return outgoing


def shortest_path(
    graph: Graph,
    start: str,
    goal: str,
    profile: Profile | None = None,
) -> tuple[float, list[str]] | None:
    """Return (total_minutes, [node ids from start to goal]) or None if there is no route.

    Only edges whose status is "open" may be used. "closed" and "unknown" edges
    are ignored (we never assume an unknown edge is safe).

    If a `profile` is given, the time of every edge is calculated for that skier
    (see edge_cost), and edges the skier may not use are ignored.
    Without a profile, the plain `minutes` of each edge are used.

    Raises ValueError if `start` or `goal` is not a node of the graph.
    """
    if start not in graph.nodes or goal not in graph.nodes:
        raise ValueError("unknown node")

    if start == goal:
        return 0, [start]

    outgoing = build_outgoing(graph)

    dist = {start: 0}      # shortest time found so far, per node
    prev = {}              # node -> the node we came from
    heap = [(0, start)]    # (time, node): the nodes we still need to handle
    done = set()           # nodes we already handled

    while heap:
        time, node = heapq.heappop(heap)

        if node in done:
            continue
        done.add(node)

        for edge in outgoing[node]:
            if profile is None:
                if edge.status != "open":
                    continue
                cost = edge.minutes
            else:
                cost = edge_cost(edge, profile)
                if cost is None:
                    continue

            new_time = time + cost
            if edge.target not in dist or new_time < dist[edge.target]:
                dist[edge.target] = new_time
                prev[edge.target] = node
                heapq.heappush(heap, (new_time, edge.target))

    if goal not in dist:
        return None

    path = [goal]
    while path[-1] != start:
        path.append(prev[path[-1]])

    path.reverse()
    return dist[goal], path
