Nguồn đồng bộ: https://docs.google.com/document/d/1rjhOPMoRO0BcVyg7dYwuV8q6wrOW15Fqd60DylP-9yA/edit?tab=t.8p569euahux6

# Tái lập Hình 8 — Đánh đổi chi phí và thời gian

## Mô hình tái lập Hình 8

[Ảnh đã chèn trong tab Google Docs]

Hình 8 sử dụng hai bộ công việc sinh từ Helios và Philly. Trên mỗi bộ, thí nghiệm thay đổi hệ số chờ để tạo các điểm chi phí–JCT, qua đó khảo sát mức tiết kiệm cloud khi chấp nhận tăng thời gian hoàn thành.

Phần này giải thích cách đọc đường Pareto, thiết lập thí nghiệm, kết quả đối chiếu hiện có và các kiểm tra còn lại.

## 1. Mục tiêu thí nghiệm

Mục tiêu là chạy lại các cấu hình tạo ra đường Pareto của Hình 8 và kiểm tra liệu kết quả local có thể hiện cùng sự đánh đổi giữa cloud cost và thời gian hoàn thành job như bài báo hay không.

Hình 7 thay đổi số node để khảo sát tải. Hình 8 giữ cố định cluster và workload cho mỗi trace, sau đó thay đổi mức chờ của các policy. Câu hỏi là: nếu chấp nhận job hoàn thành chậm hơn một chút, chính sách nào giảm cloud cost tốt hơn?

Kết quả tái lập gồm số liệu do chương trình mô phỏng tạo ra, cấu hình từng lượt chạy và biểu đồ so sánh với Hình 8 trong bài báo.

## 2. Đường Pareto và cách đọc kết quả

### 2.1. Hiểu khái niệm Pareto trước khi đọc hình

Thí nghiệm xét đồng thời hai mục tiêu: giảm chi phí thuê cloud và giảm thời gian hoàn thành công việc. Cho job chờ tài nguyên nội bộ có thể tiết kiệm chi phí nhưng kéo dài thời gian hoàn thành, vì vậy cần đánh giá các lựa chọn trên cả hai chỉ số.

Một cấu hình được gọi là tối ưu Pareto trong tập đang xét nếu không có cấu hình nào khác vừa không tệ hơn ở cả hai mục tiêu, vừa tốt hơn ở ít nhất một mục tiêu. Biên Pareto (Pareto frontier) là tập hợp những cấu hình như vậy. Trên đồ thị hai chiều, nó thường được biểu diễn thành đường biên ở phía dưới bên trái.

Ví dụ sau minh họa cách xác định các lựa chọn Pareto:

| Cấu hình | JCT trung bình | Chi phí chuẩn hóa | Cách hiểu |
| --- | --- | --- | --- |
| A | 1,60 giờ | 0,40 | Nhanh hơn B, nhưng tốn tiền hơn B. |
| B | 1,70 giờ | 0,25 | Rẻ hơn A, nhưng chậm hơn A. |
| C | 1,80 giờ | 0,45 | Vừa chậm hơn vừa đắt hơn A và B. |

A và B là hai lựa chọn Pareto trong ví dụ này: muốn chuyển từ A sang B để giảm chi phí phải chấp nhận JCT tăng. C bị lấn át (dominated) vì có lựa chọn tốt hơn cả về thời gian lẫn chi phí. Do đó, C không thuộc biên Pareto của ba cấu hình.

Việc chọn một cấu hình trên biên Pareto phụ thuộc yêu cầu vận hành. Trong ví dụ, yêu cầu JCT không quá 1,65 giờ dẫn đến lựa chọn A; giới hạn chi phí không quá 0,30 dẫn đến lựa chọn B.

### 2.2. Liên hệ với Hình 8 và các thuật ngữ trên hình

Job là một tác vụ cần CPU/GPU. Workload là toàn bộ tập job và lịch chúng đến hệ thống. Policy là quy tắc quyết định job chờ tài nguyên nội bộ hay chuyển sang cloud. Waiting budget là mức thời gian chờ được policy cấp cho job trước khi xử lý theo quy tắc chuyển cloud.

