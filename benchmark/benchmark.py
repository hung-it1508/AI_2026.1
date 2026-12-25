"""Run from the project root with python -m benchmark. No HTTP server required."""
import argparse
import csv
import hashlib
import json
import math
import multiprocessing as mp
import os
import platform
import random
import statistics
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT))

# Stable labels for the CSV, with the exact names used by /find_path.
METHODS = {
    "Dijkstra": "Dijkstra",
    "A*": "A Star",
    "BFS": "BFS",
    "DFS": "DFS",
    "Greedy": "Greedy Best First",
    "UCS": "Uniform Cost Search",
    "IDDFS": "Iterative Deepening DFS",
    "Bidirectional Dijkstra": "Bidirectional Dijkstra 2025",
    "BAE*": "BAE*",
    "WBAE*": "WBAE* 2026",
}
EXACT = ("Dijkstra", "A*", "UCS", "Bidirectional Dijkstra", "BAE*")
TOL = 1e-7


def load_reference():
    """Build a directed reference independently of the Flask CSV loader."""
    import networkx as nx
    import app

    graph = nx.DiGraph()
    with (ROOT / app.edges_file_original).open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            u = int(row["node_id"])
            graph.add_node(u)
            for v, meters in json.loads(row["neighbors_with_weights"]):
                if not math.isfinite(meters) or meters <= 0:
                    raise ValueError(f"Invalid length for {u} -> {v}")
                graph.add_edge(u, v, meters=meters, seconds=meters / app.DEFAULT_SPEED_MPS)
    if (set(graph) != set(app.ROAD_COORDS) or
            graph.number_of_edges() != sum(map(len, app.adj_dict_original.values())) or
            any(app.adj_dict_original[u].get(v) != d["meters"] for u, v, d in graph.edges(data=True))):
        raise ValueError("Mạng đường của Flask và dữ liệu CSV khác nhau.")
    return graph


def sample_pairs(graph, count, seed):
    """Uniform rejection sampling of ordered pairs, independent of algorithm success."""
    import networkx as nx

    nodes = sorted(graph)
    if not 0 < count <= len(nodes) * (len(nodes) - 1):
        raise ValueError("Số cặp điểm không hợp lệ.")
    rng = random.Random(seed)
    pairs = []
    tried = set()
    for _ in range(max(1000, count * 100)):
        s, t = rng.sample(nodes, 2)
        if (s, t) in tried:
            continue
        tried.add((s, t))
        try:
            cost = nx.dijkstra_path_length(graph, s, t, weight="seconds")
        except nx.NetworkXNoPath:
            continue
        pairs.append(dict(pair_id=len(pairs) + 1, start=s, end=t,
                          reference_s=cost, min_hops=nx.shortest_path_length(graph, s, t)))
        if len(pairs) == count:
            return pairs
    raise ValueError(f"Chỉ lấy được {len(pairs)}/{count} cặp có đường nối.")


def _serve(pipe):
    # One reusable local client. The parent can kill a stuck search, including
    # path-based DFS, without altering the production implementations.
    import app

    client = app.app.test_client()
    pipe.send("ready")
    while True:
        payload = pipe.recv()
        if payload is None:
            break
        try:
            response = client.post("/find_path", json=payload)
            pipe.send((response.status_code, response.get_json()))
        except Exception as exc:
            pipe.send((500, {"error": str(exc)}))


class Runner:
    def __init__(self, timeout_ms):
        self.timeout_ms = timeout_ms
        self.proc = None
        # Linux: reuse the already loaded graph. Windows/macOS: safe spawn.
        self.ctx = mp.get_context("fork" if sys.platform.startswith("linux") else "spawn")

    def close(self):
        if self.proc is not None:
            if self.proc.is_alive():
                self.proc.terminate()
            self.proc.join()
            self.proc.close()
            self.pipe.close()
            self.proc = None

    def call(self, pair, algorithm):
        if self.proc is None:
            self.pipe, child = self.ctx.Pipe()
            self.proc = self.ctx.Process(target=_serve, args=(child,), daemon=True)
            self.proc.start()
            child.close()
            if not self.pipe.poll(30) or self.pipe.recv() != "ready":
                raise RuntimeError("Không khởi động được tiến trình kiểm thử.")
        self.pipe.send(dict(start=pair["start"], end=pair["end"],
                            algorithm=METHODS[algorithm], max_depth_iddfs=100000))
        # runtime_ms is measured inside Flask, excluding graph setup and IPC.
        # The extra 50 ms only guards the round trip, not the scoring threshold.
        if not self.pipe.poll(self.timeout_ms / 1000 + 0.050):
            self.close()
            return "timeout", {}
        code, data = self.pipe.recv()
        if code != 200:
            return "error", data or {"error": f"HTTP {code}"}
        if data["runtime_ms"] > self.timeout_ms:
            return "timeout", {}
        return "ok", data


