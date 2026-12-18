"""Export the same ordered graph to the Flask CSV and browser JS formats."""

import csv
import json


def write_csv(path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def write_js(path, variable, rows):
    # Classic scripts in index.html use global constants, one record per node.
    records = ",\n".join("  " + json.dumps(row, allow_nan=False) for row in rows)
    path.write_text(f"const {variable} = [\n{records}\n];\n", encoding="utf-8")


def export_graph(output, points, xy, added, graph):
    csv_dir, js_dir = output / "fileCsv", output / "fileJs"
    csv_dir.mkdir(parents=True, exist_ok=True)
    js_dir.mkdir(parents=True, exist_ok=True)

    write_csv(csv_dir / "nodes.csv", ["node_id", "x", "y", "added"],
              ((i, x, y, added[i]) for i, (x, y) in enumerate(xy)))
    write_csv(csv_dir / "nodes_latlon.csv", ["node_id", "lat", "lon", "added"],
              ((i, lat, lon, added[i]) for i, (lat, lon) in enumerate(points)))
    write_csv(csv_dir / "adj_list.csv", ["node_index", "neighbors_indices"],
              ((i, list(edges)) for i, edges in enumerate(graph)))
    write_csv(csv_dir / "adj_list_with_weights.csv", ["node_id", "neighbors_with_weights"],
              ((i, json.dumps(list(edges.items()))) for i, edges in enumerate(graph)))

    write_js(js_dir / "nodes.js", "nodes", (
        {"node_id": i, "lat": lat, "lon": lon, "added": added[i]}
        for i, (lat, lon) in enumerate(points)
    ))
    write_js(js_dir / "adj_list.js", "adj_list", (
        {"node_id": i, "neighbors_indices": list(edges)}
        for i, edges in enumerate(graph)
    ))
    write_js(js_dir / "adj_list_with_weights.js", "adj_list_with_weights", (
        {"node_id": i, "neighbors": [
            {"node_neighbor": v, "weight": weight} for v, weight in edges.items()
        ]} for i, edges in enumerate(graph)
    ))
