# 04. Khảo sát AI trong lập lịch Starburst

Tổng hợp các thử nghiệm đã lưu trên máy — cập nhật ngày 17/11/2026. Phần này trình bày cách AI tham gia quyết định, kết quả tốt hơn và kém hơn từng baseline, cùng các giới hạn khi giải thích nguyên nhân. Số liệu được đối chiếu từ mã nguồn, cấu hình, checkpoint và CSV đã lưu; chưa huấn luyện hoặc chạy lại các mô hình trong đợt khảo sát này.

## 1. Bài toán: AI có thể quyết định điều gì?

Khi cụm nội bộ thiếu tài nguyên, scheduler phải quyết định cho job chờ bao lâu trước khi chuyển cloud. Chờ có thể giảm chi phí thuê cloud nếu tài nguyên sắp được giải phóng, nhưng làm tăng thời gian hoàn thành. Một quyết định khác là chọn cách đặt job lên các node để hạn chế phân mảnh tài nguyên.

Các thư mục được khảo sát theo ba hướng: học trực tiếp ngân sách chờ bằng REINFORCE/PPO hoặc PCN-inspired; dự báo thời gian có thể được cấp phát bằng Random Forest; và học chọn heuristic placement bằng PPO. Lookahead chạy lại các nhánh quyết định để làm đối chứng phản thực. Chúng giải quyết các phần khác nhau của bài toán, vì vậy cần so sánh trong cùng thí nghiệm trước khi tổng hợp kết luận.

Trong policy học thời gian chờ, đầu vào gồm yêu cầu GPU/CPU/node, runtime được cung cấp, tài nguyên trống, queue và các mốc giải phóng tài nguyên quan sát được. Mạng xuất một mức chờ. Job được chạy local nếu cấp phát được trong thời hạn; khi hết hạn, job chuyển cloud. Các pilot này là mô phỏng trong môi trường nghiên cứu, chưa chứng minh hiệu quả triển khai production.

Một số khái niệm dùng trong khảo sát: học tăng cường cho mô hình thử quyết định trong simulator và điều chỉnh theo reward, tức điểm đánh giá chi phí và thời gian chờ. REINFORCE tăng xác suất các hành động đem lại kết quả tốt; PPO giới hạn mức thay đổi policy qua mỗi lần học. Trong actor–critic, actor chọn hành động còn critic ước lượng giá trị để hỗ trợ cập nhật. MLP là mạng nơ-ron nhiều lớp. Random Forest ở phần dự báo học từ nhãn thời gian cấp phát; đầu ra dự báo cần được tích hợp vào scheduler trước khi đánh giá hiệu quả lập lịch.

## 2. Baseline, chỉ số và cách so sánh

No-Wait, còn được ghi constant_0 hoặc direct_cloud trong một số bảng, cho job chạy local ngay nếu có chỗ và chuyển cloud ngay khi chưa cấp phát được. Constant-Wait 15 phút cho phép chờ tối đa 15 phút. Queue-aware dự phóng khả năng cấp phát bằng queue và các job đang chạy ở thời điểm hiện tại; đây đã là một baseline dùng thông tin trạng thái, không chỉ là quy tắc chờ cố định.

Compute-Wait cho ngân sách chờ tỷ lệ với chi phí tài nguyên của job. First-fit, best-fit và worst-fit là các cách ưu tiên node khi cấp phát. Mỗi baseline phải dùng cùng workload và cùng quy tắc simulator với phương án AI được so sánh; số liệu của các harness hoặc phiên bản simulator khác nhau không được gộp thành một bảng xếp hạng chung.

JCT là thời gian từ lúc job đến đến khi hoàn tất, tính bằng phút/job trong các bảng dưới. P95 phản ánh nhóm job chậm ở đuôi phân bố. Tổng chờ tính bằng job-phút: mười job cùng chờ một phút đóng góp mười job-phút. Chờ lãng phí là phần chờ của job rồi vẫn phải chuyển cloud; nó khác tổng chờ của tất cả job.

Chi phí trong các pilot là giờ tài nguyên có trọng số: GPU-hours + CPU-hours/53, không phải USD. Với bảng ba kịch bản, các giá trị là trung bình chỉ số từng kịch bản; cột P95 là trung bình của ba P95, không phải P95 của dữ liệu gộp. Tỷ lệ thay đổi được tính bằng (AI/baseline − 1) × 100%; các chỉ số này càng thấp thường càng tốt. Không tính phần trăm chờ so với baseline có chờ xấp xỉ 0.

