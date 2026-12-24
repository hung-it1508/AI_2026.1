"""Two-front searches on directed graphs with strictly positive travel times.

Build the reverse graph from the final costs for this request, so restrictions
and delays apply identically in both searches. The second return value records
selections from both directions. Flask counts distinct vertices for display.
"""
from heapq import heappop, heappush
from math import inf


def _reverse(graph):
    rev = {u: {} for u in graph}
    for u, neighbors in graph.items():
        for v, weight in neighbors.items():
            rev.setdefault(v, {})[u] = weight
    return rev


def _join(parents, meet, explored, graph):
    if meet is None:
        return None, explored, None
    path = [meet]
    while path[-1] in parents[0]:
        path.append(parents[0][path[-1]])
    path.reverse()
    while path[-1] in parents[1]:
        path.append(parents[1][path[-1]])
    return path, explored, sum(graph[u][v] for u, v in zip(path, path[1:]))


def bidirectional_dijkstra(graph, start, target):
    """Haeupler et al., SOSA 2025, Algorithm 2. Alternate ONE arc per side.

    Each suspended generator keeps its partially scanned vertex. A tentative
    join at a vertex is stored instead of a middle arc. Parent labels can only
    improve. Stop using the two current settled radii and the best known cost.
    """
    if start == target:
        return [start], [start], 0.0
    dist = [{start: 0.0}, {target: 0.0}]
    parents = [{}, {}]
    active = [0.0, 0.0]
    explored = []
    upper, meet = inf, None

    def scan(side, edges, source):
        nonlocal upper, meet
        heap = [(0.0, source)]
        here, other = dist[side], dist[1 - side]
        while heap:
            cost, u = heappop(heap)
            if cost != here[u]:
                continue
            active[side] = cost
            if active[0] + active[1] >= upper:
                return
            explored.append(u)
            for v, w in edges.get(u, {}).items():
                alt = cost + w
                if alt < here.get(v, inf):
                    here[v] = alt
                    parents[side][v] = u
                    heappush(heap, (alt, v))
                    total = alt + other.get(v, inf)
                    if total < upper:
                        upper, meet = total, v
                yield

    front, back = scan(0, graph, start), scan(1, _reverse(graph), target)
    try:
        while True:
            next(front)
            next(back)
    except StopIteration:
        pass
    finally:
        front.close()
        back.close()
    return _join(parents, meet, explored, graph)


def bae_star(graph, start, target, *, heuristic):
    """Exact BAE* uses the same priority and bound as WBAE* with W = λ = 1."""
    return wbae_star(graph, start, target, heuristic=heuristic, weight=1.0)


WBAE_WEIGHT = 1.10


def wbae_star(graph, start, target, *, heuristic, weight=WBAE_WEIGHT):
    """Shperberg et al., AAAI 2026, equations 3-4, alternating directions.

    Requires consistent h in both directions. Use W=lambda=1 for BAE*.
    The original cost is never multiplied by the heuristic weight.
    """
    if not 1 <= weight < inf:
        raise ValueError('Expected a finite weight >= 1')
    if start == target:
        return [start], [start], 0.0
    graphs = [graph, _reverse(graph)]
    dist = [{start: 0.0}, {target: 0.0}]
    parents = [{}, {}]
    closed = [set(), set()]
    explored = []
    upper, meet = inf, None

    def key(side, v, cost):
        # hF(v) underestimates d(v,t), hB(v) underestimates d(s,v).
        hf, hb = heuristic(v, target), heuristic(start, v)
        h, opposite = (hb, hf) if side else (hf, hb)
        return cost + weight * h + (cost - opposite)  # λ = 1

    queues = [[(key(0, start, 0), start, 0.0)], [(key(1, target, 0), target, 0.0)]]
    side = 0
    while True:
        # Discard obsolete keys before testing the two frontier minima.
        for i, heap in enumerate(queues):
            while heap and (heap[0][1] in closed[i] or heap[0][2] != dist[i][heap[0][1]]):
                heappop(heap)
        if not queues[0] or not queues[1]:
            break
        if upper <= (queues[0][0][0] + queues[1][0][0]) / 2:
            break
        _, u, cost = heappop(queues[side])
        closed[side].add(u)
        explored.append(u)
        for v, w in graphs[side].get(u, {}).items():
            alt = cost + w
            if v in closed[side] or alt >= dist[side].get(v, inf):
                continue
            dist[side][v] = alt
            parents[side][v] = u
            heappush(queues[side], (key(side, v, alt), v, alt))
            total = alt + dist[1 - side].get(v, inf)
            if total < upper:
                upper, meet = total, v
        side = 1 - side
    return _join(parents, meet, explored, graph)
