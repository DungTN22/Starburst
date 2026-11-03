Nguồn đồng bộ: https://docs.google.com/document/d/1rjhOPMoRO0BcVyg7dYwuV8q6wrOW15Fqd60DylP-9yA/edit?tab=t.0

# 01. Chuẩn bị dữ liệu và nguồn thực nghiệm

Cập nhật ngày 03/11/2026. Phần này trình bày nguồn dữ liệu và các bước chuẩn bị cho thí nghiệm mô phỏng Starburst.

## 1. Mục đích và phạm vi

Bước chuẩn bị nhằm tạo đầu vào có nguồn gốc xác định, đúng định dạng và có thể sử dụng lại cho các lần mô phỏng. Khi so sánh chính sách lập lịch, workload cần được giữ nhất quán để khác biệt về chi phí cloud và thời gian hoàn thành job có thể được đánh giá trong cùng điều kiện.

Bản tái lập dùng chương trình mô phỏng và quy trình xử lý trace do tác giả phát hành. Dữ liệu đầu vào gồm lịch sử job hoặc workload sinh từ lịch sử đó. Kết quả được tạo bằng cách chạy chương trình trên máy local, sau đó dùng PDF bài báo để đối chiếu.

## 2. Nguồn dữ liệu và vai trò

| Nguồn | Tệp đầu vào | Vai trò |
| --- | --- | --- |
| Philly | philly-traces/trace-data/cluster_job_log | Lịch sử job GPU; dùng trực tiếp hoặc làm nguồn lấy mẫu cho philly_gen. |
| Helios, cụm Venus | HeliosData/data/Venus/cluster_log.csv | Lịch sử job có thông tin GPU, CPU, số node và thời gian; dùng trực tiếp hoặc làm nguồn cho helios_gen. |
| Mã và notebook tác giả | simulator_scripts/, skyburst/, skyburst/notebooks/ | Xác định bộ cấu hình, cách sinh workload, metric và công thức vẽ. |

README của tác giả chỉ dẫn ba nguồn chính: kho dữ liệu Philly traces, HeliosData và kho mã Starburst. Các nguồn này cung cấp lịch sử job, quy tắc xử lý dữ liệu và mã thực hiện thí nghiệm.

Mã tái lập được lưu tại C:\Starburst và công bố ở nhánh phuc. Phiên bản mã tác giả làm mốc là commit 39a380a451619dd99bb03bbab14b8012f3f2bd4b. Thư mục reproduction/ bổ sung chương trình chạy thí nghiệm, lưu checkpoint, kiểm tra và lập báo cáo; chương trình mô phỏng của tác giả nằm trong skyburst/.

## 3. Phân biệt trace thực và workload sinh từ trace

Trace thực, với tên dataset philly hoặc helios, gồm các job hợp lệ được sắp theo thời điểm gửi. Thời gian đến được quy về số giờ kể từ job đầu tiên. Cách phát lại này giữ diễn biến job đến trong trace sau xử lý và được dùng để đánh giá trên lịch sử vận hành.

Workload sinh từ trace, với tên dataset philly_gen hoặc helios_gen, được tạo bằng cách lấy mẫu có hoàn lại các đặc tính job và sinh lại thời điểm đến. Khoảng cách giữa hai job đến tuân theo phân bố Gamma có shape = 1/CV² và scale = CV²/λ, tương ứng khoảng cách trung bình 1/λ và hệ số biến thiên CV.

λ là tốc độ job đến trung bình, đơn vị job/giờ. CV là độ lệch chuẩn chia cho trung bình của khoảng cách giữa các lần đến; CV lớn hơn thể hiện mức biến động lớn hơn. Seed là giá trị khởi tạo bộ sinh số ngẫu nhiên. Cùng seed, dữ liệu nguồn và mã giúp tái tạo workload trong cùng môi trường chạy.

Ví dụ, cấu hình 300.000 job và λ = 32 tạo một tập job mới có tốc độ đến trung bình 32 job/giờ. Các đặc tính job được lấy mẫu từ Philly, còn chuỗi thời điểm đến được sinh lại. Các generator khác, như gen_gpu, có quy tắc riêng và được xác định theo tên dataset trong manifest.

## 4. Tiền xử lý và cấu trúc đầu vào simulator

Quy tắc được lấy từ skyburst/job_generator.py và các loader trong skyburst/traces/. Philly giữ job có runtime xác định và trạng thái Pass. Helios giữ job có runtime xác định và trạng thái COMPLETED hoặc TIMEOUT. Sau đó chương trình sắp theo thời điểm gửi và tạo các đối tượng Job.

| Trường | Ý nghĩa |
| --- | --- |
| idx | Chỉ số job dùng để theo dõi và chọn cửa sổ đánh giá. |
| arrival | Thời điểm job đến trong thời gian mô phỏng, đơn vị giờ. |
| runtime | Thời gian thực thi của job, đơn vị giờ sau xử lý. |
| resources | Nhu cầu GPU và các tài nguyên được generator tương ứng cung cấp. |
| cost | Đại lượng chi phí theo hàm của simulator; việc đổi đơn vị và chuẩn hóa được giải thích riêng tại từng hình. |