## 3. Thử nghiệm lịch sử: AI thích nghi với tải biến động

Nguồn: Starburst_AI_archive_2026_10_12/variable_load_results. Một checkpoint học ngân sách chờ được thử trên workload có ba pha thưa → burst → phục hồi. Khoảng cách job đến được nhân lần lượt với 2; 0,15; 2, còn tài nguyên và runtime của từng job được giữ. Baseline Constant và Compute được chọn trên validation động; AI giữ checkpoint đã học trên tải gốc. Test gồm 1.000 job, 32 node, runtime được cung cấp và cụm khởi tạo rỗng.

| Policy | Chi phí | JCT TB (phút) | P95 (phút) |
| --- | --- | --- | --- |
| No-Wait | 11.970,07 | 178,066 | 799,867 |
| Constant 10 phút | 11.700,90 | 179,582 | 809,642 |
| Compute, hệ số 0,1 | 497,72 | 187,881 | 1.103,889 |
| AI đã học | 11.673,18 | 178,982 | 809,642 |

Điểm tốt hơn: so Constant 10 phút, AI giảm chi phí 0,237% và JCT trung bình 0,334%; số job bị chặn giảm từ 227 xuống 216 trong lượt này. So No-Wait, AI giảm chi phí 2,480%, nhưng JCT tăng 0,514% và P95 tăng 1,222%. Compute giảm chi phí mạnh hơn nhiều nhưng có P95 cao hơn, thể hiện một điểm đánh đổi khác.

Phạm vi giải thích: ba pha còn có thành phần job khác nhau, nên chênh lệch giữa pha không thể quy hoàn toàn cho mức tải. Test đã được xem trong các khảo sát trước. Thư mục archive lưu lịch sử của phần mở rộng AI sau khi mã simulator gốc được khôi phục; cần kiểm tra lại import và môi trường trước khi chạy các script cũ.

## 4. REINFORCE: học chọn ngân sách chờ rời rạc

Cách làm: MLP 16→32→16→5 nhận trạng thái tổng hợp và chọn chờ 0, 1, 5, 10 hoặc 15 phút. Dùng REINFORCE, hai seed, 30 episode/seed và 150 job/episode. Reward toàn episode cân bằng tổng chờ/tổng runtime với 0,1 × chi phí/chi phí No-Wait của cùng episode; scaler trạng thái chỉ fit từ train. Các mẫu số của objective được tính trên chính episode tương ứng, kể cả khi đánh giá validation/test; đó là phép tính đánh giá cả lượt, không phải đặc trưng trạng thái online. Khi dự phóng có thể chạy ngay, chương trình bỏ qua mạng. Seed được chọn trên validation; test gồm ba kịch bản, mỗi kịch bản 250 job, với 4/8/4 node.

| Policy | JCT TB (phút) | P95 TB (phút) | Chi phí TB/lượt | Chờ lãng phí TB/lượt (job-phút) |
| --- | --- | --- | --- | --- |
| No-Wait | 199,064 | 1.288,216 | 4.455,91 | 0,00 |
| Queue-aware | 200,903 | 1.288,216 | 4.513,91 | 17,35 |
| REINFORCE, seed 42 | 200,246 | 1.293,765 | 4.424,34 | 249,67 |

Điểm tốt hơn: so queue-aware, AI giảm chi phí 1,984%, JCT trung bình 0,327% và tổng chờ 35,714%. So No-Wait, chi phí giảm 0,708%, đổi lại JCT tăng 0,594%. Các kết quả này cho thấy mô hình đã tìm được quyết định có ích trong một số điều kiện.

Phần chưa tốt: P95 tăng 0,431% so queue-aware và chờ lãng phí tăng từ 17,35 lên 249,67 job-phút. Giảm tổng chờ không đồng nghĩa giảm chờ lãng phí: policy có thể cho ít job chờ local hơn nhưng để một số job chờ rồi vẫn chuyển cloud. Validation chọn Constant-0 tốt hơn AI theo mục tiêu tổng hợp của thử nghiệm.