JCT (Job Completion Time) của một job = thời điểm hoàn tất − thời điểm đến; nó gồm cả thời gian chờ và thời gian chạy. Average JCT là trung bình trên tập job được đưa vào phép đo. Cloud cost là chi phí phần job chạy trên cloud. Chuẩn hóa chi phí nghĩa là chia chi phí cho cùng một mẫu số trong mỗi panel để so sánh theo tỷ lệ; công thức và mẫu số được giải thích ở phần thực hiện bên dưới.

Trong Hình 8, mỗi lần chạy một policy với một mức chờ tạo ra một điểm (JCT, cost). Thay mức chờ tạo ra nhiều điểm; nối các điểm cùng policy giúp thấy sự đánh đổi. Đường của một policy không tự động là biên Pareto toàn cục. Muốn xác định biên Pareto của toàn bộ kết quả phải so sánh tất cả các điểm của mọi policy trên cùng workload và cùng cách đo, rồi loại các điểm bị lấn át. Kết luận này chỉ áp dụng cho những cấu hình đã được khảo sát.

### 2.3. Đọc hai trục và so sánh các đường

Hình gồm hai panel tương ứng Philly và Helios. Mỗi panel biểu diễn các lựa chọn chi phí–thời gian của các policy trên cùng workload.

| Thành phần | Ý nghĩa và cách đọc |
| --- | --- |
| Trục X — Average JCT | Thời gian trung bình từ lúc job đến đến khi hoàn thành, tính bằng giờ. Điểm bên trái có JCT thấp hơn. |
| Trục Y — Normalized cloud cost | Chi phí cloud chia cho mẫu số chuẩn hóa của panel. Điểm thấp hơn có tỷ lệ chi phí nhỏ hơn. |
| Một điểm | Một cấu hình policy và mức chờ cụ thể, chạy trên cả workload. |
| Một đường | Các điểm cùng policy khi thay hệ số chờ; đường nối giúp nhìn xu hướng. |
| Vị trí tốt | Gần góc dưới bên trái: vừa nhanh vừa ít tốn cloud. |

Tại cùng JCT, điểm thấp hơn có chi phí nhỏ hơn; tại cùng chi phí, điểm bên trái có thời gian hoàn thành ngắn hơn. Một điểm có cả JCT và chi phí cao hơn điểm khác là điểm bị lấn át. Đường nối các mức chờ của một chính sách thể hiện xu hướng đánh đổi; biên Pareto được xác định bằng cách so toàn bộ các điểm đang xét.

Trục chi phí dùng thang chuẩn hóa 0–1. Giá trị 0,2 tương ứng 20% chi phí dùng làm mẫu số của panel. Philly và Helios được chuẩn hóa riêng, nên so sánh giữa hai bộ dữ liệu cần quay lại chi phí trước chuẩn hóa.

### Bốn đường policy

| Màu / policy | Cơ chế được khảo sát |
| --- | --- |
| Cam — Constant-Wait | Ngân sách chờ cố định cho mọi job, thay đổi mức chờ để tạo đường. |
| Xanh lá — Constant-Wait + No-SJ | Thêm quy tắc đưa job ngắn sang cloud; chúng vẫn thuộc tập đánh giá. |
| Đỏ — Starburst | Ngân sách chờ liên quan chi phí tính toán, kết hợp OO theo cấu hình tác giả. |
| Tím — Starburst (No-TE) | Biến thể cấp thời gian chờ theo tài nguyên, kết hợp xử lý job dài để giảm phụ thuộc vào ước lượng thời gian chạy. |

Trong ảnh đối chiếu, nét liền/chấm biểu diễn kết quả mô phỏng trên máy; nét đứt biểu diễn đường tham chiếu trích từ PDF bài báo.

## 3. Các tham số thí nghiệm như thế nào?

### 3.1. Thiết lập cố định

| Tham số | Philly | Helios |
| --- | --- | --- |
| Workload | philly_gen | helios_gen |
| Số job mỗi cấu hình | 300.000 | 300.000 |
| Arrival rate | 32 job/giờ | 36 job/giờ |
| CV / seed | 1 / 1337 | 1 / 1337 |
| Cluster | 64 node × 8 GPU; 48 CPU/node | 64 node × 8 GPU; 48 CPU/node |
| Lập lịch / bin-packing | FIFO / first-fit | FIFO / first-fit |
| Warmup | 5.000 job mỗi đầu theo biên simulator | 5.000 job mỗi đầu theo biên simulator |
| Grid sau filter | 80 cấu hình | 73 cấu hình |

