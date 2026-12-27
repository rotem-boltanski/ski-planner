"""Cheapest paths made of EDGES (not just nodes), with a custom weight.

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


def shortest_tree(graph, start, weight, outgoing=None):
    """Dijkstra from start to every node.

    weight(edge) returns a number, or None when the edge cannot be used.
    Returns (best weight per node, edge used to arrive at each node).
    """
    if outgoing is None:
        outgoing = build_outgoing(graph)
    best = {start: 0.0}
    came_by = {}
    tie = count()  # avoids comparing nodes when two weights are equal
    heap = [(0.0, next(tie), start)]
    while heap:
        total, _, node = heapq.heappop(heap)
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
    return best, came_by


def path_to(came_by, start, goal):
    """The edges from start to goal using a tree from shortest_tree, or None."""
    if start == goal:
        return []
    if goal not in came_by:
        return None
    path = []
    node = goal
    while node != start:
        edge = came_by[node]
        path.append(edge)
        node = edge.source
    path.reverse()
    return path


def cheapest_path(graph, start, goal, weight, outgoing=None):
    """Return (total weight, [edges]) or None."""
    best, came_by = shortest_tree(graph, start, weight, outgoing)
    path = path_to(came_by, start, goal)
    if path is None:
        return None
    return best[goal], path