Vì sao còn hạn chế: reward gán cho toàn episode làm việc xác định đóng góp của từng quyết định khó hơn; đây là đặc điểm của thiết kế. Giả thuyết rằng credit assignment gây chất lượng policy thấp cần đối chứng reward từng bước với cùng ngân sách huấn luyện. Mạng dùng 16 đặc trưng tổng hợp, số seed và số episode ít, và các đoạn test đã dùng ở pilot trước; các yếu tố này hạn chế mức khẳng định về khả năng khái quát.

## 5. PPO và REINFORCE với reward theo sự kiện

Cách làm: actor–critic dùng cùng trạng thái và năm hành động chờ. Reward ghi nhận phần tăng của tích phân số job đang chờ theo thời gian và tài nguyên cloud đang chạy, kéo dài đến khi job cuối hoàn thành. PPO dùng clip 0,2, GAE và bốn epoch/update; REINFORCE dùng return-to-go và critic baseline. Có 12 mô hình: hai thuật toán × hai seed × ba trọng số cloud, mỗi mô hình 24 episode × 150 job. Số lần cập nhật gradient của hai thuật toán khác nhau. Policy PPO được chọn có trọng số cloud 10, seed 42; REINFORCE được chọn có trọng số 0,1, seed 43. Hai ứng viên cuối khác hệ số phạt cloud 100 lần; bảng này so các ứng viên được chọn riêng, chưa cô lập riêng tác động của thuật toán ở cùng trọng số.

| Policy | JCT TB (phút) | Chi phí TB/lượt | Tổng chờ TB/lượt (job-phút) | Chờ lãng phí TB/lượt (job-phút) |
| --- | --- | --- | --- | --- |
| No-Wait | 199,064 | 4.455,91 | 0,00 | 0,00 |
| Queue-aware | 200,903 | 4.513,91 | 459,64 | 17,35 |
| PPO được chọn | 201,668 | 4.525,44 | 651,06 | 635,33 |
| REINFORCE được chọn | 200,192 | 4.356,41 | 281,87 | 273,33 |

Điểm tốt hơn: REINFORCE được chọn giảm chi phí 3,489%, JCT trung bình 0,354% và tổng chờ 38,675% so queue-aware trên trung bình ba kịch bản. Đây là một kết quả tích cực của nhánh REINFORCE; không nên gộp nó với kết quả PPO rồi kết luận tất cả mô hình AI đều kém.

Phần chưa tốt: PPO tăng chi phí 0,256%, JCT 0,381% và tổng chờ 41,645% so queue-aware. REINFORCE vẫn có P95 tăng nhẹ 0,012% và chờ lãng phí tăng từ 17,35 lên 273,33 job-phút. Quy tắc chọn trên validation yêu cầu chi phí không quá 101% queue-aware ở từng kịch bản; điều kiện này không được bảo đảm trên mọi kịch bản test.

Giải thích có căn cứ: ràng buộc validation chỉ kiểm tra các tình huống đã chọn, trong khi chất lượng test có thể khác. Hai thuật toán còn khác số gradient update nên bảng không cô lập riêng mọi tác động của thuật toán. Huấn luyện ngắn, ít seed hoặc reward chưa phù hợp là các giả thuyết cần thí nghiệm bổ sung; chưa có phép đo hội tụ để quy lỗi chắc chắn cho PPO.

## 6. PPO v2: thêm thông tin trạng thái và thời gian huấn luyện

Cách làm: so simple24, simple96 và rich96 trên hai seed. Mạng actor–critic có lớp 64/32. Bản đơn giản nhận 16 biến tổng hợp; bản chi tiết nhận 240 biến, gồm thông tin tối đa 16 node, 16 job đầu queue và 16 job đang chạy. Reward thêm phạt chờ lãng phí khi timeout. Tăng lên 96 episode vẫn lặp sáu kịch bản train ban đầu; đó là tăng lượt học, chưa mở rộng phân bố workload.

| Policy | JCT TB (phút) | Chi phí TB/lượt | Tổng chờ TB/lượt (job-phút) | Chờ lãng phí TB/lượt (job-phút) |
| --- | --- | --- | --- | --- |
| No-Wait | 199,064 | 4.455,91 | 0,00 | 0,00 |
| Queue-aware | 200,903 | 4.513,91 | 459,64 | 17,35 |
| Simple-24 | 199,655 | 4.496,67 | 147,73 | 133,67 |
| Simple-96 | 199,234 | 4.396,45 | 42,56 | 42,33 |
| Rich-96 | 199,264 | 4.454,26 | 50,01 | 45,00 |

