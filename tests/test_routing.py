"""Regression checks against an independent directed graph built from the CSV."""
import csv
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import networkx as nx

import app
from algorithm.iterative_deepening_dfs import iddfs


WEIGHTED = ("A Star", "Dijkstra", "Uniform Cost Search")
MIN_HOPS = ("BFS", "Iterative Deepening DFS")
# Keep the original path-based DFS variants on small, deterministic cases in CI.
GRAPH_SEARCHES = WEIGHTED + ("BFS", "Greedy Best First")
ALL_SEARCHES = GRAPH_SEARCHES + ("DFS", "Iterative Deepening DFS")


class RoutingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = app.app.test_client()
        cls.roads = nx.DiGraph()
        csv_path = Path(app.app.root_path) / "data/fileCsv/adj_list_with_weights.csv"
        with csv_path.open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                u = int(row["node_id"])
                cls.roads.add_node(u)
                for v, length in json.loads(row["neighbors_with_weights"]):
                    cls.roads.add_edge(u, v, meters=length, seconds=length / app.DEFAULT_SPEED_MPS)

    def request_path(self, start, end, algorithm, **options):
        return self.client.post("/find_path", json={
            "start": start, "end": end, "algorithm": algorithm, **options,
        })

    def check_routes(self, graph, start, end, algorithms=GRAPH_SEARCHES, **options):
        reachable = nx.has_path(graph, start, end)
        if reachable:
            seconds = nx.shortest_path_length(graph, start, end, weight="seconds")
            hops = nx.shortest_path_length(graph, start, end)
        for algorithm in algorithms:
            with self.subTest(algorithm=algorithm, start=start, end=end, options=options):
                response = self.request_path(start, end, algorithm, **options)
                self.assertEqual(response.status_code, 200 if reachable else 404)
                data = response.get_json()
                self.assertEqual(data["explored_nodes"][0], start)
                if not reachable:
                    self.assertNotIn("path", data)
                    continue
                path = data["path"]
                self.assertEqual((path[0], path[-1]), (start, end))
                self.assertTrue(nx.is_simple_path(graph, path))
                self.assertAlmostEqual(data["real_distance"], nx.path_weight(graph, path, "meters"))
                self.assertAlmostEqual(data["cost_with_factors"], nx.path_weight(graph, path, "seconds"))
                if algorithm in WEIGHTED:
                    self.assertAlmostEqual(data["cost_with_factors"], seconds)
                if algorithm in MIN_HOPS:
                    self.assertEqual(len(path) - 1, hops)

    def test_short_unreachable_and_same_point(self):
        # Node 305 is a sink, so even a path-based search finishes quickly.
        for start, end in [(3, 2), (2, 3), (305, 0), (3, 3)]:
            self.check_routes(self.roads, start, end, algorithms=ALL_SEARCHES)

    def test_long_and_unreachable(self):
        for start, end in [(1225, 972), (0, 18)]:
            self.check_routes(self.roads, start, end)

    def test_closed_direct_edge_still_allows_detour(self):
        graph = self.roads.copy()
        graph.remove_edges_from([(2, 322), (322, 2)])
        self.assertAlmostEqual(nx.shortest_path_length(graph, 2, 322, "meters"), 393.312696)
        self.check_routes(graph, 2, 322, blocked_edges=[[2, 322]])
        self.check_routes(graph, 2, 322, flood_edges=[[2, 322]], flood_level=3)

    def test_one_way_and_delays(self):
        graph = self.roads.copy()
        self.assertTrue(graph.has_edge(2, 322) and graph.has_edge(322, 2))
        graph.remove_edge(2, 322)
        self.check_routes(graph, 2, 322, one_way_edges=[[322, 2]])
        self.check_routes(graph, 322, 2, one_way_edges=[[322, 2]])

        graph = self.roads.copy()
        for u, v in [(2, 322), (322, 2)]:
            graph[u][v]["seconds"] *= 2.25 * 2.75
        self.check_routes(graph, 2, 322, traffic_edges=[[2, 322]], traffic_level=2,
                          flood_edges=[[2, 322]], flood_level=2)

    def test_time_lower_bound_on_every_edge(self):
        self.assertEqual(set(app.ROAD_COORDS), set(self.roads))
        self.assertAlmostEqual(app.travel_time_lower_bound(3, 2), 33.6, delta=0.2)
        for u, v, seconds in self.roads.edges(data="seconds"):
            self.assertLessEqual(app.travel_time_lower_bound(u, v), seconds + 1e-10)

    def test_iddfs_depth_and_cycle(self):
        graph = {0: {1: 1, 2: 2}, 1: {2: 1}, 2: {0: 1, 3: 1}}
        self.assertIsNone(iddfs(graph, 0, 3, max_depth=1)[0])
        self.assertEqual(iddfs(graph, 0, 3, max_depth=2)[0], [0, 2, 3])
        self.assertIsNone(iddfs(graph, 0, 4, max_depth=5)[0])

    def test_iddfs_passes_original_depth_limits(self):
        with patch.object(app, "iddfs", wraps=iddfs) as search:
            self.request_path(3, 2, "Iterative Deepening DFS")
            self.assertEqual(search.call_args.kwargs, {"max_depth": 10000})
            self.request_path(3, 2, "Iterative Deepening DFS", max_depth_iddfs=100000)
            self.assertEqual(search.call_args.kwargs, {"max_depth": 100000})
        response = self.request_path(3, 2, "Iterative Deepening DFS", max_depth_iddfs=-1)
        self.assertEqual(response.status_code, 400)
