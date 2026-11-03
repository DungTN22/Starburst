Nguồn đồng bộ: https://docs.google.com/document/d/1rjhOPMoRO0BcVyg7dYwuV8q6wrOW15Fqd60DylP-9yA/edit?tab=t.tdn2ixknb94q

# Hình 9 — Ảnh hưởng của chính sách chờ

## Mô hình tái lập Hình 9

[Ảnh đã chèn trong tab Google Docs]

Tại mỗi mức tải, Hình 9 chạy cùng bộ công việc với sáu chính sách chờ. Thí nghiệm so sánh mức tiết kiệm chi phí cloud và JCT để đánh giá ảnh hưởng của cách phân bổ thời gian chờ.

## Kết quả tái lập

Sweep hoàn tất ngày 01/11/2026, gồm 156 cấu hình và 300.000 job cho mỗi cấu hình.

## Mục tiêu và cách đọc

Thí nghiệm so sánh cách phân bổ ngân sách chờ cho job: cố định, theo thời gian chạy, theo tài nguyên, theo lượng tính toán và Star-Wait. Mục tiêu là xem chính sách nào tiết kiệm cloud hơn và phải tăng thời gian hoàn thành bao nhiêu khi tải tăng. Các cấu hình dùng Out-of-Order theo script tác giả.

Trục X là tải hệ thống: arrival rate × trung bình GPU-runtime / 512 GPU. Panel trái thể hiện tiết kiệm chi phí so với No-Wait tại cùng tải. Giá trị đã chia cho mức tiết kiệm lớn nhất của cả sweep, nên 1 là mức tiết kiệm lớn nhất trong thí nghiệm. Nhãn “Cost Savings ($)” được giữ theo notebook nhưng số 0–1 không phải USD tuyệt đối. Panel phải là JCT trung bình, tính bằng giờ; càng thấp càng nhanh.

## Dữ liệu và tham số

Bộ công việc được sinh từ đặc điểm job trong Helios, với 26 mức arrival rate × 6 chính sách = 156 cấu hình. Mỗi cấu hình có 300.000 job, seed 1994, cluster 64 node × 8 GPU, 48 CPU/node và warmup 5.000. Bộ cấu hình được tạo từ fig9.sh và bộ lọc của tác giả, giữ nguyên logic mô phỏng.

## Ảnh kết quả local

Ảnh dưới được dựng từ kết quả mô phỏng bằng cell 3–4 của notebook Hình 9.

[Ảnh đã chèn trong tab Google Docs]

Mở ảnh local trên GitHub

## Kết quả biểu hiện điều gì?

Mức tiết kiệm đạt đỉnh gần tải 1. Compute-Wait có mức tiết kiệm cao nhất, sau đó Star-Wait. Constant-Wait tiết kiệm ít hơn và có JCT gần No-Wait. Kết quả thể hiện sự đánh đổi: tăng chờ có thể giảm chi phí nhưng khiến job hoàn thành muộn hơn.

Tại tốc độ đến 48 job/giờ, tải s = 0,995837, No-Wait có JCT 1,590438 giờ và Compute-Wait có JCT 1,668177 giờ, tăng 4,8879%. Bài báo nêu mức tăng khoảng 6% tại s = 1. Sai khác giữa hai mức được ghi nhận trong kết quả đối chiếu.

## Đã kiểm tra đến đâu?

Đã kiểm tra đủ 156 cấu hình, index/policy/arrival/job count, metric hữu hạn và hash trace cùng năm file nguồn khớp manifest. Đã đối chiếu trực quan với Figure 9 ở trang PDF 12/trang in 47: xu hướng tiết kiệm và đánh đổi JCT tương tự.

Phần đối chiếu hiện còn thiếu độ lệch số của từng điểm so với bài báo. Checkpoint Hình 9 chỉ lưu các chỉ số tổng hợp (scalar), nên chưa thể tính lại độc lập JCT từ dữ liệu từng job.

## Cách vẽ và xem bằng chứng

Chạy tại thư mục C:\Starburst:

python reproduction/render_fig09.py

Lệnh kiểm tra các checkpoint đã có và dựng lại biểu đồ.

Số liệu từng cấu hình · Kết quả kiểm tra · Báo cáo tái lập. Commit cập nhật: d966b27 trên nhánh phuc.

Nguồn thí nghiệm: simulator_scripts/fig9.sh và skyburst/notebooks/fig9_ablate_waiting_policy.ipynb. Mã chạy đầy đủ là reproduction/fig09/run_fig9.py; xem tab 02 để chuẩn bị môi trường và chạy tiếp từ checkpoint tương thích.

## Thời gian chạy (Asia/Saigon)

Thời gian chạy: 156/156 cấu hình đã hoàn tất, với tổng thời lượng các checkpoint thành công là 23.996,20 giây (6 giờ 39 phút 56,20 giây). Đây là tổng thời lượng từng lượt chạy; thời gian lịch của toàn sweep chưa được xác định từ log.

Log hiện chưa đủ timestamp bắt đầu/kết thúc để xác định thời gian lịch theo Asia/Saigon. Thời gian gián đoạn, chạy lại, kiểm tra và vẽ hình chưa được đo riêng. Nguồn thời lượng cấu hình là trường seconds trong checkpoint Hình 9.


