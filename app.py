# Tệp: app.py
import csv
from functools import lru_cache
import requests
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from pathlib import Path
from time import perf_counter_ns
from getdata.datalatlon import distance_m
from typing import Dict, List, Optional, Tuple, Set 
import ast # Sử dụng ast.literal_eval thay cho eval

# Import các thuật toán của bạn
from algorithm.a_star import astar
from algorithm.bidirectional import bidirectional_dijkstra, bae_star, wbae_star, WBAE_WEIGHT
from algorithm.dijkstra import dijkstra
from algorithm.bfs import bfs
from algorithm.dfs import dfs
from algorithm.greedy_best_first import greedy_best_first
from algorithm.iterative_deepening_dfs import iddfs
from algorithm.uniform_cost_search import uniform_cost_search

app = Flask(__name__, static_folder='ui', static_url_path='/ui')
CORS(app)

@app.route('/')
def home():
    return send_from_directory(app.root_path, 'index.html')

@app.route('/data/fileJs/<path:filename>')
def serve_js_data(filename):
    return send_from_directory('data/fileJs', filename)

@app.route('/data/truc_bach_boundary.geojson')
def serve_boundary():
    return send_from_directory('data', 'truc_bach_boundary.geojson')

adj_dict_original: Dict[int, Dict[int, float]] = {}
edges_file_original: str = 'data/fileCsv/adj_list_with_weights.csv'

DEFAULT_SPEED_MPS: float = 4.17

GEOCODING_HEADERS = {
    "User-Agent": "PathFinder-TrucBach/1.0 (https://ai-2026-1-3f1y.onrender.com/)",
    "Accept-Language": "vi",
}
TRUC_BACH_VIEWBOX = "105.835,21.052,105.852,21.039"
TRUC_BACH_BBOX = "105.835,21.039,105.852,21.052"
PLACE_PREFIXES = (
    "phố ", "pho ", "đường ", "duong ", "ngõ ", "ngo ", "ngách ", "ngach ",
    "hồ ", "ho ", "chợ ", "cho ", "cầu ", "cau ", "đền ", "den ", "chùa ", "chua ",
    "trường ", "truong ", "bệnh viện ", "benh vien ", "nhà ", "nha ", "số ", "so ",
    "quán ", "quan ", "khách sạn ", "khach san ", "công viên ", "cong vien ",
)
MINOR_HIGHWAY_TYPES = {"steps", "footway", "path", "pedestrian", "cycleway", "corridor"}


def _normalize_photon_feature(feature: dict) -> Optional[dict]:
    """Chuyển đổi GeoJSON feature từ Photon sang cấu trúc tương thích Nominatim."""
    coords = feature.get("geometry", {}).get("coordinates", [])
    if len(coords) < 2:
        return None

    lon, lat = coords[0], coords[1]
    props = feature.get("properties", {})

    name = props.get("name")
    street_line = " ".join(str(p) for p in [props.get("housenumber"), props.get("street")] if p)
    candidates = [
        name,
        street_line,
        props.get("locality"),
        props.get("district"),
        props.get("city"),
        props.get("postcode"),
        props.get("country"),
    ]

    display_parts: List[str] = []
    seen = set()
    for part in candidates:
        if not part:
            continue
        part_str = str(part).strip()
        if not part_str:
            continue
        key = part_str.lower()
        if key not in seen:
            seen.add(key)
            display_parts.append(part_str)

    address: Dict[str, str] = {}
    if props.get("street"):
        address["road"] = str(props["street"])
    if props.get("osm_key") == "amenity" and name:
        address["amenity"] = str(name)
    if props.get("locality"):
        address["neighbourhood"] = str(props["locality"])
    if props.get("district"):
        address["city_district"] = str(props["district"])
    if props.get("city"):
        address["city"] = str(props["city"])
    if props.get("postcode"):
        address["postcode"] = str(props["postcode"])
    if props.get("country"):
        address["country"] = str(props["country"])

    return {
        "lat": str(lat),
        "lon": str(lon),
        "display_name": ", ".join(display_parts),
        "address": address,
    }


def _should_try_street_prefix(query_normalized: str) -> bool:
    """Kiểm tra xem có nên tìm thêm biến thể 'phố <tên>' hay không."""
    if not query_normalized or query_normalized[0].isdigit():
        return False
    if query_normalized.startswith(PLACE_PREFIXES):
        return False
    return len(query_normalized.split()) <= 5