def validate(graph, pair, method, data):
    """Validate the actual returned route, not just reported cost."""
    import networkx as nx
    from algorithm.bidirectional import WBAE_WEIGHT

    path = data["path"]
    if (not path or path[0] != pair["start"] or path[-1] != pair["end"]
            or not nx.is_simple_path(graph, path)):
        raise ValueError("Sai điểm đầu, đích, cạnh hoặc lặp nút")
    meters = nx.path_weight(graph, path, "meters")
    seconds = nx.path_weight(graph, path, "seconds")
    if not (math.isclose(seconds, data["cost_with_factors"], abs_tol=TOL)
            and math.isclose(meters, data["real_distance"], abs_tol=TOL)):
        raise ValueError("Chi phí hoặc chiều dài không khớp với đường đi")
    ref = pair["reference_s"]
    optimal = math.isclose(seconds, ref, abs_tol=TOL)
    if not optimal and (seconds < ref or method in EXACT):
        raise ValueError("Chi phí khác mốc tối ưu của NetworkX")
    if method == "WBAE*" and seconds > WBAE_WEIGHT * ref + TOL:
        raise ValueError("WBAE* vượt ngưỡng chi phí cho phép")
    if method in ("BFS", "IDDFS") and len(path) - 1 != pair["min_hops"]:
        raise ValueError("Số cạnh chưa tối thiểu")
    return dict(travel_s=seconds, distance_m=meters, hops=len(path)-1,
                gap_pct=0.0 if optimal else 100 * (seconds / ref - 1),
                distinct_nodes=len(set(data["explored_nodes"])), runtime_ms=data["runtime_ms"],
                path=" ".join(map(str, path)))


def run_trial(runner, graph, pair, method, repeat):
    status, data = runner.call(pair, method)
    row = {**pair, "algorithm": method, "repeat": repeat, "status": status,
           "travel_s": None, "distance_m": None, "hops": None, "gap_pct": None,
           "distinct_nodes": None, "runtime_ms": None, "path": "", "error": data.get("error", "")}
    if status == "ok":
        try:
            row.update(validate(graph, pair, method, data))
        except (ValueError, KeyError, TypeError) as exc:
            row.update(status="error", error=str(exc))
    return row


def aggregate(trials):
    """One result per pair and method. Require all repeats to finish."""
    first = trials[0]
    result = {k: first[k] for k in ("pair_id", "start", "end", "reference_s", "min_hops", "algorithm")}
    counts = Counter(t["status"] for t in trials)
    result.update(repeats=len(trials), ok_runs=counts["ok"], timeout_runs=counts["timeout"],
                  error_runs=counts["error"], status="timeout", runtime_ms=None,
                  travel_s=None, distance_m=None, hops=None, gap_pct=None, distinct_nodes=None, path="")
    if counts["error"]:
        result["status"] = "error"
    elif counts["ok"] == len(trials):
        if len({t["path"] for t in trials}) != 1:
            raise ValueError("Đường đi thay đổi giữa các lần lặp cùng thuật toán và cặp điểm.")
        result.update(status="optimal" if first["gap_pct"] == 0 else "slower",
                      runtime_ms=statistics.median(t["runtime_ms"] for t in trials))
        for key in ("travel_s", "distance_m", "hops", "gap_pct", "distinct_nodes", "path"):
            result[key] = first[key]
    return result


def summarize(results):
    for name in METHODS:
        group = [r for r in results if r["algorithm"] == name]
        counts = Counter(r["status"] for r in group)
        valid = [r for r in group if r["status"] in ("optimal", "slower")]
        times = sorted(r["runtime_ms"] for r in valid)
        yield dict(algorithm=name, pairs=len(group), completed=len(valid),
                   optimal=counts["optimal"], slower=counts["slower"],
                   timeout=counts["timeout"], error=counts["error"],
                   optimal_pct=100 * counts["optimal"] / len(group),
                   median_ms=statistics.median(times) if valid else None,
                   p95_ms=times[math.ceil(.95 * len(times)) - 1] if valid else None,
                   mean_nodes=statistics.mean(r["distinct_nodes"] for r in valid) if valid else None,
                   mean_gap_pct=statistics.mean(r["gap_pct"] for r in valid) if valid else None,
                   max_gap_pct=max((r["gap_pct"] for r in valid), default=None))


