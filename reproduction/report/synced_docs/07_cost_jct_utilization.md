Nguồn đồng bộ: https://docs.google.com/document/d/1rjhOPMoRO0BcVyg7dYwuV8q6wrOW15Fqd60DylP-9yA/edit?tab=t.ipkql3561avi

# Tái lập Hình 7 — Starburst

Phần này trình bày mục tiêu, cách tổ chức thí nghiệm, dữ liệu đầu vào, kết quả và căn cứ đánh giá Hình 7.

## Mô hình tái lập Hình 7

[Ảnh đã chèn trong tab Google Docs]

Mỗi bộ dữ liệu Helios và Philly được chạy riêng với 160 cấu hình. Chương trình mô phỏng ghi kết quả từng cấu hình để tính các chỉ số và dựng bốn biểu đồ. Với Philly, khoảng thời gian giữa job đầu và job cuối còn khác giá trị trong notebook; ảnh hưởng của sai khác này được trình bày ở mục giới hạn.

Quét tham số (sweep) là chạy mô phỏng lần lượt với các tổ hợp tham số đã xác định. Trong Hình 7, mỗi tổ hợp gồm một kích thước cluster và một chính sách chờ.

## 1. Mục tiêu thí nghiệm

Thí nghiệm sử dụng mã nguồn và dữ liệu công khai của tác giả để đánh giá sự đánh đổi giữa chi phí thuê cloud, thời gian hoàn thành công việc và mức sử dụng GPU khi tải hệ thống thay đổi.

Bản tái lập cung cấp số liệu có thể truy nguyên về dữ liệu, cấu hình và mã nguồn, đồng thời làm cơ sở để nghiên cứu các cải tiến sau này. Phạm vi hiện tại là kiểm tra và trình bày lại phương pháp đã công bố.

Hình 7 được tái lập bằng cách chạy lại chương trình mô phỏng của tác giả với dữ liệu Helios và Philly. Từ kết quả chạy, tính chi phí sử dụng cloud, thời gian hoàn thành công việc và mức sử dụng GPU, sau đó vẽ biểu đồ để so sánh với kết quả trong bài báo.

## 2. Nội dung đánh giá và cách đọc hình

Hình 7 so sánh năm cấu hình hệ thống ở nhiều mức tải. Ba nội dung đánh giá là mức giảm chi phí cloud, mức tăng thời gian hoàn thành công việc (JCT) và khả năng tận dụng GPU của cluster.

| Biểu đồ | Chỉ số được biểu diễn | Cách đọc |
| --- | --- | --- |
| ① Cost savings ($) | Chênh lệch chi phí cloud so với No-Wait, quy đổi theo notebook. | Giá trị cao hơn biểu thị tiết kiệm nhiều hơn. Giá trị âm cho biết chi phí cao hơn No-Wait. |
| ② Cost savings (%) | Tỷ lệ giảm chi phí cloud so với No-Wait cùng số node. | Tiết kiệm 67% tương ứng chi phí còn khoảng 33% so với No-Wait. |
| ③ Average JCT (hours) | Thời gian trung bình từ lúc job đến đến lúc hoàn thành. | Càng thấp càng nhanh. Đọc cùng biểu đồ chi phí để thấy đánh đổi. |
| ④ GPU cluster utilization | Tỷ lệ năng lực GPU được sử dụng tại cluster. | Giá trị 0,78 tương ứng sử dụng khoảng 78% năng lực GPU nội bộ. |

Chi phí và JCT cần được xem xét cùng nhau: một cấu hình phù hợp khi mức tiết kiệm đáp ứng yêu cầu chi phí và thời gian hoàn thành vẫn nằm trong giới hạn chấp nhận được. Mức sử dụng GPU giúp giải thích khả năng tận dụng tài nguyên nội bộ.

Trục X chung biểu diễn tải hệ thống s = tổng GPU-hour / (khoảng thời gian giữa job đầu và job cuối × số node × 8). Một GPU-hour tương ứng một GPU hoạt động trong một giờ. Tải s là tỷ lệ giữa nhu cầu tính toán trung bình và năng lực GPU danh nghĩa của cluster.

