# 🧠 AI Smart Pathfinding Web App
This project is a web-based smart pathfinding application built with Flask (Python backend) and HTML/CSS/JavaScript (frontend). It visualizes various graph search algorithms (like A*, Dijkstra, BFS, etc.) and allows interactive simulation on a custom graph or map.

## 🚀 Features
- Visualizes pathfinding using algorithms:

  - A*

  - Dijkstra

  - BFS
    
  - DFS

  - Greedy Best-First Search

  - Uniform Cost Search

  - Iterative Deepening Search

  - Bidirectional Dijkstra 2025

  - BAE*

  - WBAE* 2026 (W = 1.10, λ = 1)

- Admin controls for creating blocked roads, simulating traffic, etc.

- Extendable and modular code structure

## Road data

Routing uses a local [OpenStreetMap](https://www.openstreetmap.org/copyright) snapshot for Trúc Bạch. See [the data guide](getdata/README.md) for the source query, offline rebuild and validation steps. Background tiles and address lookup still require internet access.

## 🌐 Demo

- You can try the **PathFinder** demo Front-end online at: [PathFinder](https://ai-2026-1-3f1y.onrender.com/)
  
- Video demo **PathFinder** for your reference: [VideoDemo](https://www.youtube.com/watch?v=8NypaoHDafA)

## 🗂️ Project Structure

```text
AI_2026.1/
├── algorithm/                        # 10 pathfinding algorithms
│   ├── a_star.py
│   ├── bfs.py
│   ├── bidirectional.py              # Bidirectional Dijkstra, BAE* and WBAE*
│   ├── dfs.py
│   ├── dijkstra.py
│   ├── greedy_best_first.py
│   ├── iterative_deepening_dfs.py
│   └── uniform_cost_search.py
├── benchmark/                        # Offline experiments and reports
│   ├── __init__.py
│   ├── __main__.py
│   ├── benchmark.py
│   ├── charts.py
│   ├── report.html                   # HTML report template
│   └── README.md
├── data/
│   ├── raw/truc_bach_osm.json        # OpenStreetMap snapshot
│   ├── truc_bach_boundary.geojson    # Study area boundary
│   ├── fileCsv/                      # Graph and coordinates for Python
│   │   ├── adj_list.csv
│   │   ├── adj_list_with_weights.csv
│   │   ├── nodes.csv
│   │   └── nodes_latlon.csv
│   └── fileJs/                       # Graph and coordinates for the browser
│       ├── adj_list.js
│       ├── adj_list_with_weights.js
│       └── nodes.js
├── getdata/                          # Road graph preparation
│   ├── adj_list_with_weights.py
│   ├── checkvisualize.py
│   ├── datalatlon.py
│   ├── laydulieunode.py
│   └── README.md
├── tests/                            # Data, routing and benchmark tests
│   ├── test_benchmark.py
│   ├── test_bidirectional.py
│   ├── test_map_data.py
│   └── test_routing.py
├── ui/
│   ├── css/
│   │   ├── favicon.png
│   │   └── styles.css
│   └── js/
│       ├── comparison.js             # Algorithm comparison table
│       └── main.js                   # Map, route display and traffic controls
├── app.py                            # Flask server and routing API
├── index.html                        # Web interface
├── requirements.txt                  # Python dependencies
├── run.ps1                           # Windows launcher
├── .gitignore
└── README.md
```

## ⚙️ How to Run

- Open a terminal or PowerShell, navigate to your project directory.

- Run the following command to start the app:
  
```powershell
.\run.ps1
```

Alternatively, install the dependencies from `requirements.txt` and run `python app.py`.
Open http://127.0.0.1:5000/ so the page and the routing API share the same Flask server.

## Comparing routes

Choose two points and click **So sánh thuật toán**. By default the comparison runs eight
algorithms sequentially on one snapshot of the endpoints and road restrictions. Check
**Thêm DFS và IDDFS** to include the two original path-based searches. These can take
a very long time. **Dừng chờ** stops the browser from waiting and sending further queries.
A running Flask request may continue. **Xem** shows a computed path without rerunning it.

- **Travel time** is the sum of adjusted edge weights in seconds. The percentage
  compares it with Dijkstra on the same graph. BFS and IDDFS minimize hops.
- **Runtime** is one server measurement in milliseconds, including reverse graph
  construction when applicable. It excludes filtering common to all methods,
  network latency and rendering. Repeat measurements before drawing conclusions.
- **Vertices** counts distinct IDs reported across both directions. Repeated visits
  in DFS or IDDFS do not increase this count.

All three bidirectional searches use incoming edges for the backward pass after
applying one-way rules, closures and delays. Bidirectional Dijkstra alternates one
edge at a time as in [Haeupler et al., SOSA 2025, Algorithm 2](https://arxiv.org/abs/2410.14638).
BAE* and WBAE* use consistent straight-line travel-time bounds in both directions
and the priorities and stopping rules in [Shperberg et al., AAAI 2026, sections 3–4](https://arxiv.org/abs/2511.10272).
BAE* uses W = λ = 1 for exact search. WBAE* uses W = 1.10 and λ = 1, so the returned
travel cost may exceed the optimum by up to 10%. This bound relies on consistency.
If faster edges are added, recheck the speed bound used by the heuristic.

Run `python -m unittest discover -s tests -v` from the project root.

## Thử nghiệm tự động trên 100 cặp điểm

Chương trình so sánh **10 thuật toán trên cùng 100 cặp điểm có đường đi** ở Trúc Bạch.
Mỗi thuật toán chạy 3 lượt cho mỗi cặp, tổng cộng **3.000 lượt**. Mỗi lượt có giới hạn
100 ms. Chương trình dùng bản đồ có sẵn, không thêm sự cố giao thông. Bạn có thể chạy
thử nghiệm mà không cần mở ứng dụng web.

### 1. Chạy thử nghiệm

Mở terminal tại thư mục `AI_2026.1` chứa `app.py`. Nếu đã kích hoạt môi trường ảo
và cài đủ thư viện, chỉ cần chạy `python -m benchmark`.

Khi cài lần đầu, chọn nhóm lệnh phù hợp bên dưới. Bỏ qua dòng đầu nếu đã có `.venv`.

**Windows (PowerShell)**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m benchmark
```

**Linux hoặc macOS**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m benchmark
```

Để thử nhanh với 10 cặp hoặc tăng lên 500 cặp, thêm `--pairs 10` hoặc
`--pairs 500` vào cuối lệnh chạy thử nghiệm.

### 2. Xem và đối chiếu kết quả

Sau khi chạy xong, mở đường dẫn **`report.html`** mà terminal in ra. Mỗi lần chạy
tạo một thư mục riêng trong `benchmark/output/`. Git bỏ qua thư mục này.

| Muốn xem | Mở tệp |
|---|---|
| Bảng so sánh, biểu đồ và tuyến đường của từng cặp | `report.html` trong trình duyệt |
| Bảng tổng hợp 10 thuật toán để đưa vào báo cáo | `summary.csv` trong Excel hoặc Google Sheets |
| Kết quả từng cặp và từng lượt chạy, kể cả lượt quá hạn | `results.csv` và `trials.csv` |
| Hai biểu đồ dùng trong phần thực nghiệm trên slide | `charts/05-hang-dijkstra.png` và `charts/04-doi-chieu.png` |

Dijkstra là mốc so sánh. NetworkX kiểm tra độc lập thời gian di chuyển nhỏ nhất.
Một cặp chỉ được tính là **đúng hạn** khi cả 3 lượt đều trả về tuyến hợp lệ trong
giới hạn. Khi so sánh tốc độ, hãy kiểm tra các thuật toán có hoàn tất trên cùng
tập cặp điểm hay không.

Xem [hướng dẫn thực nghiệm](benchmark/README.md) để đọc các cột CSV, thay đổi
tham số và vẽ lại biểu đồ từ dữ liệu đã lưu.

## 🛠️ Add New Algorithms
- To add a new search algorithm:

  - Create a new .py file inside the algorithm/ directory.

  - Follow the input/output format as shown in existing algorithms.

  - Register your algorithm in app.py where routing is handled.

## 📧 Contact

For any questions, feel free to reach out to the project team members:

- **Project Members**:
  - Dương Đình Hưng 
  - Phạm Hùng Cường
  - Nguyễn Đức Lâm
  - Cao Hữu Phúc
  - Trần Bá Dân

If you'd like to report bugs, suggest features, or contribute, please open an issue on the [Project_AI_20261](https://github.com/hung-it1508/AI_2026.1).
