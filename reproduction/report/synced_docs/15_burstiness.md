Nguồn đồng bộ: https://docs.google.com/document/d/1rjhOPMoRO0BcVyg7dYwuV8q6wrOW15Fqd60DylP-9yA/edit?tab=t.6j8n3z1o3b7w

# Hình 15 — Ảnh hưởng của mức độ dồn công việc

## Mô hình tái lập Hình 15

[Ảnh đã chèn trong tab Google Docs]

Hình 15 giữ nguyên tốc độ đến trung bình và thay đổi mức biến động của khoảng cách giữa các công việc thông qua CV. Với mỗi cặp CV và tốc độ đến, kết quả Starburst được so với No-Wait. Các vạch trong sơ đồ minh họa kiểu công việc đến; biểu đồ kết quả được tính từ toàn bộ workload.

Thí nghiệm đã hoàn tất, kiểm tra 208/208 cấu hình và dựng biểu đồ bằng notebook tác giả ngày 02/11/2026.

## 1. Mục tiêu và ý nghĩa thí nghiệm

Hình 15 đánh giá Starburst khi công việc đến không đều. Cùng một tốc độ đến trung bình có thể tạo ra những khoảng dồn nhiều công việc và những khoảng ít công việc. Thí nghiệm xác định sự biến động này ảnh hưởng như thế nào đến tiết kiệm chi phí cloud và thời gian hoàn thành.

## 2. Khái niệm và cách đọc hình

CV là hệ số biến thiên của khoảng thời gian giữa hai lần công việc đến, được tính bằng độ lệch chuẩn chia cho giá trị trung bình. Các mức CV = 1, 2, 4, 8 biểu diễn mức biến động tăng dần. Khoảng cách đến được sinh theo phân bố Gamma với shape = 1/CV² và scale = CV²/λ, trong đó λ là số công việc đến trung bình trong một giờ.

Trục ngang của cả hai biểu đồ là tải hệ thống, tính bằng λ × trung bình(GPU × thời gian chạy) / 512 GPU. Biểu đồ trái biểu diễn tiết kiệm cloud của Starburst so với No-Wait ở cùng CV và tốc độ đến. Chênh lệch chi phí được nhân 2,5 rồi chia cho mức tiết kiệm lớn nhất trên toàn bộ thí nghiệm. Trục “Cost Savings ($)” vì vậy hiển thị giá trị chuẩn hóa 0–1, trong đó 1 tương ứng mức tiết kiệm lớn nhất.

Biểu đồ phải biểu diễn JCT trung bình theo giờ, gồm cả thời gian chờ và thực thi. Bốn đường CV là kết quả Starburst; đường No-Wait là mốc tham chiếu. Tất cả đường được dựng từ dữ liệu mô phỏng local.

## 3. Dữ liệu và cấu hình

Bộ sinh philly_gen tạo 300.000 công việc cho mỗi cấu hình với seed = 1000. Warmup dùng tham số 5.000 ở mỗi đầu theo cửa sổ tính metric của simulator. Cụm có 64 node, mỗi node có 8 GPU và 48 CPU; hàng đợi FIFO, cấp tài nguyên first-fit, loop = 1. Hai chính sách có tên trong mã là zero-1 và linear_cost_filter_cpu-0.076. Có 4 mức CV (1, 2, 4, 8) và 26 tốc độ đến từ 8 đến 92 công việc/giờ theo danh sách gốc, tạo thành 2 × 4 × 26 = 208 cấu hình.

Các công việc được lấy mẫu từ trace Philly và được gán thời điểm đến mới. Workload vì vậy giữ đặc điểm công việc của dữ liệu gốc, đồng thời cho phép điều khiển riêng mức biến động của quá trình đến.

## 4. Phương pháp và cách chạy

Bộ cấu hình lấy từ simulator_scripts/fig14.sh, tương ứng bước burst trong Ralph. Biểu đồ được dựng bằng các ô mã 3–4 của skyburst/notebooks/fig14_ablate_robustness.ipynb, tương ứng Hình 15 trong bài báo ở trang 13 của PDF (trang in 48). Trước khi vẽ, renderer kiểm tra hash của nguồn và trace, tham số, số công việc, metric hữu hạn và tính lại JCT từ dữ liệu từng công việc.

cd C:\Starburst

python reproduction/render_fig15.py --audit-only

python reproduction/render_fig15.py

Hai lệnh kiểm tra và dựng hình đọc checkpoint đã lưu. Quy trình chạy simulator và tiếp tục sau gián đoạn được trình bày tại tab 02 — Cách chạy và kiểm tra.

