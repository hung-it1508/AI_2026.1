"""Offline checks for the OSM import and the data consumed by Flask and Leaflet."""

import csv
import json
import unittest

from getdata.datalatlon import distance_m, in_boundary, normalized_xy
from getdata.laydulieunode import (
    BOUNDARY, MAX_LENGTH_M, ROOT, build_graph, main_component, road_edges, split_edges,
)


def csv_rows(name):
    with (ROOT / "data/fileCsv" / f"{name}.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def js_rows(name):
    script = (ROOT / "data/fileJs" / f"{name}.js").read_text(encoding="utf-8")
    prefix = f"const {name} = "
    if not script.startswith(prefix) or not script.rstrip().endswith(";"):
        raise ValueError(f"Invalid browser global {name}")
    return json.loads(script[len(prefix):].rstrip()[:-1])


class RoadTests(unittest.TestCase):
    def test_split_shares_both_directions_and_keeps_last_segment(self):
        coords = {1: (0, 0), 2: (0, 0.001)}
        points, added, graph = split_edges(coords, {(1, 2), (2, 1)})
        self.assertEqual(added, [2, 2, 1, 1])
        self.assertEqual(len(points), 4)
        self.assertAlmostEqual(graph[0][2] + graph[2][3] + graph[3][1], 111.195, places=3)
        for u, edges in enumerate(graph):
            for v, weight in edges.items():
                self.assertEqual(graph[v][u], weight)

    def test_boundary_access_and_direction(self):
        ring = [(0, 0), (3, 0), (3, 3), (2, 3), (2, 1), (1, 1), (1, 3), (0, 3), (0, 0)]
        coords = {1: (2, 0.5), 2: (2, 2.5), 3: (0, 0), 4: (2, 1.5), 5: (0, 3)}

        def way(ids, **tags):
            return {"type": "way", "nodes": ids, "tags": {"highway": "residential", **tags}}

        roads = [way([1, 2]), way([1, 4, 2]), way([1, 3], oneway="-1"),
                 way([3, 5], access="private"), way([5, 2], oneway="yes")]
        self.assertEqual(road_edges(roads, coords, ring), {(3, 1), (5, 2)})
        self.assertEqual(main_component({(1, 2), (3, 2), (4, 5)}), {(1, 2), (3, 2)})

    def test_offline_rebuild_matches_all_seven_files(self):
        points, added, graph = build_graph()
        latlon = csv_rows("nodes_latlon")
        xy = csv_rows("nodes")
        adj = csv_rows("adj_list")
        weighted = csv_rows("adj_list_with_weights")
        nodes_js, adj_js, weighted_js = map(js_rows, ("nodes", "adj_list", "adj_list_with_weights"))
        for rows in (latlon, xy, adj, weighted, nodes_js, adj_js, weighted_js):
            self.assertEqual(len(rows), len(graph))
        ring = json.loads(BOUNDARY.read_text(encoding="utf-8"))["features"][0]["geometry"]["coordinates"][0]
        for i, (x, y) in enumerate(normalized_xy(points)):
            with self.subTest(node=i):
                lat, lon = points[i]
                self.assertTrue(in_boundary(points[i], ring))
                self.assertEqual(nodes_js[i], dict(node_id=i, lat=lat, lon=lon, added=added[i]))
                self.assertEqual(latlon[i], dict(node_id=str(i), lat=str(lat), lon=str(lon), added=str(added[i])))
                self.assertEqual(xy[i], dict(node_id=str(i), x=str(x), y=str(y), added=str(added[i])))
                self.assertEqual(int(adj[i]["node_index"]), i)
                self.assertEqual(int(weighted[i]["node_id"]), i)
                self.assertEqual(json.loads(adj[i]["neighbors_indices"]), list(graph[i]))
                self.assertEqual(json.loads(weighted[i]["neighbors_with_weights"]),
                                 [[v, w] for v, w in graph[i].items()])
                self.assertEqual(adj_js[i], dict(node_id=i, neighbors_indices=list(graph[i])))
                self.assertEqual(weighted_js[i], dict(node_id=i, neighbors=[
                    dict(node_neighbor=v, weight=w) for v, w in graph[i].items()
                ]))
                for v, weight in graph[i].items():
                    self.assertTrue(0 < weight <= MAX_LENGTH_M + 0.001)
                    self.assertAlmostEqual(weight, distance_m(points[i], points[v]), delta=1e-6)
