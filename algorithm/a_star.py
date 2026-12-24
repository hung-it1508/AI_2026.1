"""A* for non-negative edge costs, with an optional lower bound in the same units."""

import heapq
from math import inf
from typing import Callable, Dict, List, Optional, Tuple


def astar(adj_list: Dict[int, Dict[int, float]], source: int, destination: int,
          num_iterations: int = 10000, *, heuristic: Optional[Callable[[int], float]] = None
          ) -> Tuple[Optional[List[int]], List[int], Optional[float]]:
    # A graph without geographic information has a safe lower bound of zero.
    estimate = heuristic if heuristic is not None else lambda node: 0.0
    queue = [(estimate(source), source, 0.0)]
    best = {source: 0.0}
    parent = {}
    explored = []

    while queue and len(explored) < num_iterations:
        _, node, cost = heapq.heappop(queue)
        if cost > best[node]:
            continue
        explored.append(node)
        if node == destination:
            path = [node]
            while path[-1] != source:
                path.append(parent[path[-1]])
            return path[::-1], explored, cost

        for neighbor, weight in adj_list.get(node, {}).items():
            candidate = cost + weight
            if candidate < best.get(neighbor, inf):
                best[neighbor] = candidate
                parent[neighbor] = node
                heapq.heappush(queue, (candidate + estimate(neighbor), neighbor, candidate))

    return None, explored, None
