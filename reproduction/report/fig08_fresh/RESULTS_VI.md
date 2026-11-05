# Hình 8 — kết quả bộ chạy mới, 05/11/2026

Đã hoàn tất Philly 80/80 và Helios 73/73 cấu hình; controller xác nhận kết thúc lúc 19:11:12 ngày 05/11/2026 (Asia/Saigon). Audit đủ 153 checkpoint, mỗi cấu hình 300.000 job; tính lại JCT trên 290.001 job theo điều kiện warmup của simulator. Sai số tuyệt đối lớn nhất 6,6791 × 10^-12 giờ.

Ảnh local và bảng metric được sao từ reproduction_results/fig08_full_1103. Đường tham chiếu được trích từ PDF bài báo SHA256 12cfc750c192201ac604302e6c899b746e5f5957ba1b0933946ae634ae06dbc9, không dùng snapshot lịch sử làm kết quả mới.

## Đối chiếu đường cong

- Philly: khoảng cách hình học chuẩn hóa lớn nhất khoảng 2,97 × 10^-9; các đường gần như trùng trong độ chính xác tọa độ PDF.
- Helios: khoảng cách lớn nhất 0,0116348 theo kích thước trục. Đây là khoảng cách hình học đường cong, không phải sai số phần trăm hoặc đối chiếu từng cấu hình. Nguyên nhân khác biệt chưa được xác định; không chỉnh số liệu để ép khớp.

![Helios](../overlays/fig08_helios_fresh/overlay.png)

![Philly](../overlays/fig08_philly_fresh/overlay.png)

## Trạng thái báo cáo

Bộ chạy mới và đối chiếu local đã hoàn tất. Google Docs tab 08 đã thay hai ảnh snapshot và phần kết quả bằng bộ mới qua API. Tổng thời lượng cấu hình thành công: Philly 46.587,7 giây; Helios 16.092,6 giây (runtime_summary.json). mốc hoàn tất ở trên không phải tổng thời gian thực thi. Không dùng thời gian sửa tệp để suy ra thời gian chạy. Thời gian dựng ảnh chồng được ghi riêng trong checks.json ở từng nhóm overlay.

Cập nhật Docs ngày 05/11/2026: đã thay phần kết quả và hai ảnh snapshot trong tab 08 bằng bộ mới qua Google Docs API; đọc lại xác nhận hai inline image và nội dung audit/thời gian mới. Chưa xác nhận giao diện Saved to Drive/ảnh render sau lần cập nhật này. Thời lượng DONE đủ: Philly 46587,7 giây, Helios 16092,6 giây; chi tiết runtime_by_config.csv và runtime_summary.json. Tab 00 vẫn cần đồng bộ lại dòng tiến độ Hình 8 trong bảng thời gian.


Xác minh 06/11/2026: xuất PDF trực tiếp từ Google Docs và xem trang 42; cả hai ảnh overlay Helios fresh và Philly fresh hiển thị đầy đủ. Tab00/08 đã đọc lại và sao lưu synced_docs; thời gian dựng đã bổ sung vào tab08. Chưa quan sát badge Saved to Drive trên UI; PDF export xác nhận nội dung đã lưu phía máy chủ.