### 3.2. Tham số thay đổi để tạo đường

Biến chính là waiting factor trong danh sách của simulator_scripts/fig8.sh. Với Constant-Wait, factor quy định thời gian chờ cố định; với policy tuyến tính theo cost hoặc tài nguyên, factor nhân với đại lượng tương ứng. Vì vậy cùng giá trị factor ở hai policy không có nghĩa cùng ngân sách chờ.

Grid còn có long_job_thres, preempt_cloud_ratio và loop. Filter của tác giả giữ các tổ hợp phù hợp với từng đường. Tổng số cấu hình là kết quả lọc, không phải mọi tổ hợp tùy ý đều được chạy.

Helios dùng các biến thể filter_cpu; Philly dùng các chính sách tương ứng trong script. Mã chạy thí nghiệm sửa lỗi gõ inear_capacity... thành linear_capacity... và xử lý dấu nối dòng thừa. Các thay đổi được ghi lại để truy nguyên bộ cấu hình.

## 4. Dữ liệu đầu vào là gì?

Trace gốc là Philly và Helios Venus. Với Figure 8, code lấy mẫu đặc điểm job từ trace và sinh chuỗi thời điểm đến theo arrival rate, CV và seed. Đây không phải phát lại nguyên thời điểm đến của trace gốc như Figure 7.

Loader đọc dữ liệu runtime và tài nguyên của các job theo cách tác giả.

Generator sinh 300.000 job với seed 1337.

Các policy trong cùng trace sử dụng cùng thiết lập workload để so sánh công bằng.

Manifest ghi cấu hình, hash trace và source; checkpoint giữ output từng lượt.

Hệ số biến thiên CV mô tả mức dao động của khoảng thời gian giữa hai job liên tiếp. Sweep này dùng CV=1. Arrival rate quy định số job đến trung bình trong một giờ. Hai tham số được giữ cố định trong mỗi phép so sánh chính sách.

## 5. Từ dữ liệu đến hình đối chiếu

Tạo grid: đọc script gốc, sửa lỗi gõ đã xác định và áp dụng filter.

Mô phỏng: chạy mỗi cấu hình trên 300.000 job; lưu checkpoint khi hoàn tất.

Tổng hợp: lấy mean JCT và total cloud cost, chuẩn hóa cost trong từng trace.

Vẽ local: gom các điểm cùng policy thành đường.

Lấy tham chiếu: trích tọa độ vector trực tiếp từ Figure 8 trong PDF bài báo, xác định hệ trục bằng tick.

Đối chiếu: vẽ chồng nét liền/nét đứt và lưu bảng sai lệch từng điểm.

Mẫu số chuẩn hóa local hiện là cloud cost lớn nhất trong các cấu hình đã hoàn thành của từng trace. Nếu sweep chưa đủ, mẫu số có thể thay đổi; mọi thống kê đối chiếu phải gắn với snapshot cụ thể.

## 6. Đánh giá kết quả dựa vào đâu?

### 6.1. Kiểm tra nội bộ lượt chạy

| Kiểm tra | Bằng chứng cần có |
| --- | --- |
| Đúng thiết lập | Trace, grid, seed và hash source phù hợp manifest. |
| Đủ thí nghiệm | 80/80 Philly và 73/73 Helios; không thiếu hoặc trùng cấu hình. |
| Output hợp lệ | Đủ số job, metric hữu hạn, phép chuẩn hóa có thể tái tính. |
| JCT nhất quán | Tính lại start − arrival + runtime trên đúng tập job đo và so với avg_jct đã lưu. |

### 6.2. Đối chiếu với bài báo

Nguồn đối chiếu chính là Hình 8 trong PDF bài báo, trang PDF 11/trang in 46. PDF hình riêng trong repo có đường Helios No-TE khác với bản bài báo, nên chỉ được dùng làm nguồn phụ.

Các phép so được ghi riêng:

Trùng đỉnh: điểm local gần một đỉnh tham chiếu cùng trace/policy dưới ngưỡng 1e-7 trên cả hai tọa độ.

Khoảng cách tới đường: tính khoảng cách đến hình chiếu gần nhất trên đường tham chiếu, có chuẩn hóa thang trục.

Điểm ngoài khung: lưu trong CSV và đánh dấu để báo cáo đầy đủ phạm vi kết quả.

