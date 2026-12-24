# Dữ liệu đường đi Trúc Bạch

Mạng đường lấy từ [OpenStreetMap](https://www.openstreetmap.org/copyright) qua [Overpass API](https://overpass-api.de/api/interpreter). Dữ liệu © OpenStreetMap contributors, phát hành theo giấy phép [ODbL](https://opendatacommons.org/licenses/odbl/1-0/).

- [JSON gốc](../data/raw/truc_bach_osm.json) có mốc dữ liệu `2026-12-18T03:53:53Z` do Overpass ghi trong `osm3s.timestamp_osm_base`.
- [Ranh giới vùng demo](../data/truc_bach_boundary.geojson) lấy từ quan hệ OSM `9733380` ngày 09/05/2025. Nhóm giữ vùng này để so sánh các lần chạy.
- Thuật toán tìm đường dùng các file có sẵn trong máy. Trình duyệt vẫn cần mạng để tải nền bản đồ, thư viện từ CDN và tra cứu địa chỉ.

## Tạo lại dữ liệu trên máy

Chạy từ thư mục gốc dự án. Bước xử lý chỉ cần thư viện chuẩn Python. Lệnh sau ghi bản thử vào `cache/data_new/`.

```sh
python -m getdata.laydulieunode
```

Khi muốn cập nhật cả bốn CSV và ba file JavaScript, chạy cùng một lần rồi kiểm tra và khởi động lại Flask.

```sh
python -m getdata.laydulieunode --output data
python -m unittest discover -s tests -v
python app.py
```

Flask nạp trọng số khi khởi động. Tải lại trang sau mỗi lần đổi dữ liệu vì ID đỉnh có thể thay đổi. Khi so sánh hai bản đồ, hãy chọn cùng tọa độ xuất phát và đích.

## Cách xử lý

1. Chọn các đường có thẻ `highway`, loại đường cấm tiếp cận, đường riêng, sân bãi dạng vùng và các loại đường chưa sử dụng. Mô hình giữ cả lối đi bộ, ngõ và các loại đường khác để mô phỏng tìm kiếm trên đồ thị. Kết quả không đại diện cho chỉ dẫn dành riêng cho ô tô.
2. Chỉ nối các điểm liên tiếp trên cùng đường OSM trong ranh giới và loại đoạn cắt qua biên. Giữ thành phần liên thông lớn nhất khi tạm bỏ qua hướng. Khi tìm đường, vẫn áp dụng chiều theo `oneway` và vòng xuyến. Một số cặp điểm có thể chỉ đi được một chiều.
3. Tính độ dài bằng công thức Haversine với bán kính Trái Đất 6.371.009 m. Chia đoạn dài thành các phần tối đa 50 m, dùng chung điểm chia cho hai chiều, đo lại từng phần đến đúng điểm cuối. Cột `added` nhận 0 cho điểm gốc thông thường, 1 cho điểm nội suy và 2 cho đầu mút gốc của đoạn đã chia.
4. Đánh số liên tiếp theo ID OSM tăng dần rồi thêm các điểm chia. Xuất cùng đồ thị cho Flask và giao diện. `nodes_latlon.csv` chứa vĩ độ, kinh độ dùng cho A*. `nodes.csv` chứa tọa độ phẳng đã chuẩn hóa theo chiều cao bản đồ cho Greedy. Trọng số cạnh tính bằng mét. Flask đổi sang giây trước khi mô phỏng giao thông.

Bản này có 1.324 điểm gốc, 126 điểm nội suy và 2.884 cạnh có hướng. Để kiểm tra đoạn phố Hàng Than trên đường OSM `705790035`, chọn hai vị trí gần (21.0432147, 105.8471304) và (21.0419565, 105.8472071). Khi không có vật cản, đường đi từ đỉnh 3 đến 2 dài khoảng 140,13 m. Chiều ngược lại đi vòng khoảng 213,37 m.

## Khi cần lấy bản OSM mới

Truy vấn ban đầu lấy một hình chữ nhật rộng hơn ranh giới để thu đủ các đường qua khu vực. Tải về file riêng để giữ bản hiện tại trong lúc thử nghiệm. Kết quả Overpass có thể thay đổi theo ngày.

```sh
mkdir -p cache
curl --fail --get 'https://overpass-api.de/api/interpreter' \
  --data-urlencode 'data=[out:json][timeout:45];way["highway"]["area"!="yes"](21.0395,105.8360,21.0512,105.8510);out body;>;out skel qt;' \
  --output cache/truc_bach_osm.json
python -m getdata.laydulieunode --raw cache/truc_bach_osm.json
```

Nếu chọn dùng bản mới, thay `data/raw/truc_bach_osm.json` bằng bản đã kiểm tra, cập nhật mốc dữ liệu trong tài liệu rồi tạo lại cả bảy file bằng lệnh có `--output data`.
