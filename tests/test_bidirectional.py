"""Independent checks on small, asymmetric positive-weight graphs."""
import math
import random
import unittest

import networkx as nx

from algorithm.bidirectional import bae_star, bidirectional_dijkstra, wbae_star


class BidirectionalTests(unittest.TestCase):
    def test_first_intersection_is_not_enough(self):
        edges = {0: {1: 1, 2: 3}, 1: {3: 9}, 2: {3: 2}}
        expected = [0, 2, 3]
        self.assertEqual(bidirectional_dijkstra(edges, 0, 3)[0], expected)
        self.assertEqual(bae_star(edges, 0, 3, heuristic=lambda u, v: 0)[0], expected)
        self.assertIsNone(bidirectional_dijkstra(edges, 3, 0)[0])

    def test_directed_graphs_against_networkx(self):
        rng = random.Random(20261)
        for _ in range(20):
            points = [(rng.random(), rng.random()) for _ in range(9)]

            def h(a, b):
                return math.dist(points[a], points[b])

            graph = {u: {v: h(u, v) * rng.uniform(1, 3)
                         for v in range(9) if v != u and rng.random() < 0.25}
                     for u in range(9)}
            ref = nx.DiGraph()
            ref.add_nodes_from(graph)
            ref.add_weighted_edges_from((u, v, w) for u in graph for v, w in graph[u].items())
            for start in graph:
                best = nx.single_source_dijkstra_path_length(ref, start)
                for end in graph:
                    for bound, result in (
                        (1, bidirectional_dijkstra(graph, start, end)),
                        (1, bae_star(graph, start, end, heuristic=h)),
                        (1.10, wbae_star(graph, start, end, heuristic=h)),
                    ):
                        path, _, cost = result
                        if end not in best:
                            self.assertIsNone(path)
                            self.assertIsNone(cost)
                            continue
                        self.assertEqual((path[0], path[-1]), (start, end))
                        self.assertTrue(nx.is_simple_path(ref, path))
                        self.assertAlmostEqual(cost, nx.path_weight(ref, path, "weight"))
                        self.assertLessEqual(cost, best[end] * bound + 1e-9)
