Nguồn đồng bộ: https://docs.google.com/document/d/1rjhOPMoRO0BcVyg7dYwuV8q6wrOW15Fqd60DylP-9yA/edit?tab=t.75s1si3ogkex

# Hình 16 — Thuật toán hàng đợi và cấp tài nguyên

## Mô hình tái lập Hình 16

[Ảnh đã chèn trong tab Google Docs]

Hình 16 đánh giá hai bước của bộ lập lịch: chọn công việc được xét trước và chọn vị trí cấp tài nguyên cho công việc đó. Nhóm thứ nhất so sánh FIFO, SJF và EDF; nhóm thứ hai so sánh first-fit với best-fit. Mỗi nhóm được khảo sát qua 17 giá trị waiting factor trên cùng kiểu workload.

Thí nghiệm đã hoàn tất, kiểm tra và dựng ảnh cho 51/51 cấu hình hàng đợi và 34/34 cấu hình cấp tài nguyên. Báo cáo cập nhật ngày 03/11/2026.

## 1. Mục tiêu và cách đọc

Hình 16 so sánh chi phí cloud và JCT khi thay đổi cách xét hàng đợi hoặc cách cấp tài nguyên. FIFO/FCFS xét công việc đến trước; SJF ưu tiên công việc có thời gian thực thi ngắn; EDF ưu tiên công việc có hạn chờ sớm nhất. First-fit chọn vị trí phù hợp đầu tiên, còn best-fit chọn vị trí phù hợp có phần tài nguyên còn dư ít hơn. Trục ngang là JCT trung bình theo giờ; trục dọc là chi phí cloud chia cho giá trị lớn nhất của dữ liệu vẽ. Dù notebook giữ nhãn “%”, giá trị hiển thị dùng thang 0–1. Các dấu trên đường chỉ waiting factor = 0,08; toàn bộ đường lấy từ mô phỏng local.

## 2. Dữ liệu và cấu hình

Bộ sinh philly_gen tạo 300.000 công việc mỗi lượt với tốc độ đến 32 công việc/giờ, seed = 1337 và cụm 64 node; loop = 1. Nhóm hàng đợi có 3 thuật toán × 17 waiting factor = 51 cấu hình; nhóm cấp tài nguyên có 2 thuật toán × 17 waiting factor = 34 cấu hình. Nguồn cấu hình là simulator_scripts/fig15.sh. Các ô mã 3–4 và 7–8 của skyburst/notebooks/fig15_ablate_queue_binpack.ipynb dựng hai biểu đồ tương ứng Hình 16 trong bài báo.

## 3. Cách chạy

Từ C:\Starburst:

python reproduction/render_fig16.py --panel scheduling

python reproduction/render_fig16.py --panel binpacking

Hai lệnh đọc checkpoint đã lưu, kiểm tra hash của nguồn và trace, đối chiếu tham số và tính lại JCT trước khi dựng biểu đồ.

## 4. Kết quả tại waiting factor 0,08

FIFO: JCT 4,105550 giờ, raw cloud cost 35739,578889.

SJF: JCT 4,109108 giờ, raw cloud cost 34037,589722.

EDF: JCT 4,108033 giờ, raw cloud cost 30662,115278.

First-fit: JCT 4,105550 giờ, raw cloud cost 35739,578889.

Best-fit: JCT 4,105175 giờ, raw cloud cost 37024,890833.

Tại waiting factor = 0,08, EDF có chi phí thấp hơn FIFO và JCT cao hơn một ít. Best-fit có JCT thấp hơn first-fit nhưng chi phí cao hơn. Kết quả thể hiện sự đánh đổi của từng lựa chọn trong cấu hình đã đo.

## 5. Bằng chứng và giới hạn

Cả 51 checkpoint hàng đợi và 34 checkpoint cấp tài nguyên đã được kiểm tra hash của nguồn và trace, tham số simulator_spec và số lượng 300.000 công việc mỗi lượt. Sai lệch lớn nhất khi tính lại JCT là 1,5543122344752192 × 10⁻¹³ giờ ở cả hai nhóm. Ảnh PNG/PDF được dựng từ notebook và đã được xem tại máy chạy. Việc đối chiếu trực tiếp với PDF bài báo còn chờ thực hiện do tệp tham chiếu trên ổ J: chưa truy cập được trong lượt kiểm tra này.

## 6. Thời gian chạy (Asia/Saigon)

Nhóm hàng đợi: bắt đầu 02/11/2026 22:12:07, hoàn tất 03/11/2026 10:35:21; khoảng thời gian lịch là 12 giờ 23 phút 14 giây. Tổng thời gian thực thi ghi trong 51 checkpoint thành công là 8625,1185 giây (2 giờ 23 phút 45,12 giây).

Nhóm cấp tài nguyên: bắt đầu 03/11/2026 10:35:27, hoàn tất 13:48:16 cùng ngày; khoảng thời gian lịch là 3 giờ 12 phút 49 giây. Tổng thời gian thực thi ghi trong 34 checkpoint thành công là 7511,4911 giây (2 giờ 5 phút 11,49 giây).

Quá trình chạy có gián đoạn và được tiếp tục từ checkpoint. Nhật ký chưa tách riêng thời gian chạy lại, khoảng dừng, kiểm tra và vẽ; vì vậy phần chênh lệch với thời gian lịch chưa được phân bổ chi tiết.

## 7. Biểu đồ và tệp kết quả

Hai biểu đồ lần lượt trình bày kết quả so sánh thuật toán hàng đợi và thuật toán cấp tài nguyên. Ảnh, bảng số liệu và tệp kiểm tra được lưu tại reproduction/report/fig16_local/scheduling/ và reproduction/report/fig16_local/binpacking/.

[Ảnh đã chèn trong tab Google Docs]

[Ảnh đã chèn trong tab Google Docs]


