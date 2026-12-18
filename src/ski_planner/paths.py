"""Cheapest path made of EDGES (not just nodes), with a custom weight.

We need edges because two different runs can join the same two nodes.
"""

import heapq
from collections import defaultdict
from itertools import count

from ski_planner.graph import Edge, Graph


def build_outgoing(graph: Graph) -> dict[str, list[Edge]]:
    """node id -> the edges that start there."""
    outgoing = defaultdict(list)
    for edge in graph.edges:
        outgoing[edge.source].append(edge)
    return outgoing


def cheapest_path(graph, start, goal, weight, outgoing=None):
    """Return (total weight, [edges]) or None.

    weight(edge) returns a number, or None when the edge cannot be used.
    """
    if start == goal:
        return 0.0, []
    if outgoing is None:
        outgoing = build_outgoing(graph)

    best = {start: 0.0}
    came_by = {}  # node -> the edge we used to arrive there
    tie = count()  # avoids comparing nodes when two weights are equal
    heap = [(0.0, next(tie), start)]
    while heap:
        total, _, node = heapq.heappop(heap)
        if node == goal:
            break
        if total > best.get(node, float("inf")):
            continue
        for edge in outgoing.get(node, []):
            w = weight(edge)
            if w is None:
                continue
            new_total = total + w
            if new_total < best.get(edge.target, float("inf")):
                best[edge.target] = new_total
                came_by[edge.target] = edge
                heapq.heappush(heap, (new_total, next(tie), edge.target))

    if goal not in came_by:
        return None
    path = []
    node = goal
    while node != start:
        edge = came_by[node]
        path.append(edge)
        node = edge.source
    path.reverse()
    return best[goal], path
