# So sánh 10 thuật toán trên mạng đường Trúc Bạch

Chạy từ thư mục gốc `AI_2026.1` trong môi trường đã cài các thư viện ở `requirements.txt`. Nếu chưa có môi trường ảo, xem [cách cài đặt trên Windows, Linux và macOS](../README.md#1-chạy-thử-nghiệm).

```bash
python -m benchmark
```

Trên máy Linux có sẵn môi trường ảo của dự án, có thể dùng `.venv/bin/python3 -m benchmark`. Trên Windows, dùng `.venv\Scripts\python.exe -m benchmark`. Chương trình dùng dữ liệu cục bộ và gọi trực tiếp ứng dụng Flask bằng test client. Không cần bật máy chủ hay tải lại bản đồ.

Mỗi lần chạy tạo một thư mục mới dưới `benchmark/output/`. Mở **`report.html` trong thư mục kết quả** để chọn biểu đồ, sắp xếp kết quả và đối chiếu lộ trình từng cặp với Dijkstra. Có thể gửi riêng tệp HTML này cho các thành viên trong nhóm. Tệp `benchmark/report.html` ở thư mục mã nguồn chỉ là mẫu để tạo báo cáo.

## Đầu ra mặc định

| Tệp | Nội dung |
|---|---|
| `summary.csv` | 10 dòng, mỗi thuật toán một dòng |
| `rank_summary.csv` | Thời gian trung vị của 5 thuật toán tìm đường tối ưu theo nhóm hạng Dijkstra |
| `results.csv` | 1.000 dòng, mỗi dòng là kết quả của một thuật toán trên một cặp điểm |
| `trials.csv` | 3.000 dòng, theo đúng thứ tự đo, gồm cả các lượt quá hạn hoặc lỗi |
| `pairs.csv` | 100 cặp có hướng, chi phí tối ưu tính bằng giây và số cạnh tối thiểu |
| `metadata.json` | Phiên bản mã nguồn, mã kiểm tra các tệp dữ liệu, seed, tham số và môi trường |
| `charts/` | Hai hình chính về tỷ lệ tối ưu và thời gian theo hạng Dijkstra. Ba hình bổ sung về trung vị và P95, số nút, đối chiếu A* với BAE* |

Các tệp CSV dùng UTF-8 có BOM, dấu phẩy phân cách cột và dấu chấm thập phân. Nếu Excel mở tất cả vào một cột, nhập từ **Data → From Text/CSV** rồi chọn dấu phẩy.

## Lập bảng so sánh như trên slide

Mở `summary.csv`, giữ cột `algorithm` làm tên thuật toán và lấy 5 cột sau.

| Cột CSV | Tiêu chí | Cách đọc |
|---|---|---|
| `completed` | Đúng hạn (cặp) | Số cặp hoàn tất hợp lệ trong tất cả các lượt |
| `optimal` | Tối ưu (cặp) | Số cặp đúng hạn có thời gian di chuyển bằng mức thấp nhất |
| `mean_gap_pct` | Độ lệch trung bình (%) | Thời gian di chuyển tăng trung bình bao nhiêu phần trăm so với tối ưu |
| `median_ms` | Thời gian tính trung vị (ms) | Thời gian máy tính tìm tuyến, lấy trung vị theo từng cặp rồi lấy trung vị trên các cặp |
| `mean_nodes` | Số nút đã xét trung bình | Mỗi nút chỉ được đếm một lần trong một truy vấn |

Sắp xếp `optimal` giảm dần, sau đó `median_ms` tăng dần. Ba cột cuối chỉ tính trên các cặp đúng hạn.
Giá trị `mean_gap_pct` đã nhân 100. Ví dụ, `0.13` trong CSV nghĩa là 0,13%. Nếu dùng định dạng phần trăm trong bảng tính, hãy chia giá trị cho 100 trước.

Hai biểu đồ trên slide dùng dữ liệu của cùng lần chạy. `05-hang-dijkstra.png` dùng số liệu theo nhóm trong `rank_summary.csv`. Trong `04-doi-chieu.png`, mỗi chấm ứng với một cặp trong `results.csv`. Trục ngang là A*, trục dọc là BAE*. Chấm dưới đường chéo nghĩa là BAE* có giá trị thấp hơn A* ở cặp đó.

## Đọc kết quả

1. **Thuật toán có trả về tuyến tối ưu đúng hạn không?** Hình `01-ket-qua.png` phân loại toàn bộ cặp theo thời gian di chuyển của tuyến. BFS và IDDFS tìm đường ít cạnh nhất nên có thể cho thời gian di chuyển cao hơn tối ưu.
2. **Khi Dijkstra phải xét nhiều nút hơn, thời gian tính thay đổi ra sao?** Hình `05-hang-dijkstra.png` so sánh Dijkstra, UCS, A*, Dijkstra hai chiều và BAE* trên cùng những cặp mà cả năm đều hoàn tất và đạt chi phí tối ưu. Năm phương pháp này đều hướng tới lời giải tối ưu theo trọng số. Dijkstra và UCS cùng ưu tiên chi phí tích lũy nhỏ nhất, nhưng dùng cấu trúc dữ liệu khác nhau trong dự án.
3. **Đổi chất lượng lấy tốc độ có lợi không?** Dùng bảng `summary.csv` để đối chiếu WBAE* với BAE* về số nút, thời gian tính và độ lệch trung bình, lớn nhất. Báo cáo cả số cặp quá hạn.

Theo [Sanders và Schultes, phần Locality](https://turing.iem.thm.de/routeplanning/hwy/esaHwyHierarchies.pdf#page=3), hạng của đích là số nút Dijkstra đã chốt trước đích. [Hàm Dijkstra của nhóm](../algorithm/dijkstra.py) ghi cả nguồn và đích, bỏ qua bản ghi cũ trong hàng đợi và ưu tiên mã nút nhỏ khi chi phí bằng nhau. Vì thế hạng bằng `distinct_nodes` của Dijkstra trừ 1. Hạng phản ánh phạm vi tìm kiếm của Dijkstra trên bản đồ cố định. Số cạnh trên tuyến và khoảng cách địa lý là các đại lượng khác.

[Bast và cộng sự, hình 8](https://arxiv.org/pdf/1504.05140#page=25) lấy mẫu ở các hạng cố định và so thời gian trung vị. Ở đây, chương trình dùng lại mẫu ngẫu nhiên hiện có, xếp theo hạng và chia tại các phân vị 20%, 40%, 60%, 80% và 100%. Lấy phần tử thứ ⌈p × n⌉, giữ hạng bằng nhau trong cùng nhóm. Trục ngang biểu diễn từng nhóm theo thứ tự, ghi khoảng hạng thực tế và số cặp. Mỗi điểm là trung vị của các trung vị theo cặp. Nếu không có cặp chung, CSV chỉ có tiêu đề.

[Shperberg và cộng sự, AAAI 2026, mục 6](https://ojs.aaai.org/index.php/AAAI/article/download/41046/45007) đánh giá số lần mở rộng nút, thời gian và chất lượng lời giải trên các bộ bài toán khác. Ứng dụng này chỉ ghi số nút **phân biệt**. Chỉ so sánh các bản cài đặt trên cùng dữ liệu Trúc Bạch, tránh suy rộng thành kết luận vượt SOTA.

## Thiết kế phép thử

- Chọn ngẫu nhiên 100 cặp có thứ tự khác nhau với seed 42. Hai đầu khác nhau và có đường nối trên đồ thị gốc. Khi không thêm sự cố, mỗi cạnh có thời gian đi bằng chiều dài chia cho cùng vận tốc cơ sở. Do đó tuyến nhanh nhất cũng là tuyến ngắn nhất trong phép thử này. Mạng đường có hướng, nên hai chiều có thể cho kết quả khác nhau.
- Mỗi cặp chạy 3 vòng. Mỗi vòng gọi tuần tự cả 10 thuật toán theo thứ tự xáo trộn. Không thay đổi các thuật toán. IDDFS dùng giới hạn độ sâu 100.000 như giao diện.
- Mốc so sánh trong ứng dụng là Dijkstra. NetworkX đọc CSV độc lập và tính chi phí nhỏ nhất. Chương trình kiểm tra điểm đi, điểm đến, tính hợp lệ của từng cạnh, tổng chi phí và chiều dài. BFS và IDDFS cần trả tuyến ít cạnh nhất. WBAE* dùng W = 1,10, cho phép chi phí cao hơn tối ưu tối đa 10%.
- `runtime_ms` đo thời gian tính của hàm tìm kiếm trong Flask, loại trừ thiết lập đồ thị chung, vẽ bản đồ và truyền dữ liệu. Dijkstra kiểm tra nút đã xét bằng danh sách, UCS dùng tập hợp, các hàm hai chiều dựng đồ thị ngược mỗi lượt, Greedy đọc tệp tọa độ. Các chi phí này đều nằm trong phép đo. `travel_s` là thời gian đi dự kiến theo mô hình. `distinct_nodes` đếm nút khác nhau trên cả hai hướng, mỗi nút một lần.
- Mặc định mỗi lượt có hạn 100 ms. Nếu quá hạn, tiến trình chạy thuật toán có thể bị dừng để tiếp tục các lượt sau. Bộ giám sát dành thêm 50 ms cho việc gọi và trả dữ liệu nội bộ. Trường hợp mất phản hồi cũng ghi quá hạn. Ngưỡng này chỉ áp dụng trong chương trình thử nghiệm.
- Mỗi cặp phải hoàn tất cả 3 lượt mới có kết quả tổng hợp về tốc độ và chất lượng. Các lượt hợp lệ riêng lẻ vẫn có trong `trials.csv`. Ô trống là thiếu số liệu. Xem cột `error` nếu có lỗi. Lỗi được ưu tiên khi một cặp vừa lỗi vừa quá hạn.
- Tỷ lệ tối ưu là 100 × số cặp hoàn tất đủ lượt với chi phí tối ưu / tổng số cặp. `slower` đếm cặp cho tuyến tốn nhiều thời gian đi hơn tối ưu. Độ lệch `gap_pct` bằng 100 × (thời gian đi / thời gian tối ưu − 1). So sánh thời gian di chuyển dùng `math.isclose` với ngưỡng tuyệt đối 10⁻⁷ giây và ngưỡng tương đối 10⁻⁹.
- Mỗi cặp lấy trung vị thời gian tính của các lượt. `median_ms` lấy trung vị trên các cặp hoàn tất. `p95_ms` lấy phần tử thứ ⌈0,95 × n⌉ theo thứ tự tăng dần, đếm từ 1. Các trung bình về số nút và độ lệch chỉ tính trên cặp hoàn tất. Đừng xếp hạng tốc độ dựa vào trung vị nếu các thuật toán hoàn tất trên các tập cặp khác nhau.

## Thay đổi quy mô và tái hiện

```bash
python -m benchmark --pairs 500 --seed 42 --repeats 5 --timeout-ms 200
python -m benchmark --pairs 10 --repeats 1 --no-charts --output benchmark/output/thu-nhanh
python -m benchmark.charts benchmark/output/thu-nhanh
```

Tùy chọn `--output` yêu cầu thư mục chưa tồn tại. Lệnh cuối tạo báo cáo từ dữ liệu đã lưu, không chạy lại thuật toán. Nếu tệp bản đồ đã thay đổi, báo cáo vẽ lại sẽ ẩn sơ đồ tuyến để tránh ghép nhầm mã nút. Các lần chạy trên máy hoặc tải hệ thống khác nhau có thể cho thời gian và số lượt quá hạn khác nhau.

Dữ liệu đường © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). Xem [quy trình tạo đồ thị](../getdata/README.md).
