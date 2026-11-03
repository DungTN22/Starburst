Nguồn đồng bộ: https://docs.google.com/document/d/1rjhOPMoRO0BcVyg7dYwuV8q6wrOW15Fqd60DylP-9yA/edit?tab=t.13gxfo4e5nu3

# Hình 13 — Ảnh hưởng của ngân sách chờ

## Mô hình tái lập Hình 13

[Ảnh đã chèn trong tab Google Docs]

Hình 13 giữ nguyên tập công việc và tốc độ đến của mỗi nguồn dữ liệu, rồi tăng ngân sách chờ theo từng chính sách. Mỗi cấu hình tạo ra một cặp chi phí cloud–JCT. Các dấu P trên biểu đồ là những mức ngân sách được notebook chọn và quy đổi theo chính sách.

Thí nghiệm đã hoàn tất 56/56 cấu hình Helios và 53/53 cấu hình Philly, tổng cộng 109 cấu hình. Báo cáo cập nhật ngày 03/11/2026.

## 1. Mục tiêu thí nghiệm

Hình 13 đánh giá mức giảm chi phí cloud và mức tăng thời gian hoàn thành công việc khi cho phép công việc chờ lâu hơn. Mục tiêu là xác định sự đánh đổi mà từng chính sách chờ mang lại khi ngân sách chờ thay đổi.

## 2. Khái niệm và cách đọc

Ngân sách chờ là thời gian một chính sách cho phép công việc đợi trước khi chuyển lên cloud. Waiting factor là hệ số dùng để tính thời gian này. Các dấu P = 0, 10, 25, 50, 100, 200 được notebook chọn và quy đổi theo từng chính sách; giá trị P cần được đọc theo cách quy đổi đó.

JCT là thời gian từ khi công việc đến đến khi hoàn tất, gồm thời gian chờ và thực thi. Trục ngang biểu diễn JCT trung bình theo giờ; điểm càng về trái thì công việc hoàn tất càng nhanh. Trục dọc là chi phí cloud chia cho chi phí lớn nhất trong từng biểu đồ; điểm càng thấp thì chi phí càng nhỏ. Giá trị 0,2 tương ứng 20% giá trị lớn nhất. Hai biểu đồ Helios và Philly có mẫu số riêng, nên mức chi phí tuyệt đối cần được so sánh từ bảng số liệu.

Một cấu hình thuộc tập Pareto khi mọi lựa chọn giúp giảm thêm chi phí đều phải đánh đổi bằng JCT cao hơn, hoặc ngược lại. Để xác định tập này cần xét tất cả cấu hình đem so sánh. Các đường trong hình nối những cấu hình của từng chính sách và thể hiện hướng thay đổi khi tăng ngân sách chờ.

Constant-Wait được vẽ bằng nét xanh đứt; Starburst (No-TE) bằng nét xanh lá chấm; Starburst bằng nét cam liền. Cả ba đường được dựng từ số liệu mô phỏng local. Các dấu P chỉ những cấu hình ngân sách chờ đã chọn.

## 3. Dữ liệu và tham số

Cả hai nhóm thí nghiệm dùng 300.000 công việc/cấu hình, seed = 1337, CV = 1 và cụm 64 node, mỗi node có 8 GPU và 48 CPU. Hàng đợi dùng FIFO, cấp tài nguyên bằng first-fit. Tham số warmup là 5.000 ở mỗi đầu, với cửa sổ tính metric giữ theo simulator.

Helios dùng bộ sinh helios_gen với tốc độ đến 36 công việc/giờ, gồm 56 cấu hình. Philly dùng philly_gen với tốc độ đến 32 công việc/giờ, gồm 53 cấu hình. Công việc được lấy mẫu từ trace và thời điểm đến được sinh lại, tạo thành workload tổng hợp dựa trên đặc điểm dữ liệu gốc.

Bộ cấu hình và bộ lọc được lấy từ simulator_scripts/fig13.sh. Công thức vẽ và các dấu P được lấy từ skyburst/notebooks/fig13_ablate_waiting_budget.ipynb.

## 4. Phương pháp và cách chạy lại

Simulator chạy từng cấu hình và lưu kết quả vào checkpoint. Chương trình kiểm tra hash của nguồn và trace, đối chiếu tham số rồi tính lại JCT từ dữ liệu từng công việc. Bảng số liệu sau kiểm tra được đưa vào các ô mã vẽ của notebook tác giả.

Tại C:\Starburst:

python reproduction/render_fig13.py --dataset helios

python reproduction/render_fig13.py --dataset philly

Hai lệnh sử dụng checkpoint đã lưu để kiểm tra và vẽ lại kết quả. Các ô mã 3–4 của notebook tạo biểu đồ Helios, còn các ô mã 7–8 tạo biểu đồ Philly.

## 5. Kết quả và căn cứ đánh giá