Thí nghiệm giữ cùng bộ công việc và giảm số node để tăng tải. s < 1 biểu thị nhu cầu trung bình dưới năng lực danh nghĩa; s > 1 biểu thị nhu cầu vượt năng lực. Khi s < 1, một số job vẫn có thể chuyển lên cloud do tải đến dồn cục bộ, tài nguyên bị phân mảnh hoặc job đầu hàng chưa được cấp đủ tài nguyên. Để dựng lại hình theo notebook, mẫu số thời gian dùng các hằng số 4651,911388888889 giờ cho Helios và 2559,3205555555555 giờ cho Philly. Giá trị thứ hai khác khoảng thời gian đo từ trace Philly local là 2613,525 giờ; sai khác này được giữ trong phần giới hạn.

## 3. Thiết lập thí nghiệm

### 3.1. Tham số giữ nguyên và biến khảo sát

| Nhóm | Giá trị / vai trò trong Figure 7 Helios |
| --- | --- |
| Biến khảo sát | Khảo sát 32 kích thước cluster trong khoảng 16–144 node theo script. Mỗi kích thước được chạy với 5 chính sách; mỗi cặp kích thước/chính sách tạo một cấu hình. |
| Giữ nguyên workload | Cùng danh sách Helios sau xử lý, cùng thời điểm đến và tài nguyên yêu cầu. |
| Tài nguyên mỗi node | 8 GPU, 48 CPU; quy định năng lực và khả năng xếp job. |
| Thuật toán nền | FIFO, first-fit; cờ OO và queue limit khác nhau theo cấu hình policy. |
| Seed | 1994; giữ theo script để hỗ trợ chạy lại. |
| Warmup | 5.000 job mỗi đầu theo quy tắc chỉ số của simulator; giảm ảnh hưởng giai đoạn đầu/cuối khi tổng hợp metric. |
| Số lượt chạy | 32 mức node × 5 policy = 160 cấu hình Helios. |

### 3.2. Tham số của từng policy

| Policy | Tham số Helios được lấy từ script/filter | Ý nghĩa |
| --- | --- | --- |
| No-Wait | zero-1; loop=0; queue limit=1.000.000 | Thời gian chờ bằng 0, dùng làm mốc so sánh. |
| Constant-Wait | constant-0.454; loop=0; queue limit=1.000.000 | Chờ tối đa 0,454 giờ, khoảng 27,24 phút. |
| Constant-Wait + No-SJ | Như Constant-Wait, thêm long_job_thres=0.25 | Job ngắn dưới 15 phút chuyển cloud; vẫn thuộc workload đánh giá. |
| Starburst | linear_cost_filter_cpu-0.04; loop=1; queue limit=10 | Thời gian chờ tỷ lệ với chi phí tính toán của job; bật OO và giới hạn độ dài hàng đợi. |
| Starburst (No-TE) | linear_capacity_filter_cpu-0.234; loop=1; queue limit=10; threshold=0.25; preempt_cloud_ratio=3 | Biến thể giảm phụ thuộc vào ước lượng thời gian chạy, cấp thời gian chờ theo tài nguyên và kết hợp cơ chế xử lý job dài trên cloud. |

Tham số loop=1 cho phép xét tiếp các job phía sau khi job đầu hàng chưa được cấp tài nguyên. Hệ số 0,04 và 0,234 thuộc các chính sách có công thức khác nhau, nên cần đọc cùng công thức tính thời gian chờ. Các cấu hình được lấy từ mã công khai của tác giả.

Hình 7 đánh giá các cấu hình hoàn chỉnh, trong đó chính sách chờ, cơ chế xét job ngoài thứ tự (OO), giới hạn hàng đợi và cách chuyển job lên cloud có thể khác nhau. Các thí nghiệm ablation ở những hình sau khảo sát riêng ảnh hưởng của từng thành phần.

## 4. Dữ liệu và kiểm tra đầu vào