Điểm tốt hơn rõ nhất: Simple-96 so queue-aware giảm chi phí 2,602%, JCT trung bình 0,830% và tổng chờ 90,740%. So Simple-24, tổng chờ giảm 71,191% và chi phí giảm 2,229%. Rich-96 cũng tốt hơn queue-aware về tổng chờ, JCT và chi phí trong bảng này.

Đánh đổi: so No-Wait, Simple-96 tiết kiệm chi phí 1,334% nhưng JCT tăng 0,086% và P95 tăng 0,026%. Rich-96 chỉ tiết kiệm 0,037% chi phí so No-Wait. So queue-aware, chờ lãng phí của Simple-96 và Rich-96 tăng lần lượt từ 17,35 lên 42,33 và 45,00 job-phút. Vì vậy mức giảm tổng chờ lớn cần được trình bày cùng chỉ số chờ lãng phí.

Vì sao thêm trạng thái chưa tốt hơn: Rich-96 chưa vượt Simple-96 về chi phí và tổng chờ. Đầu vào chi tiết vẫn chỉ là cửa sổ hữu hạn, chưa biểu diễn toàn queue hoặc ánh xạ đầy đủ active job vào từng node. Việc mô hình lớn hơn cần thêm dữ liệu hay khó tối ưu hơn là giả thuyết; các bảng hiện tại chưa chứng minh nguyên nhân. Cũng chưa có bằng chứng 96 episode là đã hội tụ.

### 6.1. Đánh giá PPO v2 trên 10.000 job liên tục

| Policy | JCT TB (phút) | Chi phí | Tổng chờ (job-phút) | Chờ lãng phí (job-phút) |
| --- | --- | --- | --- | --- |
| No-Wait | 173,926 | 222.643,779 | 0,000 | 0,000 |
| Queue-aware | 175,209 | 223.304,606 | 12.831,817 | 243,733 |
| AI Rich-96 | 173,934 | 222.643,771 | 82,417 | 75,000 |

Điểm tốt hơn: trên cùng 10.000 job và cụm 4 node, AI giảm tổng chờ 99,358%, chờ lãng phí 69,229%, JCT trung bình 0,728% và chi phí 0,296% so queue-aware. Ở lượt này, cả hai loại thời gian chờ đều giảm, khác với bảng pilot ba đoạn ngắn.

Baseline mạnh hơn làm thay đổi diễn giải: so No-Wait, chi phí chỉ giảm 0,00820755 giờ tài nguyên có trọng số, tương đương khoảng 0,00000369%; JCT tăng khoảng 0,495 giây/job và P95 không đổi. Như vậy AI gần như tái tạo hành vi No-Wait về kết quả trên lượt này. Mức tốt hơn queue-aware là có thật trong số liệu, nhưng lợi ích bổ sung so với quy tắc rất đơn giản còn rất nhỏ.

## 7. Random Forest dự báo thời gian có thể cấp phát

Cách làm: 16 đặc trưng trạng thái được dùng để phân loại sáu khoảng thời gian: 0; (0,1]; (1,5]; (5,10]; (10,15]; và trên 15 phút chưa quan sát đủ. Random Forest có 200 cây, thử min_samples_leaf 5/20 và chọn bằng log loss validation. Nhãn được sinh từ teacher Constant-15/no-return. Có 4.500 mẫu train, 3.000 validation và 3.000 test theo cấu hình đã lưu. Đây là số hàng quan sát mô phỏng; chúng tương ứng 1.500/1.000/1.000 lượt job nguồn được chạy qua ba cấu hình node, không phải từng ấy job nguồn độc lập.

Mục tiêu ở đây là dự báo thời gian cấp phát, không trực tiếp chọn lịch. Các đặc trưng gồm cả projected wait của quy tắc và thời lượng còn lại được cung cấp. Chưa có rollout lập lịch dùng dự báo của mô hình để chứng minh giảm chi phí hoặc JCT.

| Tập dữ liệu | Số mẫu | Độ chính xác bucket | MAE RF, chặn 15 phút | MAE quy tắc, chặn 15 phút |
| --- | --- | --- | --- | --- |
| Validation | 3.000 | 84,20% | 0,6007 phút | 0,2791 phút |
| Test | 3.000 | 97,17% | 0,2454 phút | 0,1137 phút |

