Nguồn đồng bộ: https://docs.google.com/document/d/1rjhOPMoRO0BcVyg7dYwuV8q6wrOW15Fqd60DylP-9yA/edit?tab=t.9g4awk1ryrac

# THỬ NGHIỆM STARBURST TRÊN MÁY TRẠM

## 1. Mục tiêu và chính sách chờ

Thử nghiệm này sử dụng bộ lập lịch Starburst trên cụm Kubernetes Kind để quan sát cách công việc được chạy tại cụm nội bộ hoặc chuyển sang cloud. Cấu hình thu gọn phù hợp với máy trạm. Các thí nghiệm Hình 7–16 sử dụng bộ mô phỏng skyburst với dữ liệu và cấu hình riêng.

Trong đợt thử nghiệm này, hệ thống triển khai và so sánh đầy đủ 4 chiến lược chính sách chờ:

Chính sách No-Wait (Ký hiệu: zero):

Công thức thời gian chờ tối đa: w(j) = 5 giây (ngưỡng tối thiểu của hệ thống).

Cơ chế hàng đợi: FIFO, không có vòng lặp đảo thứ tự (loop: False).

No-Wait cấp thời gian chờ 5 giây theo hàm ZeroWaitingPolicy. Nếu cụm chưa có chỗ khi hết ngân sách này, bộ lập lịch có thể chuyển công việc sang cloud. Chính sách này hạn chế thời gian chờ tại cụm nội bộ và thường tăng lượng công việc chạy trên cloud.

Chính sách Constant-Wait (Ký hiệu: constant):

Công thức thời gian chờ tối đa: w(j) = hằng số cố định (khoảng 12.5 giây, tương ứng 25% thời lượng chạy trung bình).

Cơ chế hàng đợi: FIFO, không có vòng lặp đảo thứ tự (loop: False).

Constant-Wait đặt cùng một ngân sách chờ cho mọi công việc. Công việc được chạy trên cụm ngay khi có đủ tài nguyên; nếu hết ngân sách chờ mà chưa chạy được thì được xem xét chuyển sang cloud.

Chính sách Starburst Compute (Ký hiệu: compute):

Công thức thời gian chờ tối đa: w(j) = hệ số alpha x CPU yêu cầu x Thời lượng chạy dự kiến (Duration).

Cơ chế hàng đợi: FIFO, bật loop để xét các công việc phía sau khi công việc đầu hàng chưa được cấp tài nguyên.

Compute-Wait cấp ngân sách chờ theo tích tài nguyên yêu cầu và thời gian chạy dự kiến. Công việc có tích này lớn được phép chờ lâu hơn để có cơ hội chạy tại cụm nội bộ. Khi bật loop, bộ lập lịch có thể xét các công việc phía sau nếu công việc đầu hàng đợi chưa được cấp tài nguyên.

Chính sách Star-Wait (tệp starburst-note.yaml, ký hiệu star)

Với công việc CPU đã được preempt: w(j) = 1,8 × beta × CPU yêu cầu. Với công việc GPU đã được preempt: w(j) = 3 × beta × GPU yêu cầu. Công việc chưa được preempt dùng ngân sách 5 giây.

Cơ chế hàng đợi: FIFO, bật loop để xét các công việc phía sau khi công việc đầu hàng chưa được cấp tài nguyên.

Star-Wait dùng trạng thái preempt và nhu cầu tài nguyên để xác định ngân sách chờ. Ở nhánh đã được preempt, công thức không cần thời gian chạy dự kiến.

## 2. Ghi nhận thử nghiệm kết nối cloud

Ghi chép thử nghiệm mô tả việc gửi công việc lên AWS EC2 ở Sydney. Trong checkout được rà soát, SkyPilotManager cấu hình sky.GCP(); YAML phát hành dùng seed 13 và thời gian nạp 10.800 giây. Cấu hình AWS và cấu hình thu gọn dưới đây cần được lưu cùng log của đúng lượt triển khai.

Cấu hình định danh và driver đám mây:

Tích hợp SkyPilot Cloud Driver với bộ thông tin định danh AWS Access Key / Secret Key hợp lệ.

Thiết lập trung tâm dữ liệu mục tiêu tại khu vực Châu Á - Thái Bình Dương (Sydney, mã vùng: ap-southeast-2).

Kích hoạt Cloud Bursting thực tế:

Cụm Kind On-premise được nạp đầy tải với các tác vụ ban đầu chiếm trọn 14 vCPUs của worker node.

