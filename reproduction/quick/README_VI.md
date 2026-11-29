# Chạy nhanh để xem xu hướng

Bản demo đầu tiên: Hình 9, 1500 job/cấu hình, 7 mức tải × 6 policy = 42 cấu hình; warmup 75 job. Dùng simulator gốc, không huấn luyện mô hình. Output tách riêng reproduction_results/quick_fig09.

Chạy từ C:\Starburst:

    python3.13 reproduction/quick/figure9.py --trace-dir data/helios_gpu_splits/train

Có thể thay --trace-dir bằng thư mục trace Helios đầy đủ chứa cluster_log.csv; dùng --jobs để điều chỉnh kích thước mẫu. Thư mục train hiện có là một phần trace, nên kết quả khác cả kích thước workload lẫn nguồn phân phối so với thí nghiệm đầy đủ trước đây.

comparison.png: nét liền là lần mô phỏng nhỏ mới; nét đứt là kết quả local đầy đủ đã kiểm chứng trước đó. Chi phí tiết kiệm được chuẩn hóa riêng theo mức tiết kiệm lớn nhất của mỗi sweep, dùng để so hình dạng xu hướng, không so chi phí tuyệt đối. Không gọi nét đứt là dữ liệu bài báo trực tiếp.

timing.json ghi thời gian thực đo, gồm tải dữ liệu, mô phỏng và dựng ảnh. Mục tiêu khoảng 60 giây là mục tiêu thực thi, không phải cam kết thời gian cứng. Chưa triển khai chế độ này cho tất cả Hình 7–16.

Hiệu chỉnh thời gian: 4000 job × 42 cấu hình đo được 91,00 giây. Đang chọn mặc định 3000 job, warmup 150. Lệnh: python3.13 reproduction/quick/figure9.py --trace-dir data/helios_gpu_splits/train --jobs 3000. Ảnh lưu theo tên comparison_3000.png, tách comparison_4000.png để tránh lỗi ghi đè tệp đang mở.


Kết quả đo thực tế: 3000 job × 42 cấu hình hoàn tất trong 68,30 giây, gồm tải trace, mô phỏng và vẽ. Đây là cấu hình mặc định gần một phút. Các đường vẫn lệch đáng kể so với full local; việc thay phần trace và mẫu runtime nhỏ chưa bảo toàn xu hướng.


Lượt 10000 job × 42 cấu hình đo ngày 14/11/2026: 353,13 giây (5 phút 53 giây), gồm tải trace, mô phỏng và vẽ. Ảnh comparison_10000.png, metric metrics_10000.csv, timing timing_10000.json nằm trong reproduction_results/quick_fig09. Lệnh: python3.13 reproduction/quick/figure9.py --trace-dir data/helios_gpu_splits/train --jobs 10000. Thời gian này là số đo thực tế trên máy hiện tại, không cam kết giới hạn 5 phút.


## Sửa nguồn dữ liệu — 14/11/2026

Đã tìm lại trace gốc trên J: và sao sang data/helios_original. SHA256 khớp lượt đầy đủ: 41153105b5a1beedfc9f3d5151126d8a2b446ba5699a60a41522a6795e726cac. Bản train trước đây chỉ có 39547 job GPU COMPLETED, runtime trung bình 3,515 giờ; nguồn gốc sau lọc simulator có 170384 job COMPLETED/TIMEOUT, runtime trung bình 1,557 giờ. Đó là khác biệt nguồn rõ ràng; các ảnh dùng train chỉ là thử nghiệm cũ, không dùng để kết luận giảm số job gây toàn bộ sai khác.

Lượt 10000 job từ nguồn gốc: 138,576 giây. Đối chiếu mới comparison_10000_original.png; vẫn chưa khớp hoàn toàn do mẫu và thời gian mô phỏng ngắn. Không dùng ảnh train ghi đè thành kết quả từ nguồn gốc.

Lệnh đang kiểm tra ngân sách khoảng 5 phút:

    python3.13 reproduction/quick/figure9.py --trace-dir data/helios_original --jobs 20000