Điểm tích cực: mô hình đã học phân biệt các khoảng thời gian với độ chính xác test cao. Tuy nhiên chưa có độ chính xác bucket của baseline trong bảng này để khẳng định vượt baseline ở tiêu chí phân lớp. Khi chuyển về dự báo thời gian, sai số RF lớn hơn quy tắc trên cả validation và test; MAE test cao khoảng 2,16 lần.

Giải thích: đầu ra được lượng tử hóa theo bucket, rồi quy đổi về thời gian đại diện, nên phân lớp đúng vẫn có thể sai về phút. Baseline đã dùng lịch giải phóng tài nguyên và runtime biết trước; do đó nó chứa thông tin trực tiếp về bài toán cần dự báo. Nhãn trên 15 phút là dữ liệu bị kiểm duyệt, không cho biết chính xác khi nào job sẽ chạy local nếu chờ lâu hơn. MAE chặn 15 phút chỉ đánh giá đại lượng đã chặn. Đây là giới hạn thiết kế; các nguyên nhân như thiếu dữ liệu hoặc cấu hình rừng chưa phù hợp cần được kiểm tra bằng đối chứng.

## 8. PPO chọn cách đặt job lên node

Cách làm: MLP 19→64→32 với actor ba hành động và critic chọn first-fit, best-fit hoặc worst-fit mỗi khi job có thể cấp phát. Dùng cụm 4 node, mỗi node 8 GPU/96 CPU, chờ cố định 15 phút, runtime biết trước. Workload 100.000 job được tạo bằng block bootstrap từ Helios: 80.000 train, 10.000 validation, 10.000 test; có lặp nguồn trong mỗi tập. Một lượt học 160 episode × 500 job, lượt dài 320 episode × 500 job với seed khác.

Bảng sau là đánh giá lịch sử trên cùng CSV trước khi sửa simulator. Việc đổi cả seed và thời lượng huấn luyện khiến kết quả không cô lập được tác động của học lâu hơn.

| Policy | JCT TB (phút) | Chi phí | Tổng chờ (job-phút) | Chờ lãng phí (job-phút) |
| --- | --- | --- | --- | --- |
| Best-fit | 158,456 | 178.418,07 | 99.528,96 | 83.580,00 |
| PPO cũ | 159,249 | 178.050,95 | 107.455,81 | 93.930,00 |
| PPO học dài hơn | 158,701 | 178.449,76 | 101.973,29 | 85.365,00 |

Điểm tốt hơn: PPO học dài hơn so checkpoint cũ giảm JCT 0,344%, tổng chờ 5,102% và chờ lãng phí 9,118%; chi phí tăng 0,224%. Log đánh giá checkpoint cũ ghi toàn bộ 3.738 quyết định là first-fit. Checkpoint dài hơn sử dụng cả best-fit và worst-fit, cho thấy hành vi đã thay đổi.

Phần chưa tốt: so Best-fit trên cùng CSV, PPO dài hơn có JCT, P95, chi phí và tổng chờ đều cao hơn. Chỉ việc chọn nhiều hành động khác nhau chưa đủ chứng minh policy tốt hơn. Kết quả lựa chọn toàn first-fit chỉ mô tả checkpoint và lượt test cũ này; không áp dụng cho mọi mô hình PPO.

Vấn đề độ tin cậy của engine: tài liệu STABLE_SIMULATOR.md ghi nhận độ nhạy với số thực/thứ tự sự kiện và lỗi xử lý tài nguyên đa node ở nhánh placement lịch sử. Phiên bản stable-v2 dùng đồng hồ microsecond nguyên, quy tắc sự kiện cùng thời điểm rõ ràng và kiểm tra bảo toàn GPU/CPU. Chưa có thư mục kết quả retrain trên engine stable-v2 tại thời điểm khảo sát. Vì vậy các cải thiện lịch sử trên đây chỉ được trình bày như kết quả khám phá; cần huấn luyện và đánh giá lại cùng engine đã sửa trước khi dùng làm bằng chứng cải thiện chính.

## 9. PCN-inspired: học policy theo mục tiêu chi phí và thời gian

