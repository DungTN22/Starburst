> Bản rút gọn cũ: một số hình mất xu hướng. Xem README_STEADY_VI.md và thư mục quick_steady_v2 cho lượt chạy sửa đổi.

# Chạy nhanh các Hình 7–8 và 10–16

Bộ này dùng simulator gốc, không huấn luyện mô hình. Cấu hình được đọc từ manifest của các lượt đầy đủ; chỉ giảm số job và lấy tối đa bốn điểm trên mỗi nhánh policy. Bản 10.000 job gồm 14 nhóm, 248 cấu hình. Hình 9 có runner riêng figure9.py.

## Cách chạy

Mở terminal tại C:\Starburst:

    python3.13 reproduction/quick/other_figures.py --jobs 10000 --points 4
    python3.13 reproduction/quick/summarize.py --jobs 10000 --points 4

Chạy riêng một nhóm:

    python3.13 reproduction/quick/other_figures.py --jobs 10000 --points 4 --figures 08_philly

Tên nhóm: 07_helios, 07_philly, 08_helios, 08_philly, 10_waiting, 10_oo, 11, 12, 13_helios, 13_philly, 14, 15, 16_queue, 16_binpack.

Output: reproduction_results/quick_all_10000_4/index.html. Mở gallery này để xem toàn bộ ảnh. comparison_summary.csv và REPORT_VI.md chứa số cấu hình, thời gian thực đo, chênh JCT trung bình/lớn nhất. Trong mỗi nhóm có metrics.csv, full_selected.csv, manifest.json, checks.json và trend_comparison.png.

## Nguồn và kiểm tra

Helios: data/helios_original/cluster_log.csv, SHA256 phải khớp manifest lượt đầy đủ. Philly: C:\Users\hongp\philly-traces\trace-data\cluster_job_log. Nếu thiếu hoặc hash khác, runner dừng. Không dùng tập train GPU để thay trace gốc.

Với workload synthetic: giữ generator, seed, arrival rate và CV của từng thí nghiệm, giảm total_jobs. Với trace thực: dùng prefix theo thời gian của các job hợp lệ; đây là một đoạn trace, không đại diện chắc chắn cho toàn bộ lịch sử. Warmup = 5% số job. Mỗi kết quả có kiểm tra metric hữu hạn và tính lại JCT độc lập; data gravity cộng đúng độ trễ cho TIMEOUT-CLOUD.

Có checkpoint từng cấu hình. Resume chỉ được dùng khi manifest giống hệt; thay --jobs hoặc --points tạo thư mục mới. Không chạy hai controller cùng output. Thời gian trong checks.json đo từng nhóm; khi resume, elapsed của invocation mới không phải tổng thời gian lịch toàn bộ thử nghiệm.

## Cách đọc và giới hạn

Nét liền: mô phỏng nhanh mới. Nét đứt: kết quả local đầy đủ tại cùng cấu hình đã chọn; không gọi nét đứt là số liệu bài báo trực tiếp. Đường cost ở hình Pareto và biểu đồ khác được chia riêng cho max cloud cost của từng bộ cấu hình chọn. Vì số job khác, không so trực tiếp tổng chi phí tuyệt đối giữa hai lượt.

Đây là các biểu đồ kiểm tra xu hướng, không chép nguyên layout và đầy đủ mọi panel của bài báo. Hình 7 thêm utilization; Hình 12 hiển thị riêng P90/P99 waiting/JCT; Hình 15 quét arrival rate; các Pareto dùng cost–JCT và JCT theo hệ số chờ, không nối theo index cấu hình trong gallery cuối. Đường nối qua chỉ bốn điểm không mô tả các đỉnh ở giữa; các phân vị đuôi dễ nhiễu với mẫu nhỏ.

Ngân sách khoảng 5 phút/hình là mục tiêu, không giới hạn cứng. Không trì hoãn để đủ 5 phút và không báo ảnh khớp khi số liệu chưa khớp. Các bản chạy nhỏ có thể khác đáng kể về JCT nền, đỉnh tiết kiệm và thứ tự policy; xem bảng số đo thay vì kết luận từ ảnh đơn lẻ.
