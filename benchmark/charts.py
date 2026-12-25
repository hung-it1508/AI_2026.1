"""Rebuild the Vietnamese figures and offline report from one saved run."""
import argparse
import base64
import csv
import hashlib
import json
import math
from pathlib import Path

INK, SUB, GRID = "#132d43", "#445d72", "#d9e1e8"
RED, TEAL, GOLD, BLUE, SLATE = "#b71937", "#007568", "#f5b544", "#23599b", "#586c82"


def fmt(value, digits=0):
    return f"{value:.{digits}f}".replace(".", ",") if value is not None else "–"


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def frame(plt, meta, num, title, note):
    fig = plt.figure(figsize=(14.4, 8.1), facecolor="white")
    fig.text(.045, .935, f"TRÚC BẠCH     /     {num:02d}", fontsize=12, weight="bold", color=RED)
    fig.text(.955, .935, f"{meta['pairs']} cặp điểm     ·     {meta['repeats']} lượt/cặp     ·     "
             f"{meta['timeout_ms']} ms/lượt", ha="right", fontsize=12, color=SUB)
    fig.text(.045, .85, title, fontsize=24, weight="bold", color=INK)
    fig.text(.045, .045, note, fontsize=12, color=SUB)
    return fig


def rows_axis(fig, rows, right=.80):
    ax = fig.add_axes([.243, .147, right-.243, .594])
    ax.set_yticks(range(len(rows)), [r["algorithm"] for r in rows], fontsize=13)
    ax.set_ylim(len(rows)-.5, -.5)
    ax.tick_params(length=0, pad=10)
    ax.tick_params(axis="y", colors=INK)
    ax.tick_params(axis="x", colors=SUB, labelsize=11)
    ax.grid(axis="x", color=GRID, linewidth=.9)
    ax.set_axisbelow(True)
    return ax


def table_column(fig, rows, x, title, labels, color=INK):
    fig.text(x, .77, title, ha="right", fontsize=11.5, weight="bold", color=SUB)
    for i, label in enumerate(labels):
        y = .741 - .594 * (i + .5) / len(rows)
        fig.text(x, y, label, va="center", ha="right", fontsize=12.5, weight="bold", color=color)


def outcomes(plt, meta, summary):
    from matplotlib.patches import Patch

    fig = frame(plt, meta, 1, "Mỗi thuật toán tìm được tuyến tối ưu cho bao nhiêu cặp?",
                "Mỗi cặp chỉ được tính đạt khi tất cả các lượt đều hoàn tất và có chi phí bằng mốc NetworkX.")
    rows = sorted(summary, key=lambda r: -r["optimal"])
    ax = rows_axis(fig, rows, .848)
    ax.set_xlim(0, 100)
    ax.set_xticks(range(0, 101, 20), [f"{x}%" for x in range(0, 101, 20)])
    legend = []
    offsets = [0.] * len(rows)
    for key, label, color in [("optimal","Tối ưu",TEAL), ("slower","Đi lâu hơn",GOLD),
                              ("timeout","Quá hạn",SLATE), ("error","Lỗi",RED)]:
        if key == "error" and not any(row[key] for row in rows):
            continue
        legend.append(Patch(color=color, label=label))
        for i, row in enumerate(rows):
            width = 100 * row[key] / row["pairs"]
            ax.barh(i, width, height=.665, left=offsets[i], color=color)
            if width >= 8:
                ax.text(offsets[i]+width/2, i, str(row[key]), va="center", ha="center",
                        fontsize=12, weight="bold", color=INK if key == "slower" else "white")
            offsets[i] += width
    fig.legend(handles=legend, frameon=False, loc="center left", bbox_to_anchor=(.036,.775),
               ncol=len(legend), fontsize=12, handlelength=1, handletextpad=.55)
    table_column(fig, rows, .951, "Tối ưu", [fmt(r["optimal_pct"],1)+"%" for r in rows], TEAL)
    return fig


