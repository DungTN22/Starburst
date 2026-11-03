# Chồng đường bài báo và mô phỏng local

Các ảnh trong `reproduction/report/overlays/` dùng đường vector trích từ **PDF bài báo đầy đủ**, không dùng PDF hình riêng làm đường chuẩn. Nét liền biểu diễn local; nét đứt biểu diễn bài báo. Màu nhận diện chính sách, dấu tròn/chữ thập phân biệt nhánh thí nghiệm.

## Chạy lại

Cài `reproduction/requirements.txt`. Đặt PDF tại `reproduction_results/paper_reference/atc24-luo.pdf`. Script yêu cầu SHA-256 `12cfc750c192201ac604302e6c899b746e5f5957ba1b0933946ae634ae06dbc9`; nguồn khác cần được kiểm tra lại trước khi dùng. PDF có thể lấy từ [USENIX](https://www.usenix.org/system/files/atc24-luo.pdf) hoặc bản người dùng đã lưu trên Drive. Không đưa toàn bộ PDF vào Git.

Chạy từ thư mục gốc repository:

```powershell
python reproduction/paper_overlay/inspect_sources.py
python reproduction/paper_overlay/extract_forms.py
python reproduction/paper_overlay/build_overlays.py
```

Dựng riêng một số hình:

```powershell
python reproduction/paper_overlay/build_overlays.py --figure 7 9
```

Mỗi thư mục nhóm panel có `overlay.png/pdf/svg`, `curve_vertices.csv`, `comparison.csv`, `checks.json` và `alignment.json`. `checks.json` lưu hash PDF, vị trí form trong bài báo, hệ số đổi tọa độ theo tick/grid, hash nguồn local và thời gian thực hiện bước đối chiếu/vẽ. QA bố cục và cỡ chữ được lưu riêng trong `collisions.json` và `qa_summary.json`.

## Cách lấy dữ liệu

- Đường bài báo: đọc trực tiếp các lệnh vector trong form PDF, hiệu chuẩn hai trục bằng nhãn tick và đường grid. Ánh xạ panel được xác nhận bằng caption Hình 7–16 tại trang PDF 10–14.
- Hình 7 local: đọc summary CSV của các lượt full, dùng đúng tải theo notebook. Riêng biểu đồ tiết kiệm đầu tiên được chia cho mức tiết kiệm lớn nhất của sweep để có cùng thang 0–1 như bài báo. Chi phí gốc không đổi.
- Hình 8 local: đọc CSV snapshot ngày 27/10, gồm Helios 58/73 và Philly 40/80. Đây là đối chiếu lịch sử; bộ chạy lại mới chưa được trộn vào ảnh.
- Hình 9–16 local: đọc đường vector trong PDF do renderer local đã kiểm tra tạo ra. Các PDF này có nguồn từ checkpoint mô phỏng và notebook vẽ, được lưu hash trong kết quả đối chiếu. Không lấy đường local từ PDF tác giả.

Toàn bộ đỉnh gốc được giữ trong CSV, gồm cả đỉnh ngoài khung hiển thị. Chỉ phần đường hiển thị được cắt theo giới hạn trục khi vẽ. Không làm trơn, dịch đường, điều chỉnh tham số hoặc khớp đường bằng tối ưu hóa.

## Đọc số khoảng cách

Khoảng cách được tính từ đỉnh của một đường tới các đoạn thẳng của đường kia, sau khi chia mỗi trục cho độ rộng/chiều cao khung hiển thị. Bảng lưu cả hai chiều và giá trị lớn nhất của hai chiều. Đây là khoảng cách hình học trên đường đã công bố, không phải phần trăm sai số chi phí hay kiểm định thống kê. Các đỉnh trong PDF chưa có nhãn cấu hình đầy đủ, nên phép đối chiếu này chưa ghép cặp tham số của từng lượt với log gốc.

Kết quả gần 1e-8 hoặc thấp hơn phù hợp với mức làm tròn của tọa độ vector PDF. Kết quả này áp dụng cho đường biểu diễn trong khung đã kiểm tra.