Giới hạn: PDF không ghi waiting factor tại từng đỉnh và không chứa cloud cost tuyệt đối. Vì vậy trùng tọa độ không chứng minh đã ghép đúng cùng cấu hình. Khoảng cách tới hình chiếu trên đường không phải sai số JCT/cost giữa hai thí nghiệm ghép cặp. Ngưỡng 1e-7 là tiêu chí hình học sau trích PDF, không phải mức ý nghĩa thống kê.

## 7. Kết quả hiện có nói lên điều gì?

### 7.1. Snapshot đối chiếu đã lưu ngày 27/10/2026

| Nội dung | Kết quả của snapshot |
| --- | --- |
| Philly / Helios | 40/80 và 58/73 cấu hình; tổng 98/153. |
| Điểm local trong khung | 92; 6 điểm ngoài khung vẫn giữ trong CSV. |
| Trùng một đỉnh cùng policy | 90/92 điểm trong khung dưới ngưỡng 1e-7. |
| Audit mảng job | 76 checkpoint, đủ 300.000 job/checkpoint; sai lệch mean JCT tái tính lớn nhất khoảng 1,879 × 10⁻¹² giờ. |

Quy tắc biên warmup gốc chọn 290.001 job cho phép tính JCT của các checkpoint đã audit. Số checkpoint audit nhỏ hơn số điểm đối chiếu vì đây là hai phép kiểm tra có phạm vi snapshot khác nhau.

Trong snapshot đã đối chiếu, nhiều điểm local có tọa độ rất gần các đỉnh trong bài báo, đồng thời JCT nhất quán với output từng job ở các checkpoint đã audit. Kết quả này hỗ trợ khả năng tái lập một phần Hình 8; mức phù hợp của toàn bộ 153 cấu hình còn chờ chạy và kiểm tra đầy đủ.

### 7.2. Các điểm chưa trùng và khác biệt nguồn

| Trường hợp | Kết quả / cách xử lý |
| --- | --- |
| Helios Constant-Wait + No-SJ, factor 20 | JCT ≈ 1,8861 giờ; chi phí chuẩn hóa ≈ 0,2898. Tọa độ chưa trùng đỉnh tham chiếu trong bài báo. |
| Helios No-TE, factor 0,75 | JCT ≈ 1,6056 giờ; chi phí chuẩn hóa ≈ 0,0490. Tọa độ chưa trùng đỉnh tham chiếu. |
| Lượt phụ No-TE factor 0,25 theo notebook | Khớp một đỉnh PDF figure trong repo nhưng không trùng đỉnh bài báo; giữ riêng khỏi grid 153 cấu hình. |

Các điểm sai khác giúp xác định sự không đồng nhất giữa script, notebook và hình trong bài báo. Báo cáo giữ lại các điểm này để mô tả đúng phạm vi phù hợp của kết quả.

### 7.3. Tiến độ chạy và phạm vi đã đối chiếu

Bộ checkpoint cũ ghi Philly 52/80 và Helios 58/73; bảng đối chiếu ngày 27/10 vẫn chỉ dùng snapshot Philly 40/80 và Helios 58/73. Bộ chạy mới tại reproduction_results/fig08_full_1103/philly_300000 có 55/80 checkpoint khi rà soát ngày 03/11/2026. Bộ mới được lưu riêng để kiểm tra nguồn theo manifest hiện hành. Các checkpoint mới chưa được dùng để nâng số điểm đã đối chiếu trong snapshot ngày 27/10; cần tổng hợp và kiểm tra lại sau khi hoàn tất sweep.

## 8. Thời gian chạy (Asia/Saigon)

Khi rà soát ngày 03/11/2026, bộ chạy mới Philly có 55/80 checkpoint hoàn tất; bộ mới Helios chưa hoàn tất. Nhật ký ghi thời lượng từng cấu hình nhưng chưa đủ mốc bắt đầu/kết thúc có timestamp để xác định thời gian lịch của toàn bộ Hình 8. Tổng thời lượng cấu hình thành công của bộ mới chưa được tổng hợp. Các đợt bị ngắt và chạy tiếp chưa được tách riêng thời gian; thời gian kiểm tra, đối chiếu và vẽ hình cũng chưa được đo riêng.

## 9. Kết luận và bước còn lại