def measurements(plt, meta, summary, timing):
    key = "median_ms" if timing else "mean_nodes"
    rows = sorted(summary, key=lambda r: (r["completed"] < r["pairs"],
                                         r[key] if r[key] is not None else math.inf))
    fig = frame(plt, meta, 2 if timing else 3,
                "Thời gian máy chủ tìm tuyến" if timing else "Số nút phân biệt đã xét khi tìm đường",
                "Chỉ tính các cặp hoàn tất đủ lượt. Các dòng màu xám có ít mẫu hơn và được đặt riêng ở cuối bảng.")
    ax = rows_axis(fig, rows, .675 if timing else .738)
    if timing:
        subtitle = "Đơn vị ms, trục logarit. Chấm tròn là trung vị, đầu vạch bên phải là phân vị 95 (P95)."
        ax.set_xscale("log")
        ax.xaxis.set_major_formatter(lambda x, _: f"{x:g}".replace(".", ","))
        ax.minorticks_off()
        lo = .8 * min((r[key] for r in rows if r[key]), default=.1)
        hi = 1.2 * max((r["p95_ms"] for r in rows if r["p95_ms"]), default=1)
        ticks = [n * 10.0**k for k in range(math.floor(math.log10(lo)), math.ceil(math.log10(hi))+1)
                 for n in (1, 3) if lo <= n * 10.0**k <= hi]
        if 2 <= len(ticks) <= 8:
            ax.set_xticks(ticks)
        ax.set_xlim(lo, hi)
        table_column(fig, rows, .765, "Trung vị", [fmt(r[key],3) for r in rows])
        table_column(fig, rows, .849, "P95", [fmt(r["p95_ms"],3) for r in rows])
    else:
        subtitle = "Tính trung bình trên các cặp hoàn tất. Một nút được xét từ cả hai hướng vẫn chỉ tính một lần."
        ax.set_xlim(0, 1.06 * max((r[key] for r in rows if r[key]), default=1))
        table_column(fig, rows, .84, "Số nút TB", [fmt(r[key],2) for r in rows])
    fig.text(.045,.777,subtitle,fontsize=12,color=SUB)
    table_column(fig, rows,.952,"Số cặp",[f'{r["completed"]}/{r["pairs"]}' for r in rows])
    for i, row in enumerate(rows):
        if not row["completed"]:
            continue
        color = BLUE if timing else TEAL
        if row["completed"] < row["pairs"]:
            color = SLATE
        if timing:
            ax.hlines(i,row[key],row["p95_ms"],color=color,linewidth=2.5)
            ax.plot(row["p95_ms"],i,"|",ms=11,mew=2.2,color=color)
            ax.plot(row[key],i,"o",ms=9,color=color)
        else:
            ax.barh(i,row[key],height=.57,color=color)
    return fig


def paired(plt, meta, results):
    paired_rows = {}
    for r in results:
        if r["algorithm"] in ("A*", "BAE*") and r["runtime_ms"]:
            paired_rows.setdefault(r["pair_id"], {})[r["algorithm"]] = r
    pairs = [p for p in paired_rows.values() if len(p)==2]
    fig = frame(plt, meta, 4, "A* và BAE* trên cùng cặp điểm",
                "Mỗi chấm là một cặp mà cả hai thuật toán đều hoàn tất. Chấm dưới đường chéo có giá trị BAE* thấp hơn.")
    for left, field, label, verb, color in [(.092,"distinct_nodes","Số nút đã xét","xét ít nút hơn",TEAL),
                                             (.577,"runtime_ms","Thời gian tính (ms)","tính nhanh hơn",BLUE)]:
        ax = fig.add_axes([left,.195,.365,.485])
        x = [float(p["A*"][field]) for p in pairs]
        y = [float(p["BAE*"][field]) for p in pairs]
        better = sum(b<a for a,b in zip(x,y))
        fig.text(left, .771, label, fontsize=16, weight="bold", color=INK)
        fig.text(left, .717, f"BAE* {verb} ở {better}/{len(pairs)} cặp." if pairs else "Chưa có cặp chung.",
                 fontsize=13,color=color,weight="bold")
        lim = 1.07 * max(x+y, default=1)
        ax.set(xlim=(0,lim),ylim=(0,lim),xlabel="A*",ylabel="BAE*")
        ax.plot([0,lim],[0,lim],ls="--",color=SLATE,lw=1.2)
        ax.scatter(x,y,s=45,color=color,alpha=.76,edgecolor="white",linewidth=.5)
        ax.set_axisbelow(True)
        ax.grid(color=GRID,linewidth=.85)
        ax.tick_params(length=0,pad=7,labelsize=11,colors=SUB)
        for axis in (ax.xaxis,ax.yaxis):
            axis.set_major_formatter(lambda n,_: f"{n:g}".replace(".",","))
    return fig


