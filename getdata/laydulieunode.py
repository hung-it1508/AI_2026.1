"""Build the app's road graph offline from an Overpass JSON snapshot."""

import argparse
import json
import math
from collections import defaultdict
from pathlib import Path

if __package__:
    from .adj_list_with_weights import export_graph
    from .datalatlon import crosses_boundary, distance_m, in_boundary, normalized_xy
else:
    from adj_list_with_weights import export_graph
    from datalatlon import crosses_boundary, distance_m, in_boundary, normalized_xy

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/truc_bach_osm.json"
BOUNDARY = ROOT / "data/truc_bach_boundary.geojson"
MAX_LENGTH_M = 50
EXCLUDED = {"abandoned", "construction", "demolished", "planned", "platform", "proposed", "razed"}


def road_edges(elements, coords, ring):
    """Keep adjacent OSM node pairs only. Never bridge a gap outside the polygon."""
    inside = {n for n, point in coords.items() if in_boundary(point, ring)}
    edges = set()
    for way in elements:
        if way["type"] != "way":
            continue
        tags = way["tags"]
        if not tags.get("highway") or tags["highway"] in EXCLUDED or tags.get("area") == "yes":
            continue
        if tags.get("access") in {"private", "no"}:
            continue
        direction = tags.get("oneway")
        if direction is None and tags.get("junction") == "roundabout":
            direction = "yes"
        ids = way["nodes"]
        for u, v in zip(ids, ids[1:]):
            if u == v or u not in inside or v not in inside:
                continue
            if crosses_boundary(coords[u], coords[v], ring):
                continue
            if direction not in {"-1", "reverse"}:
                edges.add((u, v))
            if direction not in {"yes", "true", "1"}:
                edges.add((v, u))
    return edges


def main_component(edges):
    """Discard disconnected fragments after clipping, preserving travel directions."""
    neighbors = defaultdict(set)
    for u, v in edges:
        neighbors[u].add(v)
        neighbors[v].add(u)
    remaining = set(neighbors)
    largest = set()
    while remaining:
        stack = [min(remaining)]
        component = set()
        while stack:
            u = stack.pop()
            if u in remaining:
                remaining.remove(u)
                component.add(u)
                stack.extend(neighbors[u] & remaining)
        if len(component) > len(largest):
            largest = component
    return {(u, v) for u, v in edges if u in largest}


def split_edges(coords, edges):
    """Split each physical segment once, sharing new points between directions."""
    ids = sorted({node for edge in edges for node in edge})
    indices = {node: i for i, node in enumerate(ids)}
    points = [coords[node] for node in ids]
    added = [0] * len(points)
    graph = [{} for _ in points]

    for u, v in sorted({(min(a, b), max(a, b)) for a, b in edges}):
        start, end = coords[u], coords[v]
        length = distance_m(start, end)
        if not math.isfinite(length) or length <= 0:
            raise ValueError(f"Invalid OSM segment {u}–{v}: {length} m")
        parts = math.ceil(length / MAX_LENGTH_M)
        if parts > 1:
            added[indices[u]] = added[indices[v]] = 2
        chain = [indices[u]]
        for k in range(1, parts):
            chain.append(len(points))
            points.append(tuple(round(a + (b - a) * k / parts, 10) for a, b in zip(start, end)))
            added.append(1)
            graph.append({})
        chain.append(indices[v])

        for a, b in zip(chain, chain[1:]):
            weight = round(distance_m(points[a], points[b]), 6)
            if not 0 < weight <= MAX_LENGTH_M + 0.001:
                raise ValueError(f"Invalid weight on {a}–{b}: {weight} m")
            if (u, v) in edges:
                graph[a][b] = weight
            if (v, u) in edges:
                graph[b][a] = weight
    return points, added, graph


def build_graph(raw=RAW, boundary=BOUNDARY):
    osm = json.loads(raw.read_text(encoding="utf-8"))
    if osm.get("remark"):
        raise ValueError(f"Incomplete Overpass response: {osm['remark']}")
    elements = osm["elements"]
    coords = {n["id"]: (n["lat"], n["lon"]) for n in elements if n["type"] == "node"}
    for way in elements:
        if way["type"] == "way" and any(n not in coords for n in way["nodes"]):
            raise ValueError(f"Missing OSM nodes for way {way['id']}")

    geojson = json.loads(boundary.read_text(encoding="utf-8"))
    polygon = geojson["features"][0]["geometry"]
    if polygon["type"] != "Polygon" or len(polygon["coordinates"]) != 1:
        raise ValueError("Expected the single outer ring of the Trúc Bạch boundary")
    ring = polygon["coordinates"][0]
    edges = road_edges(elements, coords, ring)
    if not edges:
        raise ValueError("No roads found in the study area")
    return split_edges(coords, main_component(edges))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=RAW, help="Local Overpass JSON")
    parser.add_argument("--output", type=Path, default=ROOT / "cache/data_new",
                        help="Output directory for fileCsv/ and fileJs/ (default: cache/data_new)")
    args = parser.parse_args()
    points, added, graph = build_graph(args.raw)
    export_graph(args.output, points, normalized_xy(points), added, graph)
    print(f"{len(points)} nodes ({added.count(1)} interpolated), "
          f"{sum(map(len, graph))} directed edges -> {args.output}")


if __name__ == "__main__":
    main()
