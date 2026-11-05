00. Tổng quan và kế hoạch tái lập kết quả Starburst
Báo cáo thực nghiệm — cập nhật ngày 03/11/2026. Mã nguồn và kết quả được công bố tại nhánh phuc của kho GitHub Starburst; thư mục làm việc trên máy chạy là C:\Starburst.
1. Bài toán và mục tiêu tái lập
Bối cảnh và trường hợp áp dụng
Starburst giải quyết bài toán lập lịch trong môi trường tính toán lai, gồm cụm máy chủ nội bộ (cluster) có năng lực hữu hạn và tài nguyên thuê trên đám mây (cloud). Người dùng gửi các công việc tính toán (job), chẳng hạn huấn luyện mô hình học máy theo lô. Mỗi job có nhu cầu GPU, CPU và thời gian chạy khác nhau. Khi nhiều job đến cùng lúc, cụm nội bộ có thể hết chỗ dù vẫn có tài nguyên nhàn rỗi ở các thời điểm khác.
Trong tình huống này, job mới đến có hai lựa chọn: chờ tài nguyên trên cluster riêng hoặc chuyển lên cloud. Chờ có thể tận dụng tài nguyên đã đầu tư và giảm tiền thuê cloud, nhưng làm tăng thời gian hoàn thành. Chuyển sớm lên cloud có thể giảm thời gian chờ, đồng thời phát sinh chi phí. Cloud bursting là việc dùng cloud để bổ sung năng lực xử lý cho cluster riêng trong những giai đoạn cần thiết.
Bài toán lập lịch là xác định job nào chạy trên cụm nội bộ, được chờ bao lâu và khi nào chuyển lên cloud. Starburst gán thời gian chờ tối đa cho từng job theo chính sách chờ (waiting policy), kết hợp với cơ chế chọn job và cấp tài nguyên. Mục tiêu là giảm chi phí cloud trong khi giữ mức tăng thời gian hoàn thành job (Job Completion Time, JCT) ở mức phù hợp.
Mô hình phù hợp với phòng nghiên cứu, trường đại học hoặc doanh nghiệp có cụm GPU dùng chung, chạy công việc theo lô và có tải biến động. Job cần có khả năng chờ và thực thi trên cả cụm nội bộ lẫn cloud. Hiệu quả còn phụ thuộc vào khả năng di chuyển dữ liệu và môi trường phần mềm tương thích. Thí nghiệm data gravity trong báo cáo khảo sát ảnh hưởng của một mức trễ dữ liệu giả định.
Ví dụ minh họa: một phòng nghiên cứu có cluster 64 node. Khi tài nguyên đang được sử dụng hết, job mới phải chờ hoặc thuê cloud. Một job có thể hoàn tất sớm và giải phóng chỗ cho job đang chờ, nên việc chuyển ngay mọi job lên cloud có thể làm tăng chi phí. Ngược lại, cho mọi job chờ quá lâu có thể kéo dài JCT. Con số 64 node trong ví dụ chỉ minh họa một cấu hình; Hình 7 khảo sát nhiều kích thước cluster.
Mô hình hệ thống
[Ảnh trong Docs]
Hình tổng quan. Khi đủ tài nguyên, job được chạy trên cụm nội bộ. Nếu chưa đủ chỗ, job ở trong hàng đợi đến khi được cấp tài nguyên hoặc hết thời gian chờ cho phép; trường hợp hết hạn được chuyển lên cloud. Sơ đồ mô tả cách hệ thống xử lý một job.
Mục tiêu của bản tái lập
Bản tái lập chạy lại các thí nghiệm bằng dữ liệu, chương trình mô phỏng và cấu hình tác giả phát hành, rồi so sánh với kết quả trong bài báo. Ba nội dung đánh giá chính gồm: sự đánh đổi giữa chi phí và JCT của các chính sách; vai trò của từng cơ chế Starburst; ảnh hưởng của tải, độ biến động và điều kiện thực thi đến kết quả.
Kết quả báo cáo gồm dữ liệu và cấu hình đầu vào đã xác định, kết quả lưu sau từng lượt chạy (checkpoint), bảng chỉ số đánh giá (metric), biểu đồ và phần phân tích. Mức độ phù hợp với bài báo được đánh giá bằng số liệu và xu hướng trên các biểu đồ.
2. Phạm vi thực nghiệm
Phần tái lập mô phỏng tập trung vào Hình 7–16, sử dụng trace Philly, Helios Venus và workload sinh từ hai nguồn này. Trace là lịch sử các job đã ghi nhận; workload là tập job đưa vào một lượt mô phỏng. Kết quả mô phỏng phản ánh mô hình chi phí và tài nguyên của tác giả. Phần triển khai Kind/AWS là một thử nghiệm riêng, được đánh giá theo cấu hình và log thực tế của phần đó.
| Nhóm hình | Nội dung đánh giá |
| 7–8 | Hiệu quả tổng thể: chi phí, JCT, mức sử dụng cluster và đường đánh đổi Pareto. |
| 9–11 | Tác động của chính sách chờ và cơ chế Out-of-Order (OO). |
| 12–13 | Thời gian chờ/JCT ở các phân vị và ảnh hưởng của ngân sách chờ. |
| 14–16 | Ảnh hưởng của data gravity, độ biến động job đến, thuật toán hàng đợi và bin-packing. |
Tên script hoặc notebook phát hành có thể khác số hình trong bài báo. Ví dụ, fig14.sh và fig14_ablate_robustness.ipynb dùng cho thí nghiệm mức độ job đến dồn dập (burstiness), được trình bày tại Hình 15. Mỗi tab ghi rõ script và notebook dùng để tạo hình tương ứng.
3. Phương pháp tái lập
Bước 1 — Xác định cấu hình. Dữ liệu, seed, số job, tải, tài nguyên cụm, chính sách và warmup được lấy từ script, bộ lọc và notebook của tác giả. Hash, tức mã nhận diện nội dung tệp, được lưu để xác định đúng phiên bản dữ liệu và mã nguồn.
Bước 2 — Chạy mô phỏng. Mỗi cấu hình là một tổ hợp tham số; toàn bộ tập cấu hình của một thí nghiệm gọi là sweep. Chương trình Ralph lần lượt thực hiện các lượt chạy, lưu checkpoint và log để có thể tiếp tục sau gián đoạn.
Bước 3 — Kiểm tra số liệu. Kết quả được kiểm tra về số cấu hình, tính duy nhất, dữ liệu nguồn, tham số đã chạy và tính hữu hạn của metric. Khi có dữ liệu từng job, JCT được tính lại và so với giá trị tổng hợp do simulator lưu. Hình chỉ giữ số liệu tổng hợp được ghi rõ phạm vi kiểm tra.
Bước 4 — Vẽ và đối chiếu. Biểu đồ được dựng từ kết quả chạy lại bằng công thức của notebook tương ứng, gồm đúng đơn vị và cách chuẩn hóa. Việc đối chiếu sử dụng đúng hình trong PDF bài báo. Chú thích ghi rõ đường nào là kết quả chạy lại, đường nào là tham chiếu và ý nghĩa của từng kiểu nét.
Bước 5 — Lập báo cáo. Ảnh, bảng số liệu, kết quả kiểm tra và nhận xét được lưu vào báo cáo và nhánh phuc. Dữ liệu thô, checkpoint và log lớn được giữ tại máy chạy. Phần phân tích nêu kết quả thu được, mức độ phù hợp với bài báo và các sai khác còn lại.
4. Chỉ tiêu và mức độ kiểm chứng
JCT là thời gian từ khi job đến đến khi hoàn tất, gồm thời gian chờ và thời gian chạy. Chi phí cloud được tính theo lượng tài nguyên và thời gian chạy theo mô hình của tác giả. Mức sử dụng cụm (cluster utilization) thể hiện phần tài nguyên được sử dụng. Phân vị P90/P99 là ngưỡng mà 90%/99% số job có thời gian không vượt quá ngưỡng đó; chúng phản ánh các job chậm ở phần đuôi phân bố.
Đơn vị và cách chuẩn hóa được xác định riêng cho từng hình. Ví dụ, một số notebook ghi ký hiệu “$” nhưng đã chia số liệu cho giá trị lớn nhất của tập kết quả. Khi đó, trục 0–1 biểu thị tỷ lệ chuẩn hóa; giá trị tiền tuyệt đối được đọc từ bảng số liệu gốc.
| Mức đánh giá | Bằng chứng | Kết luận cho phép |
| Chạy đủ cấu hình | Grid và checkpoint đầy đủ | Hoàn thành tập cấu hình đã xác định. |
| Kiểm tra nội bộ | Hash, cấu hình, số job, metric tính lại | Kết quả local nhất quán với đầu vào và phép tính đã kiểm tra. |
| So xu hướng | Đường cong local và đúng hình PDF | Nhận xét về xu hướng định tính. |
| So tọa độ | Giá trị tham chiếu trích từ PDF hoặc dữ liệu tác giả | Sai lệch so với dữ liệu tham chiếu trích được; kết luận cùng cấu hình còn cần tham số của từng điểm. |
5. Phần thực hiện trong bản tái lập
Bản tái lập sử dụng thuật toán lập lịch của tác giả và bổ sung công cụ phục vụ thực nghiệm: điều phối các lượt chạy, tiếp tục từ checkpoint hợp lệ, ghi nguồn dữ liệu và phiên bản mã, kiểm tra lại metric, ánh xạ notebook với hình bài báo và lưu kết quả có thể kiểm tra lại. Đóng góp của phần này nằm ở quy trình tái lập và kiểm tra thực nghiệm.
6. Trạng thái và công việc tiếp theo
Trạng thái kiểm tra ngày 03/11/2026: Hình 7 có đủ 160 cấu hình Helios và 160 cấu hình Philly. Hình 9–16 đã hoàn tất các lượt mô phỏng và có biểu đồ local. Hàng đợi Ralph ghi hoàn tất lúc 13:48:16 ngày 03/11/2026 (Asia/Saigon); việc đối chiếu số liệu từng điểm với bài báo còn thiếu ở một số hình.
| Hình | Trạng thái local | Việc còn lại |
| 7 | Helios 160/160; Philly 160/160; đã có biểu đồ và kiểm tra nội bộ. | Làm rõ sai khác khoảng thời gian trace Philly và bổ sung đối chiếu số từng điểm. |
| 8 | Bộ chạy lại mới còn thiếu cấu hình; bộ lịch sử đã có đối chiếu một phần. | Hoàn tất bộ mới có manifest đầy đủ, rồi cập nhật hình và đối chiếu. |
| 9–12 | Các sweep đã đủ: 156; 88+74; 224; 96 cấu hình. Đã dựng ảnh local và ghi báo cáo. | Đã bổ sung ảnh chồng và bảng tọa độ với PDF. Những đường còn khác được nêu trong tab tương ứng; ghép cặp cấu hình vẫn cần log gốc. |
| 13 | Philly 53/53, Helios 56/56; đã dựng ảnh và kiểm tra nội bộ. | Hoàn thiện mức so sánh định lượng với bài báo. |
| 14 | 192/192; đã dựng ảnh và kiểm tra nội bộ. | Hoàn thiện mức so sánh định lượng với bài báo. |
| 15 | 208/208; đã dựng ảnh và kiểm tra nội bộ. | Đã bổ sung ảnh chồng và bảng tọa độ với PDF. Những đường còn khác được nêu trong tab tương ứng; ghép cặp cấu hình vẫn cần log gốc. |
| 16 | Scheduling 51/51 và bin-packing 34/34; đã dựng hình và kiểm tra nội bộ. | Đã bổ sung ảnh chồng và bảng tọa độ với PDF. Những đường còn khác được nêu trong tab tương ứng; ghép cặp cấu hình vẫn cần log gốc. |
Đã hoàn tất các sweep Hình 7–16, gồm bộ mới Hình 8 với 153/153 cấu hình. Kết quả local, audit, ảnh đối chiếu và thời lượng chạy được lưu cùng báo cáo. Một số khác biệt đường cong ở Hình 8 Helios, Hình 10 và Hình 13 Philly vẫn chưa xác định nguyên nhân; báo cáo giữ rõ giới hạn này.
7. Tiêu chí hoàn thành và tổ chức tài liệu
Một hình được báo cáo đầy đủ khi có số cấu hình đúng phạm vi, ảnh vẽ từ kết quả local, bảng metric, kiểm tra số liệu, đối chiếu với bài báo và phân tích kết quả. Các giới hạn còn lại được ghi tại từng tab, cùng nguồn log thời gian và tình trạng lưu tài liệu.
Thời gian được trình bày theo Asia/Saigon. Khi có log, báo cáo ghi mốc bắt đầu/kết thúc và tổng thời lượng các cấu hình thành công. Với các lượt chạy song song, tổng thời lượng này khác thời gian thực từ lúc bắt đầu đến lúc kết thúc. Thời gian gián đoạn, chạy lại, kiểm tra và vẽ được ghi riêng khi có số đo; phần thiếu log được nêu rõ.
Tab 01 mô tả nguồn và chuẩn bị dữ liệu; tab 02 trình bày cách chạy và kiểm tra; tab 03 giải thích cơ chế mô phỏng; tab 07–16 báo cáo từng thí nghiệm theo thứ tự: mục tiêu → khái niệm/cách đọc → dữ liệu/tham số → cách chạy → kết quả → bằng chứng → giới hạn.
Nguồn theo dõi tiến độ: reproduction_results/ralph/status.json, journal.jsonl và log tiến trình. Kế hoạch vận hành đầy đủ được lưu trong reproduction/RALPH_PLAN_VI.md. Việc kết thúc hàng đợi và việc hoàn thành toàn bộ báo cáo là hai mốc riêng.


