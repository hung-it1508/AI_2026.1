import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from html.parser import HTMLParser

import networkx as nx

from benchmark.benchmark import (
    EXACT, METHODS, Runner, aggregate, load_reference, rank_summary, run_trial,
    sample_pairs, summarize, validate, write_csv, write_rank_summary,
)


class BenchmarkTest(unittest.TestCase):
    def setUp(self):
        self.graph = nx.DiGraph()
        for u, v, seconds in [(0, 1, 1), (1, 2, 2), (0, 2, 4)]:
            self.graph.add_edge(u, v, seconds=seconds, meters=4.17 * seconds)
        self.pair = dict(pair_id=1, start=0, end=2, reference_s=3, min_hops=1)
        self.data = dict(path=[0, 2], cost_with_factors=4, real_distance=16.68,
                         explored_nodes=[0, 1, 1, 2], runtime_ms=.2)

    def test_list_matches_the_web_app(self):
        class Options(HTMLParser):
            inside = False

            def handle_starttag(self, tag, attrs):
                if tag == "select":
                    self.inside = dict(attrs).get("id") == "algorithmSelect"
                if self.inside and tag == "option":
                    names.append(dict(attrs)["value"])

            def handle_endtag(self, tag):
                if tag == "select":
                    self.inside = False

        names = []
        Options().feed((Path(__file__).parents[1] / "index.html").read_text(encoding="utf-8"))
        self.assertCountEqual(names, METHODS.values())

    def test_same_directed_sample_for_same_seed(self):
        pairs = sample_pairs(self.graph, 3, 42)
        self.assertEqual(pairs, sample_pairs(self.graph, 3, 42))
        self.assertEqual({(p["start"], p["end"]) for p in pairs}, {(0, 1), (1, 2), (0, 2)})
        point = next(p for p in pairs if (p["start"], p["end"]) == (0, 2))
        self.assertEqual(point["reference_s"], 3)
        self.assertEqual(point["min_hops"], 1)
        with self.assertRaises(ValueError):
            sample_pairs(self.graph, 4, 42)

    def test_different_objectives(self):
        result = validate(self.graph, self.pair, "BFS", self.data)
        self.assertAlmostEqual(result["gap_pct"], 100 / 3)
        self.assertEqual(result["distinct_nodes"], 3)
        for method in ("Dijkstra", "BAE*", "WBAE*"):
            with self.subTest(method=method), self.assertRaises(ValueError):
                validate(self.graph, self.pair, method, self.data)
        for path in ([0, 2, 1], [0, 1, 0, 2], [0, 5, 2]):
            with self.subTest(path=path), self.assertRaises(ValueError):
                validate(self.graph, self.pair, "DFS", dict(self.data, path=path))

    def test_timeout_never_becomes_a_fast_or_optimal_run(self):
        with patch.object(Runner, "call", side_effect=[("ok", self.data), ("timeout", {}),
                                                      ("error", {"error": "bad data"})]):
            ok, timeout, error = [run_trial(Runner(100), self.graph, self.pair, "BFS", k)
                                  for k in (1, 2, 3)]
        partial = aggregate([ok, timeout])
        self.assertEqual(partial["status"], "timeout")
        self.assertEqual(partial["ok_runs"], 1)
        self.assertIsNone(partial["runtime_ms"])
        bad = aggregate([ok, timeout, error])
        self.assertEqual(bad["status"], "error")
        valid = aggregate([ok, dict(ok, runtime_ms=1.0), dict(ok, runtime_ms=.3)])
        self.assertEqual(valid["runtime_ms"], .3)
        rows = [dict(partial, algorithm=name) for name in METHODS] + [valid, bad]
        stats = {row["algorithm"]: row for row in summarize(rows)}
        self.assertEqual(stats["BFS"]["completed"], 1)
        self.assertEqual(stats["BFS"]["pairs"], 3)
        self.assertEqual(stats["BFS"]["median_ms"], .3)
        self.assertIsNone(stats["IDDFS"]["p95_ms"])
        self.assertIsNone(stats["IDDFS"]["mean_gap_pct"])

    def test_search_watchdog_restarts_after_timeout(self):
        runner = Runner(10)
        try:
            # This pair needs at least 124 edges on the offline snapshot.
            failed = runner.call({"start": 1225, "end": 972}, "IDDFS")
            self.assertEqual(failed, ("timeout", {}))
            self.assertIsNone(runner.proc)
            runner.timeout_ms = 2000
            status, data = runner.call({"start": 3, "end": 2}, "Dijkstra")
            self.assertEqual(status, "ok")
            self.assertEqual(data["path"][0], 3)
        finally:
            runner.close()

    def test_rank_uses_matched_pairs_and_zero_based_settlement_order(self):
        rows = [dict(pair_id=str(i), algorithm=method, status="optimal",
                     distinct_nodes=str(i + 1) if method == "Dijkstra" else "2",
                     runtime_ms=str(i + j))
                for i in range(1, 102) for j, method in enumerate(EXACT)]
        rows[-1].update(status="timeout", runtime_ms="", distinct_nodes="")
        groups = rank_summary(reversed(rows))
        self.assertEqual(len(groups), 25)
        for row in groups:
            last = 20 * row["group"]
            self.assertEqual((row["rank_min"], row["rank_max"], row["pairs"]), (last-19, last, 20))
            self.assertEqual(row["median_ms"], last - 9.5 + EXACT.index(row["algorithm"]))

    def test_tied_ranks_and_missing_methods(self):
        rows = [dict(pair_id=i, algorithm=method, status="optimal",
                     distinct_nodes=2, runtime_ms=i) for i in (1, 2, 3) for method in EXACT]
        self.assertEqual(len(rank_summary(rows)), len(EXACT))
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            missing = [r for r in rows if r["algorithm"] != "A*"]
            self.assertEqual(write_rank_summary(output, missing), [])
            with (output / "rank_summary.csv").open(encoding="utf-8-sig") as f:
                self.assertEqual(next(csv.reader(f))[-1], "median_ms")
                self.assertEqual(f.read(), "")

    def test_one_application_query_per_method(self):
        graph = load_reference()
        pair = dict(pair_id=1, start=3, end=2,
                    reference_s=nx.dijkstra_path_length(graph, 3, 2, "seconds"),
                    min_hops=nx.shortest_path_length(graph, 3, 2))
        runner = Runner(2000)
        try:
            trials = [run_trial(runner, graph, pair, name, 1) for name in METHODS]
        finally:
            runner.close()
        self.assertEqual(len(trials), 10)
        self.assertTrue(all(t["status"] == "ok" for t in trials))
        results = [aggregate([t]) for t in trials]
        distances = nx.single_source_dijkstra_path_length(graph, pair["start"], weight="seconds")
        settled = sorted(distances, key=lambda v: (distances[v], v))
        self.assertEqual(rank_summary(results)[0]["rank_min"], settled.index(pair["end"]))
        summaries = list(summarize(results))
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "summary.csv"
            write_csv(output, summaries)
            with output.open(encoding="utf-8-sig", newline="") as f:
                self.assertEqual([r["algorithm"] for r in csv.DictReader(f)], list(METHODS))
