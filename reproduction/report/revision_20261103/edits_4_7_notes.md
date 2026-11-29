# Rà soát các tab Hình 7–10

- 113 sửa đoạn văn, gồm các ô bảng. Chỉ sửa nội dung văn bản; giữ nguyên bảng, hình và các số liệu.
- Hình 7: sửa phần chỉ ghi Helios đã hoàn tất thành cả Helios và Philly 160/160; giữ nguyên giới hạn Philly arrival span 2613,525 so với 2559,3205555555555 giờ và phần chưa đối chiếu số từng cấu hình.
- Hình 8: giữ snapshot ngày 27/10 (40/80 + 58/73, 90/92 điểm trong khung và 76 checkpoint audit). Phân biệt bộ mới có 55/80 checkpoint Philly lúc rà soát 03/11 với bộ cũ thiếu bảo đảm provenance. Số 55 là snapshot khi đọc đĩa, cần cập nhật lại nếu muốn ghi tiến độ mới nhất lúc đồng bộ. Không nâng số điểm đã kiểm chứng theo tiến độ mới.
- Hình 9: loại các đoạn hướng dẫn/nhật ký cũ nói full chưa chạy, giữ kết quả 156/156. Dữ liệu chỉ có scalar nên giữ giới hạn kiểm tra độc lập theo job.
- Hình 10: giữ 88+74, các kết quả marker và sai lệch JCT nội bộ; sửa trạng thái controller đang chạy vì status Ralph xác nhận hàng đợi kết thúc 03/11/2026 13:48:16+0700.
- Đã đọc checks Hình 7 Philly, Hình 9, hai panel Hình 10 và status Ralph. Các giá trị khớp nguồn. Chưa phát sinh phép đối chiếu mới với PDF.
- Cần parent sửa định dạng: nhiều đoạn diễn giải và thời gian Hình 10 đang mang style HEADING_1; đoạn body và caption phải NORMAL_TEXT. Hình 9/10 mở đầu bằng mục thời gian và ảnh mô hình nên cần đặt tiêu đề đầu trang cho rõ.
- Tab Hình 7 phần số liệu/thời gian Helios chưa có số đo trong đoạn nguồn được giao; tab Hình 8 thiếu mục thời gian thống nhất. Nếu bổ sung, dùng báo cáo/log có số đo; thiếu ghi chưa có log, giữ phân biệt tổng seconds với elapsed lịch.
- Hướng dẫn chạy 7/8 dùng python tương đối đã được giữ nguyên; tab 02 là tài liệu chuẩn cho môi trường và câu lệnh PowerShell. Không sửa code hoặc gọi Google Docs.
