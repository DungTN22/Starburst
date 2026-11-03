Nguồn đồng bộ: https://docs.google.com/document/d/1rjhOPMoRO0BcVyg7dYwuV8q6wrOW15Fqd60DylP-9yA/edit?tab=t.ay8jz0afcoay

# Hình 11 — Tác động của Out-of-Order

## Mô hình tái lập Hình 11

[Ảnh đã chèn trong tab Google Docs]

Hình 11 so sánh cùng một chính sách chờ trên cùng trace Philly và cùng kích thước cụm máy, với hai cách xét hàng đợi: có và không cho phép xét công việc phía sau. Sơ đồ A/B/C minh họa tình huống công việc đầu hàng chưa được cấp đủ tài nguyên; số liệu đánh giá được tính từ toàn bộ trace.

Thí nghiệm đã hoàn tất 224/224 cấu hình ngày 01/11/2026.

## 1. Mục tiêu và khái niệm

Xét ngoài thứ tự (Out-of-Order, OO) cho phép bộ lập lịch xét công việc phía sau khi công việc đầu hàng chưa được cấp đủ tài nguyên. Hình 11 đánh giá cách cơ chế này ảnh hưởng đến chi phí cloud và thời gian hoàn thành công việc (JCT), bằng cách so sánh từng chính sách chờ có và không có OO trên cùng trace.

## 2. Cách đọc hình

Trục ngang biểu diễn tải hệ thống, bằng tổng GPU-giờ của trace chia cho tích của khoảng thời gian trace và số GPU trong cụm. Nét liền là có OO, nét chấm là không có OO; cả hai đều lấy từ mô phỏng local. Biểu đồ trái biểu diễn phần tiết kiệm so với No-Wait cùng số node: chênh lệch chi phí được nhân 2,5 rồi chia cho trị tuyệt đối của mức tiết kiệm lớn nhất trên toàn bộ thí nghiệm. Giá trị sau chuẩn hóa dùng thang 0–1, dù notebook giữ nhãn “$”. Biểu đồ phải biểu diễn JCT trung bình theo giờ; giá trị thấp hơn tương ứng với công việc hoàn tất nhanh hơn.

## 3. Dữ liệu và tham số

Thí nghiệm phát lại trace Philly gồm 83.154 công việc. Có 32 kích thước cụm × 7 tổ hợp chính sách chờ/OO, tổng cộng 224 cấu hình. Mỗi node có 8 GPU và 48 CPU; seed = 1994; warmup = 5.000 công việc ở mỗi đầu. Bộ tham số và bộ lọc được lấy từ simulator_scripts/fig11.sh; hàng đợi dùng FIFO và cách cấp tài nguyên first-fit.

## 4. Kết quả và ý nghĩa

OO giúp Compute-Wait và Star-Wait tiết kiệm thêm chi phí, với mức cải thiện phụ thuộc tải. Tại 64 node, chi phí mô phỏng của Compute-Wait giảm từ 213498,089167 khi không có OO xuống 171574,055556 khi có OO; JCT tăng nhẹ từ 3,968578 lên 3,969213 giờ. Với Constant-Wait tại cùng kích thước cụm, OO làm chi phí tăng từ 243469,308611 lên 249197,217778, trong khi JCT giảm từ 4,111219 xuống 4,028625 giờ. Kết quả cho thấy tác động của OO phụ thuộc chính sách chờ và mục tiêu đánh giá.

## 5. Đánh giá và giới hạn

Cả 224 cấu hình đã được kiểm tra mã băm (hash) của trace và mã nguồn, tham số, số công việc và các giá trị thống kê. JCT được tính lại từ dữ liệu từng công việc, với sai lệch lớn nhất so với giá trị lưu là 1,430 × 10⁻¹³ giờ. Ảnh được dựng bằng các ô mã 3–4 của notebook Hình 11. Đối chiếu trực quan với Hình 11 ở trang 12 của PDF (trang in 47) cho thấy xu hướng tương tự; mức sai lệch giữa từng điểm mô phỏng và bài báo còn cần xác minh.

## 6. Cách chạy và bằng chứng

Tại C:\Starburst, lệnh python reproduction/render_fig11.py đọc checkpoint đã lưu, kiểm tra dữ liệu và dựng lại biểu đồ. Ảnh cùng metrics.csv, audit.csv và checks.json nằm trong reproduction/report/fig11_local/.

## 7. Biểu đồ kết quả

[Ảnh đã chèn trong tab Google Docs]

## Thời gian chạy (Asia/Saigon)

Đã hoàn tất 224/224 cấu hình. Theo Asia/Saigon: bắt đầu 01/11/2026 19:17:19, hoàn tất 21:22:30 cùng ngày; khoảng thời gian lịch 2 giờ 5 phút 11 giây.

Tổng thời gian thực thi ghi trong 224 checkpoint thành công là 7.456,23 giây (2 giờ 4 phút 16,23 giây). Thời gian này được tổng hợp từ nhật ký Ralph và checkpoint, còn khoảng thời gian lịch ở trên tính từ lúc bắt đầu đến khi hoàn tất thí nghiệm.

Nhật ký chưa tách riêng thời gian gián đoạn, chạy lại, kiểm tra và vẽ. Phần chênh lệch giữa hai số thời gian còn bao gồm ghi dữ liệu và chuyển cấu hình.

## Đối chiếu trực tiếp với đường trong bài báo

Nét liền là kết quả mô phỏng local; nét đứt là đường trích từ đúng PDF bài báo. Cùng màu biểu diễn cùng chính sách. Với hình có nhiều nhánh, dấu tròn và dấu chéo phân biệt các biến thể thí nghiệm.

Hai biểu đồ Hình 11

Đường local gần như trùng với đường bài báo ở cả tiết kiệm chi phí và JCT, gồm các nhánh có/không OO.

[Ảnh đã chèn trong tab Google Docs]

Tọa độ của cả hai nguồn và bảng khoảng cách đường cong được lưu trong reproduction/report/overlays/. Khoảng cách được đo sau khi chia mỗi trục cho độ rộng hoặc chiều cao khung hiển thị; kết quả đánh giá mức trùng hình học của đường biểu diễn. Việc đối chiếu cùng một cấu hình vẫn cần nhãn tham số hoặc log gốc của tác giả.

Thời gian dựng ảnh chồng và tính khoảng cách đường cong: 2026-11-03 22:31:15 đến 2026-11-03 22:31:16 (UTC+07:00), tổng 0,591 giây cho 1 ảnh. Số đo này gồm đọc/hiệu chuẩn tọa độ, đối chiếu và xuất ảnh; thời gian mô phỏng, kiểm tra bố cục và cập nhật Docs được tính riêng.