Khi các tác vụ tiếp theo (ví dụ: job-18, job-21, job-22, job-23) đến và bị quá thời gian chờ quy định trong hàng đợi, Scheduler đã tự động gọi SkyPilot để kích hoạt hạ tầng Cloud.

Trên bảng điều khiển AWS Console Sydney, hệ thống đã tự động tạo và vận hành máy ảo EC2 thật (loại instance: t3.small).

Tác vụ được nạp container, thực thi thành công trên AWS và máy ảo được tự động hủy (terminate) sau khi hoàn thành để tối ưu hóa chi phí.

Ghi nhận kết nối này cần được đối chiếu với log khởi tạo, thực thi và hủy máy của lượt AWS tương ứng.

## 3. Điều chỉnh cấu hình cho máy trạm

Khi đưa mã nguồn gốc của tác giả về môi trường máy trạm cá nhân, hệ thống gặp phải các giới hạn kỹ thuật không thể chạy được nếu giữ nguyên cấu hình ban đầu:

Các vấn đề ở bản gốc:

Với quy đổi CPU = 3 × GPU, công việc 8 GPU cần 24 vCPU, vượt mức 14 vCPU khả dụng của worker được mô tả. Công việc đó không thể được xếp lên worker này. Tập kích thước công việc được thu gọn để phù hợp với tài nguyên máy trạm.

Cấu hình phát hành nạp công việc trong 10.800 giây và đặt thời gian chạy trung bình 2.700 giây. Bản thử nghiệm thu gọn rút ngắn các khoảng này để thuận tiện quan sát và kiểm tra bộ lập lịch.

Cấu hình thu gọn được mô tả trong phần này gồm các thay đổi sau:

Khống chế danh sách tài nguyên: Giới hạn danh sách kích cỡ GPU thành [1, 2, 4] với tỷ lệ phân phối [0.6, 0.3, 0.1].

Tác vụ 1 GPU tương ứng: 3 vCPUs (chiếm 21% sức chứa của cụm Kind).

Tác vụ 2 GPU tương ứng: 6 vCPUs (chiếm 43% sức chứa của cụm Kind).

Công việc cỡ 4 GPU quy đổi thành 12 vCPU, khoảng 86% mức 14 vCPU khả dụng. Giới hạn kích thước [1, 2, 4] giúp từng công việc vừa với worker theo phép quy đổi đang dùng.

Cấu hình thu gọn được ghi trong báo cáo đặt thời gian chạy trung bình 50 giây, giới hạn 35–65 giây, nạp công việc trong 75 giây và khoảng đến 3 giây. Số công việc và thời gian hoàn tất thực tế cần lấy từ log từng lượt.

Bốn cấu hình được mô tả cùng dùng random_seed = 42 để tạo workload có thể so sánh. Khi đánh giá chênh lệch giữa các chính sách, cần đối chiếu danh sách công việc và tài nguyên cụm của từng lượt.

## 4. Chỉ số đánh giá và cách xử lý log

Công thức tính toán chỉ số đánh giá: Hệ thống sử dụng các công thức đo lường chuẩn hóa từ module phân tích (plot_utils.py):

Thời gian hoàn thành tác vụ (Job Completion Time - JCT): JCT = Thời điểm hoàn thành - Thời điểm tác vụ xuất hiện = Thời gian chạy (Runtime) + Thời gian chờ (Waiting Time).

Chi phí đám mây (Cloud Cost): Cloud Cost = Số lượng tài nguyên (GPU/CPU) x Thời gian chạy trên Cloud (Runtime).

Hàm compute_stats trong plot_utils.py mặc định dùng warmup_jobs = 5. Điều kiện lọc giữ chỉ số job từ w đến n − w, gồm cả hai đầu. Với 25 job đánh số 0–24 và w = 5, cửa sổ này có 16 job, từ 5 đến 20. Số job đưa vào tính metric phải được xác nhận từ output thực tế.

Phạm vi đo của chế độ log và SkyPilot

Chế độ log ghi nhận các công việc được chuyển sang cloud để phân tích quyết định của bộ lập lịch. Chế độ SkyPilot gửi yêu cầu khởi tạo và chạy công việc trên hạ tầng cloud.

Thời điểm cloud tiếp nhận công việc được đọc từ log. Thời gian hoàn thành thực tế còn chịu ảnh hưởng của quá trình khởi tạo máy, chuẩn bị môi trường và thực thi.