Dữ liệu Helios Venus được đọc từ cluster_log.csv bằng hàm nạp dữ liệu của tác giả, thu được 170.384 job sau xử lý. Dữ liệu Philly được đọc từ cluster_job_log, thu được 83.154 job. Mỗi job có thời điểm đến, thời gian chạy và yêu cầu GPU/CPU để mô phỏng việc cấp tài nguyên, chờ và chuyển lên cloud.

Hình 7 sử dụng lịch đến của job trong dữ liệu đã xử lý để phát lại quá trình vận hành. Mỗi trace được đánh giá riêng, vì đặc điểm tải và phân bố công việc của Helios và Philly khác nhau.

Đối chiếu số job sau xử lý và hash trace để nhận diện đầu vào.

Kiểm tra tổng GPU-hour ≈ 1.853.756,1242 và arrival span ≈ 4.651,9114 giờ theo notebook Helios.

Giữ cùng workload giữa các policy ở cùng node count để so sánh công bằng.

## 5. Từ dữ liệu đầu vào đến hình vẽ

Chuẩn bị: đọc trace, tạo đủ grid bằng script/filter của tác giả.

Mô phỏng: xử lý job đến, cấp tài nguyên, hoàn tất hoặc hết ngân sách chờ rồi chuyển cloud.

Ghi kết quả: lưu metric từng cấu hình, manifest, log và checkpoint.

Tổng hợp: ghép từng policy với No-Wait cùng số node, tính load và cost savings.

Vẽ: mỗi cấu hình tạo một điểm; các điểm cùng policy được nối thành đường.

Chương trình mô phỏng giữ nguyên logic của tác giả. Phần mã chạy thí nghiệm bổ sung lựa chọn đường dẫn, lưu kết quả sau từng cấu hình, chạy tiếp sau gián đoạn và kiểm tra đầu ra. Mỗi điểm trên hình tổng hợp kết quả của một lượt mô phỏng.

## 6. Chỉ số và phương pháp đánh giá

### 6.1. Chỉ số đo và baseline

Mốc so sánh là No-Wait trên cùng bộ công việc và cùng số node. Cách ghép này giúp so sánh các chính sách trong cùng điều kiện tài nguyên.

Cost savings (%): 100 × (1 − Cost_policy / Cost_No-Wait). Dương là tiết kiệm, âm là tăng cost.

Cost savings ($): 2,5 × (Cost_No-Wait − Cost_policy), theo quy đổi notebook.

JCT: start − arrival + runtime; lấy trung bình trên tập job đo.

Utilization: phần năng lực GPU cluster được sử dụng trong cửa sổ đo theo simulator.

Theo notebook, tỷ lệ tiết kiệm hiển thị bằng 0 khi chi phí No-Wait ≤ 10.000; CSV vẫn lưu tỷ lệ tính trực tiếp. Hệ số 2,5 là quy ước đổi chi phí của mã phát hành. JCT trung bình phản ánh kết quả chung của tập job; các job hoàn thành chậm được khảo sát thêm bằng phân vị ở Hình 12.

### 6.2. Tiêu chí để gọi là tái lập thành công

| Mức kiểm tra | Cần có bằng chứng gì? | Trạng thái Helios |
| --- | --- | --- |
| Đúng thiết lập | Đối chiếu bộ dữ liệu, mã nguồn, danh sách cấu hình, seed và cách chuẩn hóa với thiết lập tác giả. | Đã ghi nhận và kiểm tra các tổng workload. |
| Chạy đủ | Đủ 160 cặp node/policy, không thiếu hoặc trùng. | Đã đạt. |
| Output hợp lệ | Metric hữu hạn; công thức và đơn vị đúng với notebook. | Đã kiểm tra các metric chính. |
| Khớp số tác giả | Ghép cùng cấu hình và tính độ lệch của các chỉ số tái lập so với số liệu tác giả. | Chưa có log số gốc để đối chiếu từng điểm. |

Mức độ phù hợp với bài báo được đánh giá bằng độ lệch tuyệt đối và tương đối của các chỉ số trên cùng cấu hình, khi có số liệu tham chiếu. Với giá trị tham chiếu bằng 0, dùng độ lệch tuyệt đối. So sánh trực quan cho biết mức tương đồng về xu hướng; kết luận khớp số từng điểm cần số liệu đối chiếu tương ứng.