Quy trình hiện đã tạo được checkpoint từ mô phỏng, dựng hình và đối chiếu với đường vector trong bài báo. Kết quả đã kiểm tra thể hiện khả năng tái lập một phần trên hai bộ dữ liệu; toàn bộ sweep mới chưa hoàn tất.

Các bước còn lại gồm hoàn thành cấu hình còn thiếu, chốt mẫu số chuẩn hóa, kiểm tra toàn bộ checkpoint và cập nhật ảnh cùng CSV. Để tính độ lệch giữa các cấu hình tương ứng, cần log số của tác giả hoặc ánh xạ waiting factor cho từng điểm tham chiếu.

### Cách chạy và nguồn bằng chứng

python reproduction/fig08/run_fig8.py --dataset philly --trace-dir PATH_TO_PHILLY --out reproduction_results/fig08

python reproduction/fig08/run_fig8.py --dataset helios --trace-dir PATH_TO_VENUS --out reproduction_results/fig08

Chạy lại cùng lệnh để resume checkpoint tương thích. Khi dùng output tùy chọn, đặt STARBURST_FIG8_RESULTS tới cùng thư mục trước khi chạy các script vẽ/kiểm tra.

python reproduction/fig08/plot_fig8.py

python reproduction/fig08/extract_reference_curves.py

python reproduction/fig08/verify_paper_figure.py --paper PATH_TO_PAPER.pdf

python reproduction/fig08/audit_raw_results.py

python reproduction/fig08/compare_fig8.py

Nguồn: simulator_scripts/fig8.sh; skyburst/filter_config.py; skyburst/notebooks/fig8_pareto_end2end.ipynb. Code và report ở nhánh phuc.

Báo cáo và ảnh đối chiếu · Bảng từng điểm · Snapshot phạm vi kiểm chứng

### Đoạn trình bày ngắn

Hình 8 khảo sát sự đánh đổi giữa JCT trung bình và chi phí cloud khi thay đổi thời gian chờ. Mỗi điểm là một cấu hình chạy trên 300.000 job. Điểm gần góc dưới trái có cả chi phí và JCT thấp. Trong snapshot đã kiểm tra, 90/92 điểm trong khung gần một đỉnh cùng chính sách của bài báo. Do PDF chưa cho biết tham số từng đỉnh và sweep mới còn thiếu, kết quả được báo cáo ở mức tái lập một phần.

## Đối chiếu trực tiếp với đường trong bài báo

Nét liền là kết quả mô phỏng local; nét đứt là đường trích từ đúng PDF bài báo. Cùng màu biểu diễn cùng chính sách. Với hình có nhiều nhánh, dấu tròn và dấu chéo phân biệt các biến thể thí nghiệm.

Helios — bộ kết quả ngày 27/10/2026

Ảnh dùng 58/73 cấu hình Helios của bộ kết quả lịch sử. Một số điểm No-TE và Constant-Wait + No-SJ khác đường bài báo. Đây là bộ đã đối chiếu trước đây, tách biệt với bộ chạy mới đang tiếp tục.

[Ảnh đã chèn trong tab Google Docs]

Philly — bộ kết quả ngày 27/10/2026

Ảnh dùng 40/80 cấu hình Philly của bộ lịch sử. Những điểm đã có nằm rất sát đường bài báo; đoạn nối còn thưa do thiếu cấu hình. Hai ảnh Hình 8 cộng lại có 98/153 cấu hình, chưa thể hiện kết quả full của bộ chạy mới.

[Ảnh đã chèn trong tab Google Docs]

Tọa độ của cả hai nguồn và bảng khoảng cách đường cong được lưu trong reproduction/report/overlays/. Khoảng cách được đo sau khi chia mỗi trục cho độ rộng hoặc chiều cao khung hiển thị; kết quả đánh giá mức trùng hình học của đường biểu diễn. Việc đối chiếu cùng một cấu hình vẫn cần nhãn tham số hoặc log gốc của tác giả.

Thời gian dựng ảnh chồng và tính khoảng cách đường cong: 2026-11-03 22:31:13 đến 2026-11-03 22:31:14 (UTC+07:00), tổng 0,746 giây cho 2 ảnh. Số đo này gồm đọc/hiệu chuẩn tọa độ, đối chiếu và xuất ảnh; thời gian mô phỏng, kiểm tra bố cục và cập nhật Docs được tính riêng.