Hàm phân tích log dựng thời gian chạy cloud từ các trường sự kiện và thời lượng đã khai báo. Metric tính theo cách này cần được phân biệt với thời gian và chi phí đo trực tiếp trên dịch vụ cloud.

Để so sánh log với SkyPilot, cần chạy cùng workload và tài nguyên, thu thời điểm bắt đầu/kết thúc cùng số liệu chi phí của từng lượt. Báo cáo hiện chưa có bảng đo ghép cặp cho so sánh này.

## 5. Cách đọc các biểu đồ lịch chạy

Hệ thống đã thực thi hoàn chỉnh 4 đợt chạy tương ứng với 4 chính sách chờ và tạo ra biểu đồ thông qua notebook plot_real.ipynb.

Quy ước giải thích biểu đồ Spacetime Gantt Chart:

Trục ngang (X): Trục thời gian thực thi của hệ thống.

Trục dọc (Y): Chỉ mục phân bổ tài nguyên. Các đường thẳng nằm ngang màu nâu đậm biểu thị ranh giới giữa các Node (mỗi Node tương ứng 8 khe tài nguyên).

Vùng nằm phía dưới đường viền nâu cao nhất: Là các tác vụ thực thi thành công trên cụm nội bộ On-premise (Kind).

Vùng xếp chồng lên phía trên đường viền nâu cao nhất: Là các tác vụ bị tràn tải (Spillover) đẩy lên Cloud.

Chiều cao các khối hộp: Thể hiện độ lớn tài nguyên của từng tác vụ (cao 1 tầng tương ứng job nhỏ 1 GPU/3 CPU, cao 2 tầng tương ứng job vừa 2 GPU/6 CPU, cao 4 tầng tương ứng job lớn 4 GPU/12 CPU).

Chính sách No-Wait (no-wait.yaml)

Giá trị đầu vào cấu hình (YAML):

Tên tệp tin: no-wait.yaml

workload_type: artifact_eval

submit_time: 75 (giây)

random_seed: 42

arrival_dist: uniform

arrival_param: 3.0 (giây/tác vụ)

min_arrival_time: 1

mean_duration: 50 (giây)

min_duration: 35

max_duration: 65

gpu_dist: [0.6, 0.3, 0.1]

gpu_sizes: [1, 2, 4]

image: alpine:latest

waiting_policy: [zero]

waiting_coeff: -1

waiting_budget: 0.25

queue_policy: fifo

loop: False

min_waiting_time: 5

clusters: onprem: {cluster_type: k8, cluster_name: local}; cloud: {cluster_type: log, cluster_name: cloud}

[Ảnh đã chèn trong tab Google Docs]

Biểu đồ No-Wait được mô tả với ranh giới cụm ở Y = 17, tương ứng 2 node, và 3 công việc chuyển sang cloud. Các lượt phía dưới được mô tả với 4 node, nên chênh lệch số công việc lên cloud còn chịu ảnh hưởng của kích thước cụm.

Chính sách Constant-Wait (constant-wait.yaml)

Giá trị đầu vào cấu hình (YAML):

Tên tệp tin: constant-wait.yaml

workload_type: artifact_eval

submit_time: 75 (giây)

random_seed: 42

arrival_dist: uniform

arrival_param: 3.0 (giây/tác vụ)

min_arrival_time: 1

mean_duration: 50 (giây)

min_duration: 35

max_duration: 65

gpu_dist: [0.6, 0.3, 0.1]

gpu_sizes: [1, 2, 4]

image: alpine:latest

waiting_policy: [constant]

waiting_coeff: -1 (hệ thống tự động tính toán hệ số chờ cố định: 0.25 x 50s = 12.5 giây)

waiting_budget: 0.25

queue_policy: fifo

loop: False

min_waiting_time: 5

clusters: onprem: {cluster_type: k8, cluster_name: local}; cloud: {cluster_type: log, cluster_name: cloud}

[Ảnh đã chèn trong tab Google Docs]

Biểu đồ Constant-Wait được mô tả với 4 node, ranh giới Y = 33 và các công việc nằm trong vùng cụm nội bộ. Ngân sách 12,5 giây là thời gian chờ tối đa; công việc có thể chạy sớm hơn khi có chỗ. JCT trung bình và chi phí cần được đọc từ bảng metric của lượt này.

Chính sách Starburst Compute (starburst.yaml)

Giá trị đầu vào cấu hình (YAML):

Tên tệp tin: starburst.yaml