## 7. Kết quả tái lập và phân tích

Với Helios, tại 64 node, tải s ≈ 0,7783:

| Policy | Giảm cost so với No-Wait | Mean JCT (giờ) | GPU utilization |
| --- | --- | --- | --- |
| No-Wait | 0% | 1,5049 | 70,82% |
| Constant-Wait | 4,85% | 1,5239 | 71,41% |
| Constant-Wait + No-SJ | −2,33% | 1,5087 | 70,73% |
| Starburst | 67,45% | 1,5341 | 78,11% |
| Starburst (No-TE) | 59,58% | 1,5347 | 77,52% |

Tại điểm Helios 64 node, Starburst giảm chi phí khoảng 67,45%, JCT tăng khoảng 1,95% (1,76 phút), mức sử dụng GPU tăng từ 70,82% lên 78,11%. Kết quả cho thấy sự đánh đổi chi phí–thời gian thuận lợi ở cấu hình này; mức cải thiện thay đổi theo tải và bộ dữ liệu.

Cấu hình No-SJ có tỷ lệ tiết kiệm −2,33%, tương ứng chi phí cao hơn No-Wait 2,33% tại điểm đang xét. Kết quả này cho thấy một biến thể có thể bất lợi trong một số điều kiện tải.

Ở tải thấp, cluster dư tài nguyên nên cơ hội tiết kiệm cloud có thể nhỏ. Ở tải trung gian, chờ và OO có thể giữ thêm job trên cluster. Ở tải cao, cluster thiếu năng lực nên một phần workload vẫn phải chạy cloud. Đây là diễn giải cơ chế phù hợp với hình; cần ablation để xác nhận nguyên nhân riêng từng thành phần.

## Biểu đồ Hình 7 trên dữ liệu Helios — 160/160 cấu hình.

[Ảnh đã chèn trong tab Google Docs]

## 8. Kết luận và phạm vi công việc

Cả Helios và Philly đã hoàn tất 160/160 cấu hình, có số liệu, ảnh và kiểm tra đầu ra. Phần đối chiếu số từng cấu hình với log gốc của tác giả còn thiếu. Riêng Philly cần giải thích thêm sai khác khoảng thời gian trace trước khi kết luận mức độ phù hợp đầy đủ với bài báo.

Kết quả của bản tái lập là một quy trình có thể chạy lại, có dữ liệu kiểm tra đi kèm và có ghi nhận các sai khác so với nguồn tham chiếu.

### Nguồn và cách chạy

Nguồn: simulator_scripts/fig7.sh; skyburst/filter_config.py; skyburst/notebooks/fig7_simulator_end2end.ipynb.

python reproduction/fig07/run_helios.py --dry-run

python reproduction/fig07/run_helios.py --trace-dir PATH_TO_VENUS --workers 2 --out reproduction_results/fig07_helios

PATH_TO_VENUS là thư mục chứa cluster_log.csv. Thêm --resume khi tiếp tục cùng output. Manifest/checks và summary là bằng chứng đi kèm ảnh.

Báo cáo, ảnh và dữ liệu kiểm tra trên nhánh phuc

Bảng số liệu Figure 7 Helios

Kết quả trên dữ liệu Philly — cập nhật 03/11/2026

Đã chạy đủ 160/160 cấu hình trên 83.154 job trace Philly, 32 kích thước cluster × 5 policy, seed 1994, warmup 5.000 mỗi đầu. Đây là kết quả local mới, bổ sung cho phần Helios đã báo cáo.

Kiểm tra độc lập: hash source/trace khớp, đủ 160 output, JCT tính lại từ mảng từng job sai lệch tối đa 1,2878587085651816e-13 giờ.

Ở 64 node: No-Wait JCT 3,743231 giờ, raw cloud cost 257061,773056; Starburst JCT 3,969213 giờ, raw cost 171574,055556. Tiết kiệm 33,255710% so No-Wait cùng node; JCT tăng khoảng 6,04%. Mức sử dụng cluster tăng từ 0,800330 lên 0,925478.