def rank_chart(plt, meta, ranks):
    """Compare only the five exact implementations on a common sample."""
    groups = [r for r in ranks if r["algorithm"] == "Dijkstra"]
    count = sum(r["pairs"] for r in groups)
    fig = frame(plt, meta, 5, "Thời gian tìm đường theo hạng Dijkstra",
                f"Chỉ xét {count}/{meta['pairs']} cặp mà cả 5 thuật toán đều trả về tuyến tối ưu. "
                "Số bên phải là thời gian trung vị của nhóm cuối (ms)." if count else
                "Xem tình trạng quá hạn và lỗi trong bảng kết quả.")
    fig.text(.045, .777, "Hạng là số nút Dijkstra đã xét trước khi xét đích. Nút xuất phát có hạng 0.",
             fontsize=13, color=SUB)
    if not groups:
        fig.text(.5, .45, "Chưa có cặp nào đủ kết quả của cả 5 thuật toán.",
                 ha="center", fontsize=16, color=INK)
        return fig
    ax = fig.add_axes([.100, .205, .59, .51])
    labels = []
    for r in groups:
        span = str(r["rank_min"]) if r["rank_min"] == r["rank_max"] else f'{r["rank_min"]}–{r["rank_max"]}'
        labels.append(f'{span}\n{r["pairs"]} cặp')
    ax.set_xticks(range(len(groups)), labels)
    ax.set_xlabel("Nhóm hạng Dijkstra", labelpad=10)
    ax.set_ylabel("Thời gian tính trung vị (ms)", labelpad=12)
    ax.tick_params(length=0, pad=9, labelsize=12, colors=SUB)
    ax.grid(axis="y", color=GRID)
    ax.set_axisbelow(True)
    times = [r["median_ms"] for r in ranks]
    low, high = 0, 1.1 * max(times) or 1
    if min(times) > 0 and max(times) > 10 * min(times):
        low, high = .72 * min(times), 1.23 * max(times)
        ax.set_yscale("log")
        ax.set_ylabel("Trung vị (ms, thang logarit)")
        ax.set_yticks([n * 10.0**k for k in range(math.floor(math.log10(low)), math.ceil(math.log10(high))+1)
                       for n in (1, 2, 5) if low <= n * 10.0**k <= high])
        ax.minorticks_off()
    ax.yaxis.set_major_formatter(lambda x, _: f"{x:g}".replace(".", ","))
    ax.set(xlim=(-.1, len(groups)-.9), ylim=(low, high))
    ends = []
    for name, label, color, marker in [
        ("Dijkstra", "Dijkstra", SLATE, "s"), ("BAE*", "BAE*", BLUE, "D"),
        ("Bidirectional Dijkstra", "Dijkstra hai chiều", "#a05a00", "^"),
        ("UCS", "UCS", TEAL, "v"), ("A*", "A*", RED, "o"),
    ]:
        y = [r["median_ms"] for r in ranks if r["algorithm"] == name]
        ax.plot(range(len(groups)), y, lw=2.7, marker=marker, ms=9, color=color,
                markeredgecolor="white", markeredgewidth=.9)
        ends.append((y[-1], label, color))

    # Leave room for labels even when two curves finish almost together.
    previous = -.09
    for i, (value, label, color) in enumerate(sorted(ends)):
        y_fraction = ax.transAxes.inverted().transform(ax.transData.transform((0, value)))[1]
        center = min(.98 - (len(ends)-1-i)*.095, max(previous+.095, y_fraction))
        previous = center
        ax.annotate("", xy=(len(groups)-1, value), xytext=(1.07, center),
                    textcoords="axes fraction", arrowprops=dict(arrowstyle="-", color=color,
                    lw=1.2, shrinkB=6, alpha=.75))
        ax.text(1.085, center, label, transform=ax.transAxes, color=color,
                fontsize=12.5, va="center", weight="bold")
        ax.text(1.44, center, fmt(value, 3), transform=ax.transAxes, color=color,
                fontsize=12.5, va="center", weight="bold", ha="right")
    return fig


