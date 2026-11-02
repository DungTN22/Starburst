# Chuẩn bị Hình 15 — Burstiness

Đã kiểm tra snapshot 156/208 cấu hình local ngày 02/11/2026. Đây chưa phải kết quả đầy đủ của hình bài báo.

Mục tiêu: kiểm tra sự đánh đổi giữa tiết kiệm cloud và thời gian hoàn thành khi lượng job đến biến động mạnh hơn. CV là độ lệch chuẩn chia trung bình của phân bố khoảng cách giữa các lần job đến; các mức trong notebook là 1, 2, 4, 8. Phải đọc công thức sinh workload cùng CV trước khi diễn giải thành lưu lượng mạng đo thực tế.

Nguồn chạy: `simulator_scripts/fig14.sh`, stage Ralph `burst`; nguồn vẽ: `skyburst/notebooks/fig14_ablate_robustness.ipynb`, cells 3–4. Số file upstream khác số hình trong bài báo: báo cáo dùng Hình 15.

Lệnh kiểm tra snapshot: `python reproduction/render_fig15.py --audit-only`.
Sau khi đủ sweep: `python reproduction/render_fig15.py`.

Kiểm tra snapshot: source/trace hash khớp, simulator_spec khớp từng cấu hình, mỗi cấu hình có 300.000 job. Sai số lớn nhất giữa JCT tính lại từ mảng job và scalar: 1,5631940186722204e-13 giờ. Không xuất hình paper từ snapshot thiếu cấu hình.

Notebook ghép baseline No-Wait riêng theo cùng CV và arrival rate. Cost difference được tính bằng 2,5 lần chênh chi phí rồi chia cho giá trị tiết kiệm lớn nhất trên sweep; trục ghi $ nhưng giá trị đã chuẩn hóa. Trục tải dùng arrival rate nhân trung bình GPU-runtime chia tổng GPU cluster. Không chỉnh số liệu để ép khớp PDF.

Chưa đồng bộ nội dung Hình 15 vào Docs: còn chờ sweep hoàn tất, kiểm tra grid đầy đủ, dựng ảnh, đối chiếu PDF và bổ sung thời gian chạy. Các số snapshot không chứng minh mức khớp từng điểm với bài báo.
