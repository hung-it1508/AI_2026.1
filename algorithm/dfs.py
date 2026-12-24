from typing import Dict, List, Optional, Tuple


def dfs(adj_list: Dict[int, Dict[int, float]], source: int, destination: int
        ) -> Tuple[Optional[List[int]], List[int], Optional[float]]:
    stack = [(source, None)]
    # A node gets its parent on the first pop, preserving depth-first order.
    parent = {}
    while stack:
        node, predecessor = stack.pop()
        if node in parent:
            continue
        parent[node] = predecessor
        if node == destination:
            path = [node]
            while path[-1] != source:
                path.append(parent[path[-1]])
            path.reverse()
            cost = sum(adj_list[u][v] for u, v in zip(path, path[1:]))
            return path, list(parent), cost

        for neighbor in sorted(adj_list.get(node, {}), reverse=True):
            if neighbor not in parent:
                stack.append((neighbor, node))

    return None, list(parent), None