def map_data(meta):
    """Only draw route IDs on the exact graph used for the experiment."""
    directory = Path(__file__).resolve().parents[1] / "data/fileCsv"
    for name in ("nodes.csv", "adj_list_with_weights.csv"):
        f = directory / name
        if not f.exists() or hashlib.sha256(f.read_bytes()).hexdigest() != meta["data_sha256"][name]:
            return None
    nodes = {r["node_id"]: [float(r["x"]), float(r["y"])] for r in read_csv(directory / "nodes.csv")}
    roads = [[int(r["node_id"]), v] for r in read_csv(directory / "adj_list_with_weights.csv")
             for v, _ in json.loads(r["neighbors_with_weights"])]
    return {"nodes": nodes, "roads": roads}


def render(out, ranks=None):
    import tempfile
    import os
    os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "trucbach-matplotlib"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    meta = json.loads((out/"metadata.json").read_text(encoding="utf-8"))
    summary = read_csv(out/"summary.csv")
    results = read_csv(out/"results.csv")
    if ranks is None:
        if __package__:
            from .benchmark import write_rank_summary
        else:
            from benchmark import write_rank_summary
        ranks = write_rank_summary(out, results)
    for r in summary:
        for k in r.keys() - {"algorithm"}:
            if k in {"pairs","optimal","slower","timeout","error","completed"}:
                r[k] = int(r[k])
            else:
                r[k] = float(r[k]) if r[k] else None
    folder = out/"charts"
    folder.mkdir(exist_ok=True)
    images = []
    with plt.rc_context({"font.family":"DejaVu Sans","axes.spines.top":False,
                         "axes.spines.right":False, "axes.spines.bottom":False,
                         "axes.spines.left":False,"axes.labelsize":13,"axes.labelcolor":INK}):
        for name, fig in [
            ("01-ket-qua", outcomes(plt,meta,summary)),
            ("02-thoi-gian", measurements(plt,meta,summary,True)),
            ("03-so-nut", measurements(plt,meta,summary,False)),
            ("04-doi-chieu", paired(plt,meta,results)),
            ("05-hang-dijkstra", rank_chart(plt,meta,ranks))
        ]:
            path = folder / (name + ".png")
            fig.savefig(path, dpi=150)
            plt.close(fig)
            images.append(base64.b64encode(path.read_bytes()).decode("ascii"))
    report = Path(__file__).with_name("report.html").read_text(encoding="utf-8")
    data = json.dumps(dict(meta=meta,summary=summary,results=results,ranks=ranks,
                           images=images,geometry=map_data(meta)),
                      ensure_ascii=False).replace("<", r"\u003c")
    (out/"report.html").write_text(report.replace("/*BENCHMARK_DATA*/null",data),encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Vẽ lại biểu đồ từ kết quả đã lưu.")
    parser.add_argument("output", type=Path)
    render(parser.parse_args().output)
