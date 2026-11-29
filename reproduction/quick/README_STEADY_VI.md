# Chạy rút gọn để so sánh xu hướng

Bản 10.000 job trước đây chưa phù hợp cho một số hình: JCT gần như phẳng, thời gian chờ rất nhỏ và chuẩn hóa chi phí riêng làm chênh lệch nhỏ trông lớn. Giữ lại các file cũ để đối chiếu; dùng kết quả mới trong `reproduction_results/quick_steady_v2`.

## Quy trình mới

1. Đọc cấu hình và hash trace từ manifest của lượt đầy đủ. Không sửa simulator hoặc policy.
2. Tạo workload gốc với đúng seed, tốc độ đến và CV. Lấy một cửa sổ liên tục ở giữa theo quy tắc cố định, trước khi xem kết quả. Mỗi nhóm dùng 30.000–60.000 job.
3. Loại 7.500–10.000 job ở đầu và cuối khỏi thống kê. Các policy cùng một workload dùng cùng cửa sổ. Simulator vẫn bắt đầu cluster rỗng; warm-up không đảm bảo đã hội tụ với mọi job dài.
4. Chạy bốn điểm trên mỗi nhánh. Giữ riêng short-job, out-of-order, data gravity, CV, preemption, queue limit và scheduler/bin-packing.
5. Tính lại JCT từ arrival/start/runtime, cộng đúng data gravity với job TIMEOUT-CLOUD; kiểm tra metric hữu hạn và bộ cấu hình đầy đủ.
6. So chi phí theo giờ, thay vì so tổng chi phí của hai mẫu có độ dài khác nhau. Cả hai đường dùng một mẫu số từ bản đầy đủ. Với Hình 9/15, so mức tiết kiệm so No-Wait cùng arrival rate và CV trên cùng thang đo.
7. Đánh giá chiều biến thiên, biên độ, sai lệch JCT và nhánh bị phẳng. Không chỉnh tọa độ hoặc thay số mô phỏng để đường khớp nhau.

Hình 7 dùng trace lịch sử có tải thay đổi theo thời gian. Cửa sổ Helios 40.000 job vẫn lệch JCT khoảng 50%; vì vậy cần dùng toàn bộ trace và giảm số mức node. Kết quả giữ toàn trace được lưu riêng trong `full_trace`, và được ưu tiên khi tổng hợp gallery.

## Chạy và tiếp tục

Tại C:\Starburst:

    python3.13 -u reproduction/quick/run_steady.py

Runner chạy tuần tự, có khóa controller và checkpoint từng cấu hình. Nếu lỗi, xem `queue_status.json` và log theo nhóm. Không khởi chạy trùng. Manifest thay đổi sẽ chặn resume; không bỏ qua hash mismatch.

Dựng lại ảnh và bảng kiểm tra từ CSV, không chạy simulator:

    python3.13 reproduction/quick/summarize.py --out C:\Starburst\reproduction_results\quick_steady_v2
    python3.13 reproduction/quick/audit_steady.py

Ví dụ giữ toàn trace cho Hình 7:

    python3.13 reproduction/quick/other_figures.py --steady --full-trace --nodes 48 64 80 --points 3 --out C:\Starburst\reproduction_results\quick_steady_v2\full_trace --figures 07_helios 07_philly

## Đọc kết quả

`index.html` chứa các ảnh. Đường liền là lượt chạy mới; đường đứt là lượt local đầy đủ tại cùng cấu hình, không phải đường trích trực tiếp từ PDF. Các đồ thị này dùng để so xu hướng, một số panel đã rút gọn so bố cục bài báo.

`TREND_AUDIT_VI.md`, `trend_audit_summary.csv` và `trend_audit.csv` từng nhóm ghi kiểm tra chiều và biên độ. Ngưỡng sàng lọc cần kiểm tra: chênh JCT trung bình trên 10%, tỷ lệ cùng chiều dưới 80%, hoặc có nhánh bị phẳng. Ngưỡng này giúp tìm vấn đề, không thay thế kiểm định thống kê.

Thời gian khoảng 5 phút là mục tiêu cho mỗi nhóm dữ liệu/panel. Một hình có hai dataset có thể cần hai nhóm. Thời gian thực tế, số job và warm-up được ghi riêng. Giữ toàn trace hoặc các cấu hình hàng đợi lớn có thể vượt mục tiêu; báo thời gian thực, không gọi đó là đúng 5 phút.

Một seed và một cửa sổ chưa đủ khẳng định mọi xu hướng khớp. Tải CPU, job dài qua biên cửa sổ và phân vị đuôi vẫn cần kiểm tra. Chỉ kết luận cho các điểm đã chạy; không suy diễn đỉnh giữa các điểm.

Hình 12 cũng dùng toàn trace Helios khi dựng bản cuối; kết quả cửa sổ thử nghiệm được giữ để kiểm tra. Khi resume, elapsed_seconds chỉ là lượt gọi hiện hành; successful_config_seconds là tổng thời gian thực thi các cấu hình đã lưu, không phải thời gian lịch và không gồm setup/retry.

Ở lượt kiểm tra ngày 15/11, Hình 7/12 toàn trace được chạy độc lập trong lúc hàng đợi Hình 15/16 tiếp tục. Không có hai runner ghi cùng nhóm. Thời gian từng nhóm gồm ảnh hưởng tranh tài nguyên; không cộng các thời gian chạy chồng nhau thành thời gian lịch. Xem concurrency_note.json.

## Giữ nguyên toàn trace và giảm thời gian bằng nhiều CPU

Với Hình 7/12 có thể dùng ba worker độc lập, mỗi worker chạy một cấu hình simulator đầy đủ. Không giảm số job hoặc warm-up. Ví dụ:

    python3.13 reproduction/quick/full_trace_parallel.py --figure 07_philly --workers 3

Thay tên bằng 07_helios hoặc 12. Mỗi nhóm dùng 48/64/80 node; không có worker ghi chung checkpoint. Hash trace và nguồn được kiểm tra trước khi mở worker. successful_config_seconds là tổng thời gian cấu hình, không phải wall time của chạy song song. Thời gian kiểm tra cache khi resume cũng được ghi rõ.

Bản đo song song cho Helios/12 nằm riêng trong parallel_full_trace để giữ nguyên số đo tuần tự. Ví dụ chạy lại từ đầu vào thư mục mới:

    python3.13 reproduction/quick/full_trace_parallel.py --figure 07_helios --workers 4 --out-base C:\Starburst\reproduction_results\quick_steady_v2\parallel_full_trace
    python3.13 reproduction/quick/full_trace_parallel.py --figure 12 --workers 3 --out-base C:\Starburst\reproduction_results\quick_steady_v2\parallel_full_trace

Runner có khóa theo thư mục hình, không mở hai bộ ghi cùng profile. Bản đã hoàn tất sẽ đọc cache; thời gian đọc cache không phải thời gian mô phỏng từ đầu.