## 5. Kết quả và đối chiếu bài báo

Đối chiếu trực quan cho thấy biểu đồ local có xu hướng tương tự Hình 15 trong bài báo: CV = 8 đạt đỉnh tiết kiệm chuẩn hóa cao hơn và có JCT thấp hơn CV = 1 trong vùng tải trung bình/cao. JCT lớn nhất trong bộ cấu hình lần lượt là 4,535257; 4,523345; 4,477870; 4,377489 giờ với CV = 1, 2, 4, 8. JCT của No-Wait là 4,084426 giờ trong các cấu hình này.

Ảnh hưởng của CV phụ thuộc tốc độ đến. Tại λ = 32, JCT Starburst tăng từ 4,118196 giờ ở CV = 1 lên 4,161736 giờ ở CV = 8. Tại cùng λ, chi phí cloud chưa chuẩn hóa của cả No-Wait và Starburst cũng thay đổi theo CV. Vì vậy, mức tiết kiệm trong biểu đồ cần được đọc cùng mốc No-Wait của đúng CV và tốc độ đến.

## 6. Bằng chứng và giới hạn

Cả 208 cấu hình đã được kiểm tra hash của nguồn và trace, tham số simulator_spec và số lượng 300.000 công việc mỗi lượt. Sai lệch lớn nhất giữa JCT tính lại và giá trị thống kê lưu là 1,580957587066223 × 10⁻¹³ giờ. Ảnh đã được đối chiếu trực quan với đúng Hình 15 trong PDF, hỗ trợ nhận xét về xu hướng. Mức sai lệch giữa từng điểm local và bài báo còn cần xác minh.

Ảnh được lưu tại reproduction/report/fig15_local/figure15_local.png, cùng metrics.csv, audit.csv, checks.json và PDF dựng từ notebook. Ảnh diagnostic trong thư mục chạy được dùng để theo dõi tiến độ.

## 7. Thời gian chạy

Theo Asia/Saigon, thí nghiệm bắt đầu 02/11/2026 06:17:36 và hoàn tất 22:12:00 cùng ngày; khoảng thời gian lịch là 15 giờ 54 phút 24 giây. Tổng thời gian thực thi ghi trong 208 checkpoint thành công là 47.984,69 giây (13 giờ 19 phút 44,69 giây).

Thí nghiệm có các lần tiến trình bị ngắt rồi tiếp tục. Thời gian ghi trong checkpoint thành công chưa bao gồm đầy đủ các lượt bị ngắt. Nhật ký chưa tách riêng thời gian chạy lại, gián đoạn, kiểm tra và vẽ, nên chưa phân bổ được toàn bộ chênh lệch với thời gian lịch. Lượt dựng ảnh này chưa có log đo riêng thời gian vẽ.

## 8. Biểu đồ kết quả

Biểu đồ trái biểu diễn tiết kiệm cloud chuẩn hóa; biểu đồ phải biểu diễn JCT trung bình theo tải hệ thống. Số liệu được tính từ 208 cấu hình mô phỏng local và vẽ bằng notebook tác giả.

[Ảnh đã chèn trong tab Google Docs]

## Đối chiếu trực tiếp với đường trong bài báo

Nét liền là kết quả mô phỏng local; nét đứt là đường trích từ đúng PDF bài báo. Cùng màu biểu diễn cùng chính sách. Với hình có nhiều nhánh, dấu tròn và dấu chéo phân biệt các biến thể thí nghiệm.

Hai biểu đồ mức độ dồn công việc

Các đường theo CV và đường No-Wait chồng gần như trùng với bài báo.

[Ảnh đã chèn trong tab Google Docs]

Tọa độ của cả hai nguồn và bảng khoảng cách đường cong được lưu trong reproduction/report/overlays/. Khoảng cách được đo sau khi chia mỗi trục cho độ rộng hoặc chiều cao khung hiển thị; kết quả đánh giá mức trùng hình học của đường biểu diễn. Việc đối chiếu cùng một cấu hình vẫn cần nhãn tham số hoặc log gốc của tác giả.

Thời gian dựng ảnh chồng và tính khoảng cách đường cong: 2026-11-03 22:31:19 đến 2026-11-03 22:31:20 (UTC+07:00), tổng 0,667 giây cho 1 ảnh. Số đo này gồm đọc/hiệu chuẩn tọa độ, đối chiếu và xuất ảnh; thời gian mô phỏng, kiểm tra bố cục và cập nhật Docs được tính riêng.