Bảng tổng hợp thời gian chạy các hình
Cập nhật 05/11/2026. Thời gian thực thi là tổng thời lượng các cấu hình thành công; thời gian lịch là khoảng từ bắt đầu đến kết thúc, gồm cả gián đoạn và chạy lại.
| Hình / thí nghiệm | Thời gian thực thi | Thời gian lịch |
| 7 — Helios | Ước tính 3 giờ 06 phút | Chưa xác định |
| 7 — Philly | 1 giờ 36 phút | Chưa xác định; 2 worker |
| 8 — Philly | 12 giờ 56 phút; đủ 80/80 | Thiếu log thời gian lịch |
| 8 — Helios | 4 giờ 28 phút; đủ 73/73 | Thiếu log thời gian lịch |
| 9 | 6 giờ 40 phút | Thiếu timestamp |
| 10a — chính sách chờ | 2 giờ 47 phút | 2 giờ 47 phút |
| 10b — OO | 6 giờ 13 phút | 6 giờ 14 phút |
| 11 | 2 giờ 04 phút | 2 giờ 05 phút |
| 12 | 1 giờ 55 phút | 1 giờ 55 phút |
| 13 — Philly | 2 giờ 56 phút | 4 giờ |
| 13 — Helios | 1 giờ 41 phút | 1 giờ 41 phút |
| 14 | 1 giờ 18 phút | 1 giờ 18 phút |
| 15 | 13 giờ 20 phút | 15 giờ 54 phút |
| 16 — hàng đợi | 2 giờ 24 phút | 12 giờ 23 phút |
| 16 — bin-packing | 2 giờ 05 phút | 3 giờ 13 phút |
Cơ sở ước lượng Hình 7 Helios: còn log thời lượng của 116/160 cấu hình. Lấy thời lượng trung bình riêng của từng policy, nhân với 32 cấu hình của policy đó rồi cộng lại được khoảng 11.172 giây, tương đương 3 giờ 06 phút. Đây là tổng thời lượng cấu hình ước tính, chưa tính đầy đủ gián đoạn và chạy lại. Các cấu hình thiếu log chủ yếu thuộc nhóm ít node, nên ước lượng có thể sai lệch theo tải.
Hình 7 Philly chạy song song hai worker; tổng thời lượng cấu hình không tương đương thời gian chờ thực tế. Hình 15–16 có gián đoạn nên thời gian lịch dài hơn thời lượng thực thi được lưu trong checkpoint. Thời gian trong bảng được làm tròn đến phút; chưa gồm thời gian kiểm tra, vẽ và cập nhật báo cáo.


