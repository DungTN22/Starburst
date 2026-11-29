# Rà soát các tab 00–03

Đề xuất 113 thay đổi theo đoạn, trong `edits_0_3.json`. Mỗi trường `old` lấy nguyên văn từ `paragraphs_N.json`, bỏ ký tự xuống dòng cuối. Các đoạn có hình và cấu trúc bảng được giữ nguyên; chỉ sửa nội dung ô bảng khi cần cập nhật trạng thái.

## Những sai khác đã xử lý

- Tab 00 còn bảng cũ: Philly Hình 7 mới kiểm tra pipeline, Hình 15 đang 167/208, Hình 16 còn trong hàng đợi. Cập nhật theo checks: 160/160 Philly, 208/208 Hình 15, 51/51 + 34/34 Hình 16.
- Tab 03 còn ghi Hình 9 153/156 và Hình 10b 59/74. Cập nhật 156/156 và 74/74; giữ giới hạn Hình 9 chỉ có scalar và đối chiếu số từng điểm chưa đầy đủ.
- Giữ rõ Hình 7 Philly chưa khớp khoảng thời gian trace với notebook dù đủ cấu hình và khớp GPU-hours.
- Hình 8 bộ mới đếm được 55/80 checkpoint Philly tại thời điểm rà soát 03/11/2026. Tách bản mới có manifest đầy đủ với kết quả đối chiếu lịch sử 90/92 tọa độ trong ngưỡng 1e-7. Parent có thể đồng bộ lại con số snapshot nếu checkpoint tiếp tục tăng trước lúc ghi Docs.
- Ralph status: queue simulation_complete lúc 03/11/2026 13:48:16 +0700; paper_verification pending. Giữ hai trạng thái riêng.

## Cách viết

- Định nghĩa job, cluster, workload, checkpoint, metric và hash bằng tiếng Việt khi xuất hiện lần đầu ở tổng quan.
- Chuyển ghi chú vận hành và câu phủ định phòng thủ thành mô tả phương pháp, kết quả, giới hạn cụ thể.
- Tab 02 giữ nguyên lệnh và đường dẫn, sửa thêm 15 đoạn hướng dẫn cho trực tiếp, ngắn gọn; có đúng câu dry-run theo phản hồi mới nhất của người dùng.
- Out-of-order được mô tả là xét job phía sau khi job đầu chưa xếp được, không đồng nhất với một thuật toán backfill giữ chỗ đầy đủ.
- Tách kết quả mô phỏng 7–16 khỏi thử nghiệm triển khai Kind/AWS trong tab riêng, tránh mâu thuẫn về phạm vi báo cáo.

## Phần giữ nguyên

- Các con số, công thức Gamma, seed, warmup, ngưỡng kiểm tra JCT, lệnh, mã commit upstream và nguồn dữ liệu.
- Các ảnh và bảng native; bảng nguồn/định nghĩa biến ở tab 01 không có trạng thái cũ cần cập nhật.
- Không chỉnh mã nguồn mô phỏng, không chạy sweep mới, không sửa trực tiếp Google Docs.

## Nguồn dùng kiểm tra

- reproduction_results/ralph/status.json
- reproduction/report/fig07_philly_local/checks.json
- reproduction/report/fig09_local/checks.json
- reproduction/report/fig10_local/oo_checks.json
- reproduction/report/fig16_local/binpacking/checks.json
- Đếm run_*.pkl trong reproduction_results/fig08_full_1103/philly_300000