Giới hạn của kết quả Philly: tổng GPU-hours là 1155998,7727777779, khớp giá trị trong notebook. Tuy nhiên, khoảng thời gian trace local là 2613,525 giờ, trong khi notebook dùng 2559,3205555555555 giờ. Biểu đồ hiện giữ cách tính tải của notebook để đối chiếu. Nguồn gốc sai khác thời gian chưa được xác định, nên mức độ phù hợp với bài báo vẫn cần kiểm tra thêm.

Cách chạy từ C:\Starburst:

python reproduction/fig07/run_philly.py --trace-dir C:\Users\hongp\philly-traces\trace-data --workers 2 --out reproduction_results/fig07_philly_full_1103 --resume

## Thời gian chạy Hình 7 (Asia/Saigon)

Helios đã hoàn tất 160/160 cấu hình. Các tệp progress.csv và summary.csv hiện không có elapsed_seconds đầy đủ cho các lượt đã dùng lại checkpoint; chưa xác định được tổng thời lượng thành công hoặc timestamp bắt đầu/kết thúc đủ tin cậy. Thời gian kiểm tra và vẽ chưa được đo riêng.

Philly đã hoàn tất 160/160 cấu hình; thời lượng được tổng hợp dưới đây.

Thời gian chạy Philly: tổng elapsed_seconds của 160 cấu hình thành công là 5785,7329864 giây (1 giờ 36 phút 25,73 giây). Do hai worker chạy song song, con số này là tổng thời lượng cấu hình. Chưa có timestamp bắt đầu/kết thúc đủ tin cậy để xác định thời gian lịch, và chưa đo riêng thời gian kiểm tra, vẽ hình, gián đoạn hoặc chạy lại.

Ảnh kết quả Philly gồm tiết kiệm chi phí theo hệ số USD trong notebook, tỷ lệ tiết kiệm, JCT và mức sử dụng GPU. Ảnh, bảng và tệp kiểm tra nằm tại reproduction/report/fig07_philly_local/. Ảnh chồng với PDF bài báo được bổ sung trong mục đối chiếu trực tiếp bên dưới.

[Ảnh đã chèn trong tab Google Docs]

## Đối chiếu trực tiếp với đường trong bài báo

Nét liền là kết quả mô phỏng local; nét đứt là đường trích từ đúng PDF bài báo. Cùng màu biểu diễn cùng chính sách. Với hình có nhiều nhánh, dấu tròn và dấu chéo phân biệt các biến thể thí nghiệm.

Helios

Bốn biểu đồ chồng gần như trùng với đường trong bài báo. Biểu đồ tiết kiệm đầu tiên được chia cho mức tiết kiệm lớn nhất của toàn bộ sweep để dùng cùng thang 0–1 của bài báo; các số liệu chi phí gốc được giữ nguyên.

[Ảnh đã chèn trong tab Google Docs]

Philly

Bốn biểu đồ cũng chồng gần như trùng. Sai khác khoảng thời gian trace đã nêu ở trên vẫn là điểm cần làm rõ về nguồn dữ liệu; hình đối chiếu sử dụng cách tính tải bằng hằng số notebook.

[Ảnh đã chèn trong tab Google Docs]

Tọa độ của cả hai nguồn và bảng khoảng cách đường cong được lưu trong reproduction/report/overlays/. Khoảng cách được đo sau khi chia mỗi trục cho độ rộng hoặc chiều cao khung hiển thị; kết quả đánh giá mức trùng hình học của đường biểu diễn. Việc đối chiếu cùng một cấu hình vẫn cần nhãn tham số hoặc log gốc của tác giả.

Thời gian dựng ảnh chồng và tính khoảng cách đường cong: 2026-11-03 22:31:11 đến 2026-11-03 22:31:13 (UTC+07:00), tổng 1,867 giây cho 2 ảnh. Số đo này gồm đọc/hiệu chuẩn tọa độ, đối chiếu và xuất ảnh; thời gian mô phỏng, kiểm tra bố cục và cập nhật Docs được tính riêng.