Hai biểu đồ cho thấy mỗi chính sách có mức đánh đổi chi phí–JCT riêng khi ngân sách chờ tăng. Trong vùng hiển thị, Starburst giảm chi phí nhanh ở đoạn JCT chỉ tăng nhẹ; Constant-Wait cần tăng JCT nhiều hơn để đạt mức chi phí thấp. Một giá trị P có thể dẫn đến các tọa độ khác nhau vì ngân sách được quy đổi theo từng chính sách.

Cả 56 checkpoint Helios và 53 checkpoint Philly đã được kiểm tra hash của nguồn và trace, tham số, số lượng 300.000 công việc mỗi lượt và giá trị metric hữu hạn. Sai lệch lớn nhất khi tính lại JCT là 1,822542117224657 × 10⁻¹² giờ với Helios và 1,5631940186722204 × 10⁻¹³ giờ với Philly.

Đối chiếu trực quan với Hình 13 ở trang 13 của PDF (trang in 48) cho thấy xu hướng đường và các dấu P tương tự. Kiểm tra tính lại JCT xác nhận sự nhất quán của kết quả local; Kết quả đối chiếu hình học của đường vẽ được bổ sung ở mục đối chiếu trực tiếp bên dưới.

## 6. Thời gian chạy — Asia/Saigon

Philly: bắt đầu 01/11/2026 23:17:49, hoàn tất 02/11/2026 03:17:47; khoảng thời gian lịch là 3 giờ 59 phút 58 giây. Tổng thời gian thực thi ghi trong 53 checkpoint thành công là 10.565,462646 giây (2 giờ 56 phút 05,46 giây).

Helios: bắt đầu 02/11/2026 03:17:58, hoàn tất 04:59:21 cùng ngày; khoảng thời gian lịch là 1 giờ 41 phút 23 giây. Tổng thời gian thực thi ghi trong 56 checkpoint thành công là 6.058,511258 giây (1 giờ 40 phút 58,51 giây).

Các mốc thời gian lấy từ nhật ký Ralph, còn thời gian thực thi lấy từ trường seconds của checkpoint thành công. Nhật ký chưa tách riêng thời gian chuẩn bị, lượt bị ngắt hoặc chạy lại, kiểm tra và vẽ; do đó phần chênh lệch với thời gian lịch chưa được phân bổ chi tiết.

## 7. Bằng chứng và giới hạn

Ảnh, metrics.csv, audit.csv và checks.json được lưu riêng tại reproduction/report/fig13_local/helios/ và reproduction/report/fig13_local/philly/. Cả hai nhóm thí nghiệm đã hoàn tất và có ảnh local; kết luận áp dụng cho các cấu hình, workload đã đo và mức đối chiếu trực quan hiện có.

## 8. Biểu đồ kết quả

(a) Helios — 56/56 cấu hình

[Ảnh đã chèn trong tab Google Docs]

(b) Philly — 53/53 cấu hình

[Ảnh đã chèn trong tab Google Docs]

## Đối chiếu trực tiếp với đường trong bài báo

Nét liền là kết quả mô phỏng local; nét đứt là đường trích từ đúng PDF bài báo. Cùng màu biểu diễn cùng chính sách. Với hình có nhiều nhánh, dấu tròn và dấu chéo phân biệt các biến thể thí nghiệm.

Ngân sách chờ — Helios

Ba đường chồng gần như trùng với bài báo.

[Ảnh đã chèn trong tab Google Docs]

Ngân sách chờ — Philly

Constant-Wait và Starburst chồng gần như trùng. Đường Starburst No-TE có chênh lệch chi phí rõ ở một số điểm dù tọa độ JCT rất sát. Trong hai dãy có cùng số đỉnh và cùng thứ tự vẽ, chênh tọa độ chi phí lớn nhất khoảng 0,106746 trên thang 0–1. Đây là đối chiếu hình học, chưa xác nhận cặp cấu hình từ log gốc.

[Ảnh đã chèn trong tab Google Docs]

Tọa độ của cả hai nguồn và bảng khoảng cách đường cong được lưu trong reproduction/report/overlays/. Khoảng cách được đo sau khi chia mỗi trục cho độ rộng hoặc chiều cao khung hiển thị; kết quả đánh giá mức trùng hình học của đường biểu diễn. Việc đối chiếu cùng một cấu hình vẫn cần nhãn tham số hoặc log gốc của tác giả.

Thời gian dựng ảnh chồng và tính khoảng cách đường cong: 2026-11-03 22:31:17 đến 2026-11-03 22:31:18 (UTC+07:00), tổng 0,794 giây cho 2 ảnh. Số đo này gồm đọc/hiệu chuẩn tọa độ, đối chiếu và xuất ảnh; thời gian mô phỏng, kiểm tra bố cục và cập nhật Docs được tính riêng.