Trong các lượt trace thực đã kiểm tra của bản tái lập, tập sau xử lý có 83.154 job Philly và 170.384 job Helios. Đây là số job đầu vào simulator, không phải số dòng raw trace hay số job cuối cùng dùng tính metric sau warmup.

## 5. Bố trí tệp và môi trường thực thi

Ralph gọi loader gốc sử dụng thư mục home. Trên máy hiện tại, hai tệp đã có tại:

C:\Users\hongp\philly-traces\trace-data\cluster_job_log

C:\Users\hongp\HeliosData\data\Venus\cluster_log.csv

Kích thước tệp được kiểm tra: Philly 38.967.002 byte; Helios 25.108.746 byte. Kích thước hỗ trợ phát hiện tải thiếu nhưng không thay thế kiểm tra SHA-256. Nếu clone bằng Git LFS, cần tải nội dung thật và giải nén archive; tệp pointer LFS chưa phải trace có thể đọc.

Mã, runner và tài liệu đặt trong C:\Starburst. Checkpoint và log chạy mới đặt trong reproduction_results/; ảnh, CSV tổng hợp và kiểm tra công bố đặt trong reproduction/report/. Các adapter Hình 7/8 hỗ trợ --trace-dir; Ralph hiện dùng đường dẫn home của loader gốc.

Các lượt Ralph đã thực hiện dùng Python 3.13. Thư viện cho phần tái lập được liệt kê trong reproduction/requirements.txt. Môi trường mới được tạo riêng và ghi lại phiên bản thư viện để giữ khả năng lặp lại của các lượt chạy.

## 6. Tham số cần ghi trước mỗi thí nghiệm

Cấu hình của mỗi thí nghiệm gồm dataset, seed, số job, arrival rate và CV nếu sinh workload, tài nguyên cụm, chính sách, warmup và bộ lọc cấu hình. Hình 7 dùng trace thực với seed 1994; Hình 8 dùng 300.000 job sinh từ trace với seed 1337; Hình 15 khảo sát burstiness với seed 1000. Các tham số này được lưu trong manifest của từng sweep.

Warmup = 5.000 loại vùng đầu và cuối khỏi phép đo theo điều kiện chọn chỉ số trong code. Cửa sổ đo được xác định bằng đúng mask của tác giả; chẳng hạn idx ≥ warmup và idx ≤ N − warmup giữ cả cận trên. Số job được đo được đếm từ mask áp dụng trong code.

## 7. Kiểm tra trước khi chạy và nguyên tắc resume

Kiểm tra tệp: xác nhận đúng tên và đường dẫn, nội dung đọc được, số job sau lọc phù hợp. Với PowerShell, có thể kiểm tra hash bằng:

Get-FileHash "$env:USERPROFILE\philly-traces\trace-data\cluster_job_log" -Algorithm SHA256

Get-FileHash "$env:USERPROFILE\HeliosData\data\Venus\cluster_log.csv" -Algorithm SHA256

Kiểm tra cấu hình: script và filter xác định danh sách cấu hình cuối cùng. Lệnh dry-run liệt kê bộ cấu hình; lượt smoke test dùng ít job để kiểm tra đường dẫn dữ liệu và khả năng thực thi trước khi chạy toàn bộ thí nghiệm.

Kiểm tra nguồn: manifest lưu cấu hình cùng hash của trace và mã nguồn. Checkpoint được sử dụng tiếp khi tương thích với manifest. Nếu hash thay đổi, cần xác định nguyên nhân hoặc tách thành một bộ kết quả mới để giữ đúng nguồn gốc của từng lượt chạy.

Kiểm tra tiến trình: xem PID, status và log trước khi khởi chạy để tránh hai controller ghi cùng output. Checkpoint đã lưu hoàn chỉnh được giữ lại; lượt bị ngắt chưa có checkpoint hợp lệ sẽ được chạy lại.

## 8. Tiêu chí nghiệm thu bước chuẩn bị

Đầu vào sẵn sàng khi: trace có nội dung thật và đọc được; quy tắc xử lý đã xác định; số job sau xử lý được kiểm tra; cấu hình được xuất đúng grid/filter; hash dữ liệu và mã được lưu; thư mục output có đủ dung lượng và không có controller ghi trùng. Các bước tính metric, dựng hình và đối chiếu bài báo được trình bày tại tab 02 và tab của từng hình.

Nguồn của phần chuẩn bị gồm README.md, reproduction/README.md, skyburst/job_generator.py, skyburst/traces/philly.py, skyburst/traces/helios.py, simulator_scripts/ và manifest của các lượt chạy. Thời gian mô phỏng được trình bày tại từng tab hình. Thời gian tải và chuẩn bị dữ liệu chưa có log đo riêng.