workload_type: artifact_eval

submit_time: 75 (giây)

random_seed: 42

arrival_dist: uniform

arrival_param: 3.0 (giây/tác vụ)

min_arrival_time: 1

mean_duration: 50 (giây)

min_duration: 35

max_duration: 65

gpu_dist: [0.6, 0.3, 0.1]

gpu_sizes: [1, 2, 4]

image: alpine:latest

waiting_policy: [compute]

waiting_coeff: -1 (hệ thống tự động tính hệ số tỷ lệ nghịch với kích thước trung bình)

waiting_budget: 0.25

queue_policy: fifo

loop: True (cho phép xét tiếp công việc phía sau trong hàng đợi)

min_waiting_time: 5

clusters: onprem: {cluster_type: k8, cluster_name: local}; cloud: {cluster_type: log, cluster_name: cloud}

[Ảnh đã chèn trong tab Google Docs]

Biểu đồ Compute-Wait được mô tả với 4 node và 1 công việc chuyển sang cloud. Ngân sách chờ phụ thuộc vào tài nguyên và thời gian chạy dự kiến; cơ chế loop cho phép xét tiếp các công việc phía sau. Mức tiết kiệm và mức tăng JCT cần được so trên cùng workload và kích thước cụm.

Chính sách Starburst-Note (starburst-note.yaml)

Giá trị đầu vào cấu hình (YAML):

Tên tệp tin: starburst-note.yaml

workload_type: artifact_eval

submit_time: 75 (giây)

random_seed: 42

arrival_dist: uniform

arrival_param: 3.0 (giây/tác vụ)

min_arrival_time: 1

mean_duration: 50 (giây)

min_duration: 35

max_duration: 65

gpu_dist: [0.6, 0.3, 0.1]

gpu_sizes: [1, 2, 4]

image: alpine:latest

waiting_policy: [star]

waiting_coeff: -1

waiting_budget: 0.25

queue_policy: fifo

loop: True (cho phép xét tiếp công việc phía sau trong hàng đợi)

min_waiting_time: 5

clusters: onprem: {cluster_type: k8, cluster_name: local}; cloud: {cluster_type: log, cluster_name: cloud}

[Ảnh đã chèn trong tab Google Docs]

Biểu đồ Star-Wait được mô tả với 4 node và 3 công việc chuyển sang cloud. Với công việc CPU đã được preempt, ngân sách chờ tỷ lệ với số CPU. Những công việc chưa được preempt dùng thời gian chờ 5 giây theo mã nguồn hiện tại.

## 6. Đánh giá và công việc cần bổ sung

### 6.1. Phạm vi kết quả

Các biểu đồ giúp quan sát công việc chạy ở đâu, chờ trong bao lâu và khi nào được chuyển sang cloud. Kết luận so sánh hiệu quả cần dựa vào metric của các lượt có cùng workload và tài nguyên.

Phần kết nối AWS cần kèm log SkyPilot, thông tin tài nguyên và thời điểm thực thi để xác nhận quá trình gửi, chạy và kết thúc công việc.

Điều chỉnh kích thước công việc giúp cấu hình phù hợp với worker máy trạm. Đây là thay đổi điều kiện thử nghiệm, cần được ghi riêng khi so với cấu hình phát hành.

Bốn biểu đồ minh họa hành vi của các chính sách trên những lượt được mô tả. Cần thống nhất số node trước khi quy chênh lệch kết quả cho chính sách chờ.

### 6.2. Điều kiện đánh giá trên hạ tầng thực

Một lượt đánh giá trên hạ tầng thực cần xác định rõ cấu hình máy, loại công việc, chính sách chờ và cách đo thời gian, chi phí.

Chọn loại máy và tài nguyên dựa trên yêu cầu thực thi của workload; lưu cấu hình thực tế của từng lượt để đối chiếu.

Dùng cùng danh sách công việc, thời điểm đến và nhu cầu tài nguyên khi so các chính sách. Xác định rõ phạm vi đo có gồm khởi tạo máy và truyền dữ liệu hay không.

Chi phí triển khai cần lấy từ tài nguyên thực sử dụng và số liệu tính cước của lượt chạy. Phần này chưa có số đo chi phí cloud thực tế để tổng hợp.

Thử nghiệm thu gọn hỗ trợ kiểm tra quá trình điều phối trên máy trạm. Đánh giá hiệu quả trên quy mô lớn được trình bày riêng trong các thí nghiệm mô phỏng Hình 7–16.


