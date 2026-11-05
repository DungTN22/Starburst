# Bảng thời gian chạy các thí nghiệm Starburst

Cập nhật ngày 05/11/2026. Thời điểm theo Asia/Saigon (UTC+7).

**Thời gian thực thi** là tổng thời lượng của các cấu hình chạy thành công. **Thời gian lịch** tính từ lúc bắt đầu đến lúc kết thúc, gồm cả khoảng dừng và chạy lại. Với các cấu hình chạy song song, hai đại lượng này không tương đương.

| Hình / bộ thí nghiệm | Cấu hình hoàn tất | Tổng thời gian thực thi | Thời gian lịch | Bắt đầu → kết thúc |
|---|---:|---:|---:|---|
| 7 — Helios | 160/160 | Ước tính khoảng 3 giờ 06 phút (tổng thời lượng cấu hình) | Chưa đủ log | Chưa đủ log |
| 7 — Philly | 160/160 | 1 giờ 36 phút 26 giây | Chưa đủ log; chạy 2 worker | Chưa đủ log |
| 8 — Philly, bộ mới | 80/80 | 12 giờ 56 phút 27,7 giây | Chưa đủ log thời gian lịch | Audit đủ; kết thúc hai sweep 05/11/2026 19:11:12 |
| 8 — Helios, bộ mới | 73/73 | 4 giờ 28 phút 12,6 giây | Chưa đủ log thời gian lịch | Audit đủ; kết thúc hai sweep 05/11/2026 19:11:12 |
| 9 — chính sách chờ | 156/156 | 6 giờ 39 phút 56 giây | Chưa đủ timestamp | Hoàn tất ngày 01/11/2026 |
| 10a — chính sách chờ | 88/88 | 2 giờ 46 phút 44 giây | 2 giờ 47 phút 27 giây | 01/11 10:15:59 → 01/11 13:03:26 |
| 10b — OO | 74/74 | 6 giờ 13 phút 18 giây | 6 giờ 13 phút 42 giây | 01/11 13:03:32 → 01/11 19:17:14 |
| 11 — OO | 224/224 | 2 giờ 04 phút 16 giây | 2 giờ 05 phút 11 giây | 01/11 19:17:19 → 01/11 21:22:30 |
| 12 — phân vị | 96/96 | 1 giờ 54 phút 34 giây | 1 giờ 54 phút 59 giây | 01/11 21:22:43 → 01/11 23:17:42 |
| 13 — Philly | 53/53 | 2 giờ 56 phút 05 giây | 3 giờ 59 phút 58 giây | 01/11 23:17:49 → 02/11 03:17:47 |
| 13 — Helios | 56/56 | 1 giờ 40 phút 59 giây | 1 giờ 41 phút 23 giây | 02/11 03:17:58 → 02/11 04:59:21 |
| 14 — data gravity | 192/192 | 1 giờ 17 phút 31 giây | 1 giờ 18 phút 04 giây | 02/11 04:59:26 → 02/11 06:17:30 |
| 15 — burstiness | 208/208 | 13 giờ 19 phút 45 giây | 15 giờ 54 phút 24 giây | 02/11 06:17:36 → 02/11 22:12:00 |
| 16 — hàng đợi | 51/51 | 2 giờ 23 phút 45 giây | 12 giờ 23 phút 14 giây | 02/11 22:12:07 → 03/11 10:35:21 |
| 16 — bin-packing | 34/34 | 2 giờ 05 phút 11 giây | 3 giờ 12 phút 49 giây | 03/11 10:35:27 → 03/11 13:48:16 |

Thời lượng làm tròn đến giây. Các mốc ngày trong bảng thuộc năm 2026. Thời gian thực thi chưa gồm đầy đủ các lượt bị ngắt; chưa có số đo riêng để phân bổ toàn bộ thời gian gián đoạn, retry, chuẩn bị và kiểm tra/vẽ hình. Riêng Hình 7 Philly chạy hai worker, nên 1 giờ 36 phút 26 giây là tổng thời lượng cấu hình, không phải thời gian chờ thực tế.

Nguồn: các mục Thời gian chạy trong reproduction/report/synced_docs/07–16, runtime_snapshot.csv cho Hình 9–12, và checkpoint/status của reproduction_results/fig08_full_1103 cho tiến độ Hình 8. runtime_snapshot.csv là snapshot cũ, không dùng dòng Hình 13 chưa hoàn tất trong tệp đó.

Ước lượng Hình 7 Helios: còn thời lượng của 116/160 cấu hình trong progress.csv. Tính thời lượng trung bình riêng cho mỗi policy, nhân với 32 cấu hình của policy đó rồi cộng lại: khoảng 11.172 giây, tương đương 3 giờ 06 phút. Các cấu hình thiếu log chủ yếu ở số node thấp; ước lượng có thể sai lệch theo tải. Đây là tổng thời lượng cấu hình ước tính, chưa xác định thời gian lịch hoặc chi phí các lượt bị ngắt.