def _has_main_prefixed_street(items: List[dict], query_normalized: str) -> bool:
    """Kiểm tra danh sách kết quả đã có tuyến phố/đường chính mang tiền tố phù hợp chưa."""
    prefixes = (
        f"phố {query_normalized}",
        f"đường {query_normalized}",
        f"pho {query_normalized}",
        f"duong {query_normalized}",
    )
    for item in items:
        if item.get("class") not in (None, "highway") or item.get("type") in MINOR_HIGHWAY_TYPES:
            continue
        road = str((item.get("address") or {}).get("road") or "").strip().lower()
        first_part = str(item.get("display_name") or "").split(",")[0].strip().lower()
        if road.startswith(prefixes) or first_part.startswith(prefixes):
            return True
    return False


def _merge_and_dedupe_places(primary_first: List[dict], secondary: List[dict], limit: int) -> List[dict]:
    """Gộp kết quả tìm kiếm, loại trùng lặp và đẩy đường phụ (steps/footway...) xuống sau."""
    merged: List[dict] = []
    seen_osm = set()
    seen_coords = set()

    for item in (*primary_first, *secondary):
        osm_id = item.get("osm_id")
        osm_key = (item.get("osm_type"), str(osm_id)) if osm_id is not None else None
        if osm_key is not None and osm_key in seen_osm:
            continue

        coord_key = None
        try:
            coord_key = (round(float(item["lat"]), 5), round(float(item["lon"]), 5))
        except (KeyError, TypeError, ValueError):
            coord_key = None
        if coord_key is not None and coord_key in seen_coords:
            continue

        if osm_key is not None:
            seen_osm.add(osm_key)
        if coord_key is not None:
            seen_coords.add(coord_key)
        merged.append(item)

    merged.sort(
        key=lambda item: 1
        if (item.get("class") == "highway" and item.get("type") in MINOR_HIGHWAY_TYPES)
        else 0
    )
    return merged[:limit]


def _nominatim_search(query_str: str, limit: int) -> Optional[List[dict]]:
    """Gọi Nominatim search trong phạm vi Trúc Bạch."""
    try:
        resp = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={
                "q": query_str,
                "format": "json",
                "addressdetails": 1,
                "limit": limit,
                "countrycodes": "vn",
                "viewbox": TRUC_BACH_VIEWBOX,
                "bounded": 1,
                "accept-language": "vi",
            },
            headers=GEOCODING_HEADERS,
            timeout=4,
        )
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, list):
                return data
    except (requests.RequestException, ValueError):
        pass
    return None


def _photon_search(query_str: str, limit: int) -> Optional[List[dict]]:
    """Gọi Photon search trong phạm vi Trúc Bạch và chuẩn hóa sang định dạng Nominatim."""
    try:
        resp = requests.get(
            "https://photon.komoot.io/api/",
            params={
                "q": query_str,
                "bbox": TRUC_BACH_BBOX,
                "limit": limit,
            },
            headers=GEOCODING_HEADERS,
            timeout=5,
        )
        if resp.status_code == 200:
            features = resp.json().get("features", [])
            return [
                item for item in (_normalize_photon_feature(f) for f in features) if item is not None
            ]
    except (requests.RequestException, ValueError):
        pass
    return None


@lru_cache(maxsize=256)
def _search_places_cached(query_normalized: str, limit: int) -> Tuple[dict, ...]:
    """Tìm địa điểm qua Nominatim (ưu tiên) và fallback sang Photon, có cache."""
    nom_base = _nominatim_search(query_normalized, limit)
    nominatim_ok = nom_base is not None

    if nom_base is not None:
        nom_street: List[dict] = []
        if _should_try_street_prefix(query_normalized) and not _has_main_prefixed_street(
            nom_base, query_normalized
        ):
            street_res = _nominatim_search(f"phố {query_normalized}", limit)
            if street_res:
                nom_street = street_res
        merged = _merge_and_dedupe_places(nom_street, nom_base, limit)
        if merged:
            return tuple(merged)

    pho_base = _photon_search(query_normalized, limit)
    if pho_base is not None:
        pho_street: List[dict] = []
        if _should_try_street_prefix(query_normalized) and not _has_main_prefixed_street(
            pho_base, query_normalized
        ):
            street_res = _photon_search(f"phố {query_normalized}", limit)
            if street_res:
                pho_street = street_res
        merged = _merge_and_dedupe_places(pho_street, pho_base, limit)
        return tuple(merged)

    if nominatim_ok:
        return ()

    raise RuntimeError("Không thể kết nối tới dịch vụ tìm kiếm địa điểm.")


