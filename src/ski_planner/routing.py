"""Shortest routes on a ski resort graph (Dijkstra)."""

import heapq

from ski_planner.graph import Graph


def shortest_path(graph: Graph, start: str, goal: str) -> tuple[float, list[str]] | None:
    """Return (total_minutes, [node ids from start to goal]) or None if there is no route.

    Only edges whose status is "open" may be used. "closed" and "unknown" edges
    are ignored (we never assume an unknown edge is safe).

    Raises ValueError if `start` or `goal` is not a node of the graph.
    """
    if start not in graph.nodes or goal not in graph.nodes:
        raise ValueError("unknown node")

    if start == goal:
        return 0, [start]

    dist = {start: 0}      # shortest time found so far, per node
    prev = {}              # node -> the node we came from
    heap = [(0, start)]    # (time, node): the nodes we still need to handle
    done = set()           # nodes we already handled

    while heap:
        time, node = heapq.heappop(heap)

        if node in done:
            continue
        done.add(node)

        for edge in graph.edges:
            if edge.source != node:
                continue
            if edge.status != "open":
                continue
            new_time = time + edge.minutes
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
