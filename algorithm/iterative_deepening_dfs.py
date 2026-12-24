from time import monotonic
from typing import Dict, List, Optional, Tuple


def iddfs(adj_list: Dict[int, Dict[int, float]], source: int, destination: int,
          max_depth: Optional[int] = None, *, timeout_seconds: Optional[float] = None
          ) -> Tuple[Optional[List[int]], List[int], Optional[float]]:
    """Find a minimum-hop path with successively deeper DFS passes."""
    # Every vertex except a possible terminal sink must be an adjacency key.
    bound = len(adj_list) - int(destination in adj_list)
    if max_depth is not None:
        bound = min(bound, max_depth)

    deadline = None if timeout_seconds is None else monotonic() + timeout_seconds
    explored = {}
    for limit in range(bound + 1):
        previous_count = len(explored)
        best_depth = {}
        path = []
        stack = [(source, 0)]
        while stack:
            if deadline is not None and monotonic() >= deadline:
                raise TimeoutError("IDDFS exceeded the search time limit")
            node, depth = stack.pop()
            # A shallower arrival leaves more steps to reach the goal.
            if best_depth.get(node, limit + 1) <= depth:
                continue
            best_depth[node] = depth
            explored[node] = depth
            del path[depth:]
            path.append(node)
            if node == destination:
                cost = sum(adj_list[u][v] for u, v in zip(path, path[1:]))
                return path, list(explored), cost

            if depth < limit:
                for neighbor in reversed(adj_list.get(node, {})):
                    # Earlier passes already proved some routes unnecessarily deep.
                    # Equal depths must be revisited when the limit increases.
                    if depth + 1 <= explored.get(neighbor, limit):
                        stack.append((neighbor, depth + 1))

        # No vertex at this minimum depth means no deeper frontier exists.
        if len(explored) == previous_count:
            break

    return None, list(explored), None