@lru_cache(maxsize=512)
def _reverse_geocode_cached(lat_rounded: float, lon_rounded: float, zoom: int) -> dict:
    """Reverse geocoding qua Nominatim (ưu tiên) và fallback sang Photon, có cache."""
    try:
        resp = requests.get(
            "https://nominatim.openstreetmap.org/reverse",
            params={
                "format": "json",
                "lat": lat_rounded,
                "lon": lon_rounded,
                "zoom": zoom,
                "addressdetails": 1,
                "accept-language": "vi",
            },
            headers=GEOCODING_HEADERS,
            timeout=4,
        )
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, dict) and "error" not in data and data.get("display_name"):
                return data
    except (requests.RequestException, ValueError):
        pass

    try:
        resp = requests.get(
            "https://photon.komoot.io/reverse",
            params={
                "lat": lat_rounded,
                "lon": lon_rounded,
            },
            headers=GEOCODING_HEADERS,
            timeout=5,
        )
        if resp.status_code == 200:
            features = resp.json().get("features", [])
            if features:
                normalized = _normalize_photon_feature(features[0])
                return normalized or {"display_name": "", "address": {}}
            return {"display_name": "", "address": {}}
    except (requests.RequestException, ValueError):
        pass

    raise RuntimeError("Không thể kết nối tới dịch vụ định vị địa chỉ.")

try:
    with open(edges_file_original, 'r', encoding='utf-8') as f:
        reader = csv.reader(f)
        header = next(reader)
        # print(f"Đọc file: {edges_file_original}")
        # print(f"Header: {header}")

        for row_idx, row in enumerate(reader):
            if not row or len(row) < 2: continue
            try:
                node_id_str = row[0].strip()
                if not node_id_str: continue
                node = int(node_id_str)
                
                neighbors_str = row[1].strip()
                neighbors: Dict[int, float] = {}

                if not neighbors_str or neighbors_str == '[]':
                    adj_dict_original[node] = neighbors
                    continue
                
                try:
                    cleaned_neighbors_str = neighbors_str.replace('np.float64(', '').replace(')', '')
                    if cleaned_neighbors_str.startswith('[') and cleaned_neighbors_str.endswith(']'):
                        parsed_data = ast.literal_eval(cleaned_neighbors_str)
                        if not isinstance(parsed_data, list):
                            raise ValueError("Dữ liệu parse không phải là list")
                        for item in parsed_data:
                            if isinstance(item, (list, tuple)) and len(item) == 2:
                                neighbor_id, weight = item # weight ở đây là KHOẢNG CÁCH
                                neighbors[int(neighbor_id)] = float(weight)
                            else:
                                pass 
                    else:
                        raise ValueError("Chuỗi không phải là danh sách các tuple.")
                except (ValueError, SyntaxError) as e_eval: 
                    raw = neighbors_str.replace('[', '').replace(']', '').replace('(', '').replace(')', '').replace('np.float64', '')
                    parts = raw.split(',')
                    temp_neighbors_list = []
                    if len(parts) >= 2 and len(parts) % 2 == 0: 
                        for i in range(0, len(parts), 2):
                            try:
                                neighbor_id_part = parts[i].strip()
                                weight_part = parts[i+1].strip()
                                if neighbor_id_part and weight_part:
                                    temp_neighbors_list.append((int(neighbor_id_part), float(weight_part)))
                            except ValueError:
                                continue 
                        for neighbor_id, weight in temp_neighbors_list:
                            neighbors[neighbor_id] = weight
                adj_dict_original[node] = neighbors
            except ValueError:
                continue
            except Exception:
                continue
    if not adj_dict_original:
        print("CẢNH BÁO: adj_dict_original rỗng sau khi đọc file. Kiểm tra lại file CSV và logic đọc file.")
except FileNotFoundError:
    print(f"LỖI: Không tìm thấy file {edges_file_original}.")
except Exception as e_file:
    print(f"LỖI không mong muốn khi đọc file {edges_file_original}: {e_file}")

def load_road_geometry():
    with (Path(app.root_path) / "data/fileCsv/nodes_latlon.csv").open(encoding="utf-8") as f:
        coords = {int(r["node_id"]): (float(r["lat"]), float(r["lon"]))
                  for r in csv.DictReader(f)}
    # CSV lengths are rounded to six decimals. Account for the largest
    # rounding ratio so that straight-line time never exceeds an edge cost.
    speed = max((distance_m(coords[u], coords[v]) / (length / DEFAULT_SPEED_MPS)
                 for u, edges in adj_dict_original.items() for v, length in edges.items()),
                default=DEFAULT_SPEED_MPS)
    return coords, max(speed, DEFAULT_SPEED_MPS)


ROAD_COORDS, MAX_SPEED_MPS = load_road_geometry()


