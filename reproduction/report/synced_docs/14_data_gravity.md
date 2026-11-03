Nguồn đồng bộ: https://docs.google.com/document/d/1rjhOPMoRO0BcVyg7dYwuV8q6wrOW15Fqd60DylP-9yA/edit?tab=t.jsgff528jpjg

# Hình 14 — Ảnh hưởng của độ trễ truyền dữ liệu

## Mô hình tái lập Hình 14

[Ảnh đã chèn trong tab Google Docs]

Hình 14 so sánh các cặp cấu hình dùng cùng trace, số node và chính sách chờ, với hai giả định: job cloud được thực thi ngay hoặc chịu thêm 15 phút truyền dữ liệu. Thí nghiệm đánh giá tác động của độ trễ giả định này đến chi phí và JCT.

Thí nghiệm đã hoàn tất 192/192 cấu hình ngày 02/11/2026.

## 1. Mục tiêu và khái niệm

Data gravity (DG) đề cập đến ảnh hưởng của vị trí lưu dữ liệu đối với việc chuyển công việc lên cloud. Khi dữ liệu nằm trong cụm nội bộ và chưa được lưu sẵn ở cloud, công việc phải chờ truyền dữ liệu trước khi chạy. Thí nghiệm đánh giá Starburst trong giả định mỗi công việc chuyển lên cloud do hết ngân sách chờ phải chịu thêm 0,25 giờ (15 phút). Trường hợp bỏ qua độ trễ này được ký hiệu No-DG và dùng tham số -1.

## 2. Cách đọc hình

Trục ngang là tải hệ thống, bằng tổng GPU-giờ của trace chia cho tích của khoảng thời gian trace và số GPU trong cụm. Biểu đồ trái biểu diễn tiết kiệm so với No-Wait không DG ở cùng số node: chênh lệch chi phí được nhân 2,5 rồi chia cho trị tuyệt đối của mức tiết kiệm lớn nhất toàn bộ thí nghiệm. Các giá trị đã chuẩn hóa, dù notebook giữ nhãn “$”; giá trị âm nghĩa là chi phí cao hơn mốc No-Wait không DG. Biểu đồ phải biểu diễn JCT trung bình theo giờ.

Màu xanh biểu diễn No-Wait, cam biểu diễn Constant-Wait và đỏ biểu diễn Starburst. Nét liền là No-DG, nét chấm là DG. Cả hai nhóm đường được dựng từ kết quả mô phỏng local.

## 3. Dữ liệu và tham số

Thí nghiệm phát lại 83.154 công việc trong trace Philly cho mỗi cấu hình. Có 32 kích thước cụm × 3 chính sách chờ × 2 mức DG, tổng cộng 192 cấu hình. Mỗi node có 8 GPU và 48 CPU; seed = 1994; warmup = 5.000; hàng đợi dùng FIFO và cấp tài nguyên bằng first-fit. Bộ cấu hình lấy từ phần philly_data_gravity của simulator_scripts/appendix.sh. Biểu đồ được dựng từ các ô mã 15–16 của appendix.ipynb, tương ứng Hình 14 trong bài báo.

## 4. Cách thực hiện và chạy lại

Kết quả simulator được lưu vào checkpoint, sau đó kiểm tra hash của nguồn và trace, tham số và JCT tính lại. Simulator lưu mảng runtime trước khi cộng độ trễ DG. Vì vậy, phép kiểm tra độc lập cộng thêm 0,25 giờ cho đúng các công việc mang trạng thái TIMEOUT-CLOUD để tái tạo giá trị thống kê.

python reproduction/render_fig14.py

Lệnh được chạy tại C:\Starburst để đọc checkpoint đã lưu, kiểm tra dữ liệu và dựng lại biểu đồ.

## 5. Kết quả và ý nghĩa

Trong giả định độ trễ dữ liệu 15 phút, JCT tăng và mức tiết kiệm giảm ở nhiều mức tải. Starburst vẫn tiết kiệm nhiều hơn các phương án tham chiếu trong vùng biểu đồ. Một số đường có tiết kiệm âm vì được so với No-Wait không chịu độ trễ dữ liệu. Kết quả thể hiện tác động của mức trễ cố định được đặt trong mô hình.

## 6. Bằng chứng và giới hạn

Cả 192 cấu hình đã được kiểm tra hash của nguồn và trace, tham số và các metric. Sau khi cộng DG đúng cho nhóm TIMEOUT-CLOUD, JCT tính lại có sai lệch lớn nhất 1,288 × 10⁻¹³ giờ so với giá trị lưu. Đối chiếu trực quan với Hình 14 ở trang 13 của PDF (trang in 48) cho thấy xu hướng tương tự; Kết quả đối chiếu hình học của đường vẽ được bổ sung ở mục đối chiếu trực tiếp bên dưới.

## 7. Thời gian chạy — Asia/Saigon

Thí nghiệm bắt đầu 04:59:26 và hoàn tất 06:17:30 ngày 02/11/2026, tương ứng khoảng thời gian lịch 1 giờ 18 phút 04 giây. Tổng thời gian thực thi ghi trong 192 checkpoint thành công là 4650,942 giây, xấp xỉ 1 giờ 17 phút 31 giây. Nguồn là nhật ký Ralph và trường seconds của checkpoint. Chưa có số đo riêng cho chuẩn bị, lượt dở dang hoặc chạy lại, khoảng dừng, kiểm tra và vẽ.

Ảnh cùng metrics.csv, audit.csv và checks.json được lưu tại reproduction/report/fig14_local/.

## 8. Biểu đồ kết quả

[Ảnh đã chèn trong tab Google Docs]

## Đối chiếu trực tiếp với đường trong bài báo

Nét liền là kết quả mô phỏng local; nét đứt là đường trích từ đúng PDF bài báo. Cùng màu biểu diễn cùng chính sách. Với hình có nhiều nhánh, dấu tròn và dấu chéo phân biệt các biến thể thí nghiệm.

Hai biểu đồ ảnh hưởng độ trễ dữ liệu

Các đường chồng gần như trùng với bài báo, gồm cả trường hợp có và không có độ trễ dữ liệu.

[Ảnh đã chèn trong tab Google Docs]

Tọa độ của cả hai nguồn và bảng khoảng cách đường cong được lưu trong reproduction/report/overlays/. Khoảng cách được đo sau khi chia mỗi trục cho độ rộng hoặc chiều cao khung hiển thị; kết quả đánh giá mức trùng hình học của đường biểu diễn. Việc đối chiếu cùng một cấu hình vẫn cần nhãn tham số hoặc log gốc của tác giả.

Thời gian dựng ảnh chồng và tính khoảng cách đường cong: 2026-11-03 22:31:18 đến 2026-11-03 22:31:19 (UTC+07:00), tổng 0,694 giây cho 1 ảnh. Số đo này gồm đọc/hiệu chuẩn tọa độ, đối chiếu và xuất ảnh; thời gian mô phỏng, kiểm tra bố cục và cập nhật Docs được tính riêng.