def rank_summary(results):
    """Group matched queries by zero-based Dijkstra rank, never splitting ties.

    Accept both live results and rows read back from results.csv. Each pair
    contributes its median once per method, regardless of the repeat count.
    """
    shared = {}
    for row in results:
        if row["algorithm"] in EXACT and row["status"] == "optimal":
            shared.setdefault(row["pair_id"], {})[row["algorithm"]] = row

    # The Dijkstra log includes the source (rank 0) and ends at the target.
    ordered = [(int(pair["Dijkstra"]["distinct_nodes"]) - 1, pair)
               for pair in shared.values() if len(pair) == len(EXACT)]
    ordered.sort(key=lambda item: item[0])
    if not ordered:
        return []
    # Empirical 20th, 40th, 60th, 80th and 100th percentiles (nearest rank).
    limits = sorted({ordered[(i * len(ordered) - 1) // 5][0] for i in range(1, 6)})
    summary = []
    start = 0
    for group, limit in enumerate(limits, 1):
        end = start
        while end < len(ordered) and ordered[end][0] <= limit:
            end += 1
        sample = ordered[start:end]
        for method in EXACT:
            times = [float(pair[method]["runtime_ms"]) for _, pair in sample]
            summary.append(dict(group=group, rank_min=sample[0][0], rank_max=limit,
                                pairs=len(sample), algorithm=method, median_ms=statistics.median(times)))
        start = end
    return summary


def write_csv(path, rows, fields=None):
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields or rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def write_rank_summary(out, results):
    rows = rank_summary(results)
    write_csv(out / "rank_summary.csv", rows,
              fields=("group", "rank_min", "rank_max", "pairs", "algorithm", "median_ms"))
    return rows


def run(out, graph, pairs, repeats, timeout_ms, seed):
    rng = random.Random(seed + 1)
    results = []
    runner = Runner(timeout_ms)
    try:
        with (out / "trials.csv").open("w", newline="", encoding="utf-8-sig") as f:
            writer = None
            for pair in pairs:
                runs = {a: [] for a in METHODS}
                for rep in range(1, repeats + 1):
                    order = list(METHODS)
                    rng.shuffle(order)
                    for name in order:
                        trial = run_trial(runner, graph, pair, name, rep)
                        if writer is None:
                            writer = csv.DictWriter(f, fieldnames=trial.keys())
                            writer.writeheader()
                        writer.writerow(trial)
                        runs[name].append(trial)
                f.flush()
                results.extend(aggregate(group) for group in runs.values())
                if pair["pair_id"] % 10 == 0 or pair == pairs[-1]:
                    print(f'{pair["pair_id"]}/{len(pairs)} cặp', flush=True)
    finally:
        runner.close()
    write_csv(out / "results.csv", results)
    summary = list(summarize(results))
    write_csv(out / "summary.csv", summary)
    return summary, write_rank_summary(out, results)


def main():
    parser = argparse.ArgumentParser(description="So sánh 10 thuật toán trên mạng đường Trúc Bạch.")
    parser.add_argument("--pairs", type=int, default=100, help="Số cặp có đường nối (mặc định 100)")
    parser.add_argument("--seed", type=int, default=42, help="Hạt giống chọn cặp (mặc định 42)")
    parser.add_argument("--repeats", type=int, default=3, help="Số vòng đo cho mỗi cặp (mặc định 3)")
    parser.add_argument("--timeout-ms", type=int, default=100, help="Thời hạn cho một lượt, ms (mặc định 100)")
    parser.add_argument("--output", type=Path, help="Thư mục mới để ghi kết quả")
    parser.add_argument("--no-charts", action="store_true", help="Chỉ xuất dữ liệu")
    args = parser.parse_args()
    if min(args.pairs, args.repeats, args.timeout_ms) < 1:
        parser.error("Số cặp, số lần lặp và thời hạn phải lớn hơn 0.")
    started = datetime.now().astimezone()
    out = (args.output or ROOT / "benchmark/output" / started.strftime("%Y%m%d-%H%M%S")).resolve()
    os.chdir(ROOT)  # The application opens its CSVs relative to the project root.
    import networkx as nx
    import app

    graph = load_reference()
    pairs = sample_pairs(graph, args.pairs, args.seed)
    if out.exists():
        parser.error(f"Thư mục đã tồn tại, chọn tên mới để giữ kết quả cũ: {out}")
    out.mkdir(parents=True)
    print(f"Kết quả: {out}", flush=True)
    write_csv(out / "pairs.csv", pairs)
    try:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True,
                                         stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        commit = None
    metadata = dict(started=started.isoformat(), git_head=commit, python=platform.python_version(),
                    networkx=nx.__version__, platform=platform.system(), seed=args.seed,
                    pairs=args.pairs, repeats=args.repeats, timeout_ms=args.timeout_ms,
                    nodes=len(graph), directed_edges=graph.number_of_edges(), scenario="base",
                    speed_mps=app.DEFAULT_SPEED_MPS, wbae_weight=app.WBAE_WEIGHT,
                    data_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                 for p in sorted((ROOT / "data/fileCsv").glob("*.csv"))})
    (out / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    summary, ranks = run(out, graph, pairs, args.repeats, args.timeout_ms, args.seed)
    for r in summary:
        print(f'{r["algorithm"]:23} tối ưu {r["optimal"]:3}/{r["pairs"]}, '
              f'quá hạn {r["timeout"]:3}, lỗi {r["error"]:3}')
    if not args.no_charts:
        from benchmark.charts import render
        try:
            render(out, ranks)
        except ModuleNotFoundError as exc:
            raise SystemExit(
                f"Đã lưu CSV. Thiếu {exc.name} để vẽ biểu đồ. Cài requirements.txt rồi chạy "
                f'python -m benchmark.charts "{out}"'
            ) from exc
        print(f"Báo cáo: {out / 'report.html'}")
    if any(r["error"] for r in summary):
        raise SystemExit("Có kết quả lỗi. Xem cột error trong trials.csv.")


if __name__ == "__main__":
    main()