def travel_time_lower_bound(node: int, goal: int) -> float:
    return distance_m(ROAD_COORDS[node], ROAD_COORDS[goal]) / MAX_SPEED_MPS


def calculate_path_cost_on_graph(graph: Dict[int, Dict[int, float]], path: List[int]) -> Optional[float]:
    if not path or len(path) < 2: return 0.0
    total_cost = 0.0
    for i in range(len(path) - 1):
        u, v = path[i], path[i+1]
        if u in graph and v in graph.get(u, {}): 
            edge_weight = graph[u].get(v)
            total_cost += edge_weight
    return total_cost

@app.route('/find_path', methods=['POST'])
def find_path():
    data = request.get_json()
    if not data:
        return jsonify({"error": "Yêu cầu không chứa dữ liệu JSON."}), 400

    start_node_id = data.get('start')
    end_node_id = data.get('end')
    algorithm_name = data.get('algorithm', 'A Star')
    
    blocked_edges = data.get('blocked_edges', [])
    traffic_edges = data.get('traffic_edges', [])
    traffic_level = int(data.get('traffic_level', 1))
    flood_edges = data.get('flood_edges', [])
    flood_level = int(data.get('flood_level', 1))
    one_way_edges = data.get('one_way_edges', [])
    try:
        max_depth_iddfs = int(data.get('max_depth_iddfs', 10000))
        num_iterations_astar = int(data.get('iterations', 10000))
        if max_depth_iddfs < 0 or num_iterations_astar < 1:
            raise ValueError
    except (ValueError, TypeError, OverflowError):
        return jsonify({"error": "Giới hạn tìm kiếm không hợp lệ."}), 400

    if start_node_id is None or end_node_id is None:
        return jsonify({"error": "Thiếu node 'start' hoặc 'end'."}), 400
    try:
        start_node = int(start_node_id)
        end_node = int(end_node_id)
    except ValueError:
        return jsonify({"error": "Node 'start' hoặc 'end' phải là số nguyên."}), 400

    if not adj_dict_original:
         return jsonify({"error": "Lỗi: Dữ liệu đồ thị gốc chưa được tải hoặc rỗng."}), 500
    
    all_nodes_in_original_graph = set(adj_dict_original.keys())
    for u_node in adj_dict_original:
        all_nodes_in_original_graph.update(adj_dict_original[u_node].keys())
    if start_node not in all_nodes_in_original_graph or end_node not in all_nodes_in_original_graph:
         return jsonify({"error": f"Node bắt đầu ({start_node}) hoặc kết thúc ({end_node}) không tồn tại trong dữ liệu đồ thị."}), 400

    adj_list_filtered = {}
    for u, neighbors in adj_dict_original.items():
        adj_list_filtered[u] = {}
        for v, distance in neighbors.items():
            base_time_seconds = distance / DEFAULT_SPEED_MPS
            adj_list_filtered[u][v] = base_time_seconds
    
    for one_way_edge in one_way_edges:
        if len(one_way_edge) == 2:
            source_ow, destination_ow = one_way_edge
            if destination_ow in adj_list_filtered and source_ow in adj_list_filtered.get(destination_ow, {}):
                del adj_list_filtered[destination_ow][source_ow]

    for edge in blocked_edges:
        if len(edge) == 2:
            u, v = edge
            if u in adj_list_filtered and v in adj_list_filtered.get(u, {}):
                del adj_list_filtered[u][v]
            if v in adj_list_filtered and u in adj_list_filtered.get(v, {}):
                del adj_list_filtered[v][u]
    
    k = 1.0
    if traffic_level == 1: k = 1.75
    elif traffic_level == 2: k = 2.25
    elif traffic_level == 3: k = 2.75 
    
    if k != 1.0: 
        for edge_nodes in traffic_edges:
            if len(edge_nodes) == 2:
                u, v = edge_nodes
                if u in adj_list_filtered and v in adj_list_filtered.get(u, {}):
                    adj_list_filtered[u][v] *= k
                if v in adj_list_filtered and u in adj_list_filtered.get(v, {}): 
                    adj_list_filtered[v][u] *= k
                
    f_factor = 1.0
    remove_edge_due_to_flood = False
    if flood_level == 1: f_factor = 2.25 
    elif flood_level == 2: f_factor = 2.75 
    elif flood_level == 3: remove_edge_due_to_flood = True 

    if remove_edge_due_to_flood or f_factor != 1.0:
        for edge_nodes in flood_edges:
            if len(edge_nodes) == 2:
                u, v = edge_nodes
                if remove_edge_due_to_flood:
                    if u in adj_list_filtered and v in adj_list_filtered.get(u, {}):
                        del adj_list_filtered[u][v]
                    if v in adj_list_filtered and u in adj_list_filtered.get(v, {}):
                        del adj_list_filtered[v][u]
                elif f_factor != 1.0:
                    if u in adj_list_filtered and v in adj_list_filtered.get(u, {}):
                        adj_list_filtered[u][v] *= f_factor
                    if v in adj_list_filtered and u in adj_list_filtered.get(v, {}):
                        adj_list_filtered[v][u] *= f_factor
    
    algorithms = {
        'A Star': astar, 'Dijkstra': dijkstra, 'BFS': bfs, 'DFS': dfs,
        'Greedy Best First': greedy_best_first, 
        'Iterative Deepening DFS': iddfs,
        'Uniform Cost Search': uniform_cost_search,
        'Bidirectional Dijkstra 2025': bidirectional_dijkstra,
        'BAE*': bae_star,
        'WBAE* 2026': wbae_star,
    }

    if algorithm_name not in algorithms:
        return jsonify({"error": "Thuật toán không hợp lệ."}), 400

    path_finding_function = algorithms[algorithm_name]
    path_nodes: Optional[List[int]] = None
    explored_node_ids: List[int] = []
    cost_with_factors: Optional[float] = None 

    # Time only the search, including any reverse index constructed per query.
    started = perf_counter_ns()
    try:
        if algorithm_name in ('BAE*', 'WBAE* 2026'):
            path_nodes, explored_node_ids, cost_with_factors = path_finding_function(
                adj_list_filtered, start_node, end_node, heuristic=travel_time_lower_bound,
            )
        elif algorithm_name == 'Iterative Deepening DFS':
            path_nodes, explored_node_ids, cost_with_factors = path_finding_function(
                adj_list_filtered, start_node, end_node, max_depth=max_depth_iddfs
            )
        elif algorithm_name == 'A Star':
            path_nodes, explored_node_ids, cost_with_factors = path_finding_function(
                adj_list_filtered, start_node, end_node, num_iterations=num_iterations_astar,
                heuristic=lambda node: travel_time_lower_bound(node, end_node),
            )
        else:
            path_nodes, explored_node_ids, cost_with_factors = path_finding_function(adj_list_filtered, start_node, end_node)
    except Exception as e_algo:
        print(f"Lỗi khi chạy thuật toán {algorithm_name} cho ({start_node} -> {end_node}): {e_algo}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": f"Lỗi trong quá trình tìm đường với {algorithm_name}. Chi tiết: {str(e_algo)}"}), 500

    metrics = {
        "runtime_ms": (perf_counter_ns() - started) / 1_000_000,
        "explored_nodes": list(dict.fromkeys(explored_node_ids)),
    }
    if algorithm_name == 'WBAE* 2026':
        metrics["weight"] = WBAE_WEIGHT

    if not path_nodes:
        return jsonify({
            **metrics,
            "error": f"Không tìm thấy đường đi từ {start_node} đến {end_node} bằng thuật toán {algorithm_name}.",
        }), 404

    real_distance = calculate_path_cost_on_graph(adj_dict_original, path_nodes) 
    
    if real_distance == float('inf'): 
        real_distance = None 
    if cost_with_factors == float('inf'):
        cost_with_factors = None

    return jsonify({
        "path": path_nodes,
        **metrics,
        "message": "Đường đi đã được tìm thấy.",
        "cost_with_factors": cost_with_factors, 
        "real_distance": real_distance  
    })

@app.route('/api/search', methods=['GET'])
def api_search():
    q = (request.args.get('q') or '').strip()
    if len(q) < 2:
        return jsonify([]), 200

    limit = max(1, min(request.args.get('limit', 15, type=int) or 15, 25))
    try:
        results = _search_places_cached(q.lower(), limit)
        return jsonify(list(results)), 200
    except RuntimeError as e:
        return jsonify({"error": str(e)}), 502


@app.route('/api/reverse', methods=['GET'])
def api_reverse():
    lat = request.args.get('lat', type=float)
    lon = request.args.get('lon', type=float)
    zoom = request.args.get('zoom', 18, type=int) or 18
    if lat is None or lon is None:
        return jsonify({"error": "Thiếu tham số lat hoặc lon."}), 400

    try:
        result = _reverse_geocode_cached(round(lat, 5), round(lon, 5), zoom)
        return jsonify(result), 200
    except RuntimeError as e:
        return jsonify({"error": str(e)}), 502


if __name__ == '__main__':
    app.run(debug=True, use_reloader=False)
