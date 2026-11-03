# Hình 16 — panel thuật toán hàng đợi (local hoàn tất)

## Mục tiêu và cách đọc

So sánh FIFO (nhãn FCFS), SJF và EDF khi thay đổi waiting factor của cùng policy linear_cost. Trục X là JCT trung bình (giờ), trục Y là cloud cost chia cho giá trị cloud cost lớn nhất trong dữ liệu vẽ. Nhãn notebook ghi % nhưng số hiển thị ở thang 0–1. Mỗi đường là một thuật toán hàng đợi; marker nhấn waiting factor 0,08. Tất cả đường là kết quả local.

## Dữ liệu và cách chạy

Đã hoàn tất 51/51 cấu hình: 3 thuật toán × 17 waiting factor. Dataset philly_gen, 300.000 job mỗi lượt, arrival rate 32 job/giờ, 64 node, seed 1337, loop 1. Các giá trị đầy đủ được giữ trong manifest. Nguồn: simulator_scripts/fig15.sh và cells 3–4 của skyburst/notebooks/fig15_ablate_queue_binpack.ipynb.

Chạy từ C:\Starburst: `python reproduction/render_fig16.py --panel scheduling`. Renderer đọc checkpoint đã có; không khởi chạy lại mô phỏng.

## Kết quả và kiểm tra

| Thuật toán | JCT tại factor 0,08 (giờ) | Raw cloud cost |
|---|---:|---:|
| FIFO/FCFS | 4,105550 | 35739,578889 |
| SJF | 4,109108 | 34037,589722 |
| EDF | 4,108033 | 30662,115278 |

Tại điểm này EDF giảm raw cloud cost so với FIFO và JCT cao hơn một ít; không có thuật toán đồng thời tốt nhất trên cả hai metric ở điểm được nêu. Không diễn giải các đường gần nhau thành phép kiểm định thống kê hoặc kết luận cho mọi workload.

Đã kiểm tra đủ 51 checkpoint, hash source/trace và simulator_spec khớp; mỗi lượt 300.000 job; JCT tính lại từ mảng job sai lệch tối đa 1,5543122344752192e-13 giờ. Ảnh PNG/PDF sinh bằng notebook đã được xem trực quan. Đầu ra: `fig16_local/scheduling/figure16_local.png`, `metrics.csv`, `audit.csv`, `checks.json`.

## Thời gian chạy

Asia/Saigon: bắt đầu 02/11/2026 22:12:07, hoàn tất 03/11/2026 10:35:21; khoảng thời gian lịch 12 giờ 23 phút 14 giây. Tổng seconds của các checkpoint thành công 8625,118513345718 (2 giờ 23 phút 45,12 giây). Có các lần ngắt và resume; chưa có phép đo riêng gián đoạn/retry. Không gán toàn bộ chênh lệch với thời gian lịch cho retry. Không có log đo riêng thời gian kiểm tra/vẽ.

## Phần còn thiếu và đồng bộ

Panel bin-packing vẫn đang chạy, snapshot 03/11/2026 10:56:22 là 7/34, nên chưa hoàn tất toàn Hình 16. Thử mở PDF bài báo ở đường dẫn J: đã dùng trước đó không tìm thấy tệp trong lượt này; chưa đối chiếu trực tiếp panel mới với đúng PDF. PDF standalone upstream không được dùng thay thế kiểm chứng bài báo.

**Chưa đồng bộ Google Docs**: lượt hiện tại không có công cụ Google Docs hoặc điều khiển trình duyệt khả dụng. Bản này là nội dung local để tiếp tục cập nhật tab 16 cùng ảnh và runtime khi công cụ sẵn sàng. Không tuyên bố đã Saved to Drive cho nội dung này.