Cách làm: mô hình nhận 30 đặc trưng trạng thái, horizon và hai mục tiêu, tổng 33 đầu vào; MLP 33→64→64→5 chọn hệ số alpha trong {0; 0,001; 0,01; 0,1; 1}. Ngân sách chờ bằng alpha nhân chi phí tài nguyên job. Trajectory đã chạy cung cấp mục tiêu chi phí thực đạt; mô hình học tái hiện hành động bằng cross-entropy, kết hợp các episode Pareto. Có ba seed, mỗi seed 48 episode × 256 job; chọn mô hình/target trên validation trước test.

Đây là biến thể conditional imitation lấy ý tưởng PCN: target giữ cố định trong episode, còn thiếu cập nhật remaining-return và cơ chế đa dạng replay của phương pháp gốc. Kết luận kết quả chỉ áp dụng cho biến thể đã triển khai.

| Phương án | Tổng chi phí 8 lượt | JCT TB (phút) | P95 TB (phút) |
| --- | --- | --- | --- |
| Compute-Wait | 20.873,72 | 148,866 | 265,566 |
| Constant 15 phút | 49.648,80 | 149,613 | 261,101 |
| No-Wait | 50.253,50 | 144,008 | 249,685 |
| PCN-inspired | 49.192,28 | 149,818 | 289,328 |

Điểm tốt hơn: PCN giảm chi phí 2,112% so No-Wait và 0,920% so Constant-15. Nó cũng có chi phí thấp hơn Compute-Wait ở 1/8 kịch bản test, cho thấy có trường hợp đạt lợi ích cục bộ.

Phần chưa tốt: trung bình cả bộ, so Compute-Wait, chi phí PCN tăng 135,666%, JCT tăng 0,639% và P95 tăng 8,948%. So No-Wait, phần tiết kiệm chi phí đi kèm JCT tăng 4,035% và P95 tăng 15,877%. Vì vậy chưa có lý do chọn biến thể này thay Compute-Wait trong bộ test đã lưu.

Bằng chứng về hành vi: 83,35% quyết định PCN chọn alpha=0, tức chuyển cloud sớm khi chưa chạy local được; mức tiết kiệm chi phí do chờ vì thế còn hạn chế trong kết quả quan sát. Việc target cố định, replay chưa đủ đa dạng, state thiếu node-time map và thời lượng học ngắn có gây ra hành vi này hay không vẫn là các giả thuyết. Cần kiểm tra chúng riêng, không quy thất bại của biến thể cho toàn bộ phương pháp PCN.

## 10. Lookahead: kiểm tra còn dư địa cải thiện quyết định hay không

Cách làm: lấy 24 trạng thái trên ba đoạn validation; tại mỗi trạng thái thử năm ngân sách 0/1/5/10/15 phút, tổng 120 nhánh. Replay giữ cùng trạng thái và quyết định trước job đích; chỉ đổi quyết định của job đó, rồi tiếp tục queue-aware trên trạng thái mới đến khi tất cả job hoàn tất. Vì dùng tương lai thực để đánh giá các nhánh, đây là đối chứng phản thực, chưa phải policy học được để triển khai online.

Kết quả tích cực: 2/24 trạng thái có phương án giảm chi phí, đồng thời mean JCT và P95 không tăng quá 2% so baseline của cả đoạn. Ví dụ job 73 ở đoạn 6000: đổi ngân sách từ 15 xuống 1 phút giảm chi phí toàn workload 17,7984 giờ tài nguyên và giảm mean JCT 0,0307333 phút/job. Chọn 0 phút tại cùng trạng thái lại tăng chi phí. Ví dụ này cho thấy quyết định tốt phụ thuộc trạng thái, không chỉ là luôn chờ hoặc luôn chuyển cloud.

Giới hạn: mỗi nhánh bắt đầu từ quỹ đạo baseline, nên không cộng các khoản tiết kiệm thành lợi ích của một scheduler kết hợp. Hai mươi hai trạng thái còn lại chưa có cải thiện chi phí thỏa điều kiện trong tập hành động đã thử. Mẫu nhỏ có phân tầng không đại diện cho tỷ lệ toàn trace; lookahead cũng chưa cung cấp mức tối ưu toàn cục.

## 11. Vì sao đã có cải thiện nhưng chưa đủ kết luận AI vượt baseline?

Thứ nhất, kết quả phụ thuộc baseline. Simple-96 giảm rõ tổng chờ so queue-aware, trong khi so No-Wait chỉ tiết kiệm khoảng 1,33% chi phí và JCT hơi tăng. Trong mô hình cloud vô hạn, local/cloud cùng tốc độ và không có trễ khởi động, JCT bằng runtime cộng thời gian chờ. No-Wait vì vậy có lợi thế về thời gian mang tính cấu trúc trong mô hình; lợi thế đó không khẳng định nó tối ưu chi phí hoặc tối ưu trong hệ thống thực.

Thứ hai, các mục tiêu có thể xung đột. Tổng chờ giảm nhưng chờ lãng phí tăng ở nhiều pilot ngắn; chi phí giảm nhưng P95 tăng ở PCN; PPO placement giảm JCT so bản cũ nhưng tăng chi phí. Cần trình bày đồng thời chi phí, JCT trung bình và đuôi độ trễ, thay vì chọn một chỉ số thuận lợi để gọi là tốt hơn toàn diện.

Thứ ba, quan sát về dữ liệu và thực thi giới hạn mức suy rộng: ít seed, test trace tái sử dụng, episode thường bắt đầu cụm rỗng và runtime được cung cấp. Tăng số lượt học trên cùng sáu workload hoặc bootstrap nhiều lần không tự tạo thêm thông tin nguồn độc lập. Các bảng hiện tại là bằng chứng mô tả; chưa có khoảng tin cậy đủ để gọi mọi cải thiện nhỏ là có ý nghĩa thống kê.

Thứ tư, cần tách lỗi mô phỏng với chất lượng AI. Những vấn đề clock, tie event và multi-node ở nhánh placement có bằng chứng trong tài liệu sửa engine; đây là lý do phải huấn luyện lại trên engine đã ổn định. Còn các giải thích như reward chưa tốt, state chưa đủ hoặc số episode chưa đủ phải được kiểm tra bằng ablation, không nên viết như nguyên nhân đã được chứng minh.

## 12. Kết luận và hướng đánh giá tiếp

Khảo sát xác nhận dự án đã có mô hình AI được huấn luyện, không chỉ dừng ở đề xuất. Những kết quả tích cực đáng giữ gồm: REINFORCE giảm chi phí/JCT so queue-aware; PPO v2 giảm mạnh tổng chờ trong bộ test đã lưu; đánh giá 10.000 job giảm cả tổng chờ và chờ lãng phí so queue-aware; placement học dài hơn cải thiện một số chỉ số so checkpoint cũ; PCN tiết kiệm chi phí so No-Wait; và lookahead tìm được các quyết định có lợi cục bộ.

Mức kết luận phù hợp là AI đã tìm được một số điểm đánh đổi tốt hơn các baseline cụ thể, nhưng chưa có bằng chứng cải thiện ổn định trước baseline mạnh trên workload độc lập và engine nhất quán. Ưu tiên tiếp theo là hoàn tất kiểm chứng engine, retrain placement trên stable-v2, đặt mục tiêu chi phí–độ trễ trước khi chọn mô hình, dùng test mới và báo nhiều seed. Với forecast, cần đánh giá rollout lập lịch sau khi tích hợp dự báo, bên cạnh accuracy hoặc MAE.

## 13. Nguồn mã và bảng số liệu để kiểm tra lại

[S1] C:\Starburst_AI_archive_2026_10_12\manifest.json; variable_load_results\KET_QUA.md và test_metrics.csv.

[S2] C:\Starburst_policy_trial\train_test.py; KET_QUA.md; results\summary.csv và model_seed42/43.pt.

[S3] C:\Starburst_ppo_trial\train_test.py; KET_QUA.md; results\summary.csv, selection.csv và validation.csv.

[S4] C:\Starburst_ppo_v2\train_test.py; KET_QUA.md; results\summary.csv; results_10k\summary.csv và các action CSV.

[S5] C:\Starburst_wait_forecast\train.py; config.json; results\metrics.csv, train_data.csv, test_predictions.csv và wait_forecast.joblib.

[S6] C:\Starburst_placement_ai\placement_100k\KET_QUA.md; comparison_longer\summary.csv, KET_QUA.md và ppo_old_actions.csv; STABLE_SIMULATOR.md.

[S7] C:\Starburst_placement_ai\pcn_wait_pilot\run.py; KET_QUA.md; results\test_summary.csv và test_actions.csv; pcn_seed42/43/44.pt.

[S8] C:\Starburst_lookahead\run.py; KET_QUA.md; results\counterfactuals.csv và best_single_changes.csv.
