Nguồn đồng bộ: https://docs.google.com/document/d/1rjhOPMoRO0BcVyg7dYwuV8q6wrOW15Fqd60DylP-9yA/edit?tab=t.ql7p32tzwate

# Hình 10 — Chính sách chờ và thứ tự xét job

## Mô hình tái lập Hình 10

[Ảnh đã chèn trong tab Google Docs]

Hình 10 gồm hai thí nghiệm: panel (a) thay đổi chính sách chờ trên Helios; panel (b) bật/tắt cơ chế xét job ngoài thứ tự (OO) trên Philly. Các cấu hình thay đổi hệ số chờ để tạo đường chi phí–JCT.

Cập nhật 01/11/2026: đã chạy đủ hai sweep local, 88/88 và 74/74 cấu hình. Đã kiểm tra nội bộ output; chưa xác minh sai số từng điểm bài báo.

## 1. Mục tiêu thí nghiệm

Hình 9 chọn một mức ngân sách chờ rồi so sánh các policy. Hình 10 thay đổi mức chờ để xem cả đường đánh đổi giữa chi phí cloud và thời gian hoàn thành. Nhờ đó có thể phân biệt lợi ích do cách chia thời gian chờ với lợi ích do cơ chế xét job ngoài thứ tự.

Panel (a) hỏi: khi đều bật OO, các policy có những lựa chọn chi phí–thời gian nào? Panel (b) hỏi: cùng một policy và workload, bật OO làm đường đánh đổi thay đổi ra sao? Hai panel dùng hai workload khác nhau, nên không so trực tiếp tọa độ giữa chúng.

## 2. Khái niệm cần hiểu trước khi đọc

Job là tác vụ cần CPU/GPU. JCT = thời điểm hoàn tất − thời điểm đến, gồm cả chờ và chạy. Waiting policy là quy tắc cấp ngân sách chờ trước khi xử lý việc chuyển cloud. OO (Out-of-Order) cho phép xét job phía sau khi job đầu hàng chưa được cấp tài nguyên, theo cơ chế simulator.

Biên Pareto gồm các cấu hình mà việc cải thiện một mục tiêu phải đánh đổi bằng mục tiêu còn lại trong tập đang xét. Ví dụ, A có JCT 1,6 giờ và chi phí 0,4, B có JCT 1,7 giờ và chi phí 0,25: A nhanh hơn, B rẻ hơn. C có JCT 1,8 giờ và chi phí 0,45 bị cả A và B lấn át. Các số này dùng để minh họa khái niệm. Với kết quả mô phỏng, biên Pareto cần được xác định từ toàn bộ các điểm trên cùng workload.

## 3. Cách đọc Hình 10

Trục X biểu diễn JCT trung bình, tính bằng giờ. Trục Y biểu diễn chi phí cloud chia cho chi phí lớn nhất trong tập cấu hình được notebook sử dụng. Điểm gần góc dưới trái có cả thời gian hoàn thành và chi phí thấp. Trục chi phí giữ nhãn “Cloud Cost (%)” của notebook và dùng giá trị tỷ lệ 0–1; giá trị 0,25 tương ứng 25% mẫu số.

Mỗi điểm tổng hợp một cấu hình chạy trên toàn bộ tập job. Các mức hệ số chờ tạo ra các điểm trên đường. Trong panel (b), nét liền biểu diễn OO và nét đứt biểu diễn No-OO; cả hai đều được dựng từ checkpoint local. Marker sao và X đánh dấu các hệ số chờ được chọn trong notebook.

## 4. Dữ liệu và tham số

| Thiết lập | Panel (a) | Panel (b) |
| --- | --- | --- |
| Workload sinh từ trace | Helios synthetic | Philly synthetic |
| Arrival rate | 36 job/giờ | 32 job/giờ |
| Số job mỗi cấu hình | 300.000 | 300.000 |
| Seed; cluster | 1337; 64 node × 8 GPU, 48 CPU/node | 1337; 64 node × 8 GPU, 48 CPU/node |
| Scheduler; bin-packing | FIFO; first-fit | FIFO; first-fit |
| Warmup | 5.000; giữ biên inclusive gốc | 5.000; giữ biên inclusive gốc |
| Số cấu hình riêng biệt | 88/88 | 74/74 |
| Tham số thay đổi | Policy, waiting factor; bật OO | Compute-/Star-Wait, factor và OO/No-OO |

Bộ công việc được tạo bằng cách lấy mẫu đặc điểm job từ trace và sinh lịch đến theo cấu hình tác giả. Bộ cấu hình lấy từ fig10.sh và bộ lọc gốc. Mã chạy thí nghiệm sửa lỗi gõ contant-0.25 thành constant-0.25 và loại hai cấu hình trùng hoàn toàn; các thay đổi được ghi trong manifest.

## 5. Cách tái lập

Quy trình gồm tạo bộ cấu hình từ script và bộ lọc, chạy mô phỏng, lưu kết quả từng cấu hình, kiểm tra các mảng đầu ra rồi thực thi cell vẽ. Panel (a) dùng cell 3–4 và panel (b) dùng cell 7–8 của fig10_ablate_pareto.ipynb. PDF hình do tác giả phát hành được dùng làm tham chiếu.

Panel (b) chuẩn hóa chi phí bằng giá trị lớn nhất trong 74 cấu hình: 257219,459722 đơn vị chi phí mô phỏng. Mỗi panel có mẫu số riêng; việc so sánh mức chi phí giữa hai bộ dữ liệu cần dùng số liệu trước chuẩn hóa.

## 6. Kết quả local và ý nghĩa

Panel (a) thể hiện các lựa chọn chi phí–thời gian khi thay mức chờ của mỗi chính sách. Để chọn cấu hình, có thể so chi phí dưới cùng giới hạn JCT hoặc so JCT dưới cùng giới hạn chi phí.

Panel (b) cho thấy ở các marker được chọn, OO vừa giảm cost vừa giảm JCT so với No-OO:

| Policy / factor | No-OO: JCT; cost | OO: JCT; cost |
| --- | --- | --- |
| Compute-Wait / 0,08 | 4,141421 giờ; 114709,201667 | 4,105550 giờ; 35739,578889 |
| Star-Wait / 0,8 | 4,306546 giờ; 175342,326944 | 4,129397 giờ; 39740,501111 |

Chi phí trong bảng dùng đơn vị mô phỏng trước chuẩn hóa. Các kết quả này cho thấy lợi ích của OO ở hai cặp cấu hình được đánh dấu; mức cải thiện của những cấu hình khác cần được xem xét riêng.

## 7. Đánh giá dựa vào đâu?

Đã có đủ 88 và 74 checkpoint. Tính lại JCT từ start − arrival + runtime, theo mask warmup của simulator: sai lệch lớn nhất panel (a) 1,823 × 10⁻¹² giờ, panel (b) 5,912 × 10⁻¹² giờ. Panel (b) còn kiểm tra hash nguồn/trace, danh tính cấu hình từng output, số job và metric hữu hạn.

Đối chiếu trực quan với Hình 10 ở trang PDF 12/trang in 47 cho thấy xu hướng tương tự: OO đưa các lựa chọn chi phí–JCT xuống thấp và sang trái. Sai số số liệu từng điểm so với bài báo chưa được xác định. Sai lệch JCT nêu trên đánh giá tính nhất quán giữa các mảng output và chỉ số đã lưu.

## 8. Cách chạy lại và tệp bằng chứng

Trong C:\Starburst, vẽ/kiểm tra checkpoint đã có:

python reproduction/render_fig10_waiting.py

python reproduction/render_fig10_oo.py

Để chạy hoặc tiếp tục hàng đợi mô phỏng, dùng: python reproduction/ralph_figures.py. Trước khi chạy, kiểm tra PID và manifest để bảo đảm chỉ có một controller ghi vào bộ kết quả. Theo status.json lúc rà soát ngày 03/11/2026, hàng đợi Hình 10–16 đã hoàn tất bước mô phỏng; có thể dùng các lệnh renderer để kiểm tra và dựng lại hình từ checkpoint.

Thư mục ảnh, metrics CSV, audit và checks. Nguồn: simulator_scripts/fig10.sh; skyburst/notebooks/fig10_ablate_pareto.ipynb. Code và kết quả công bố trên nhánh phuc.

## 9. Ảnh Hình 10a — waiting policies, local

[Ảnh đã chèn trong tab Google Docs]

## 10. Ảnh Hình 10b — OO/No-OO, local

Nét liền và nét đứt đều được vẽ từ checkpoint local; lần lượt là OO và No-OO.

[Ảnh đã chèn trong tab Google Docs]

## Thời gian chạy (Asia/Saigon)

Múi giờ Asia/Saigon. Hình 10a: 88/88 cấu hình; bắt đầu 01/11/2026 10:15:59, hoàn tất 13:03:26 cùng ngày; khoảng thời gian lịch 2 giờ 47 phút 27 giây. Tổng seconds của checkpoint thành công: 10.004,46 giây (2 giờ 46 phút 44,46 giây).

Hình 10b: 74/74 cấu hình; bắt đầu 01/11/2026 13:03:32, hoàn tất 19:17:14 cùng ngày; khoảng thời gian lịch 6 giờ 13 phút 42 giây. Tổng seconds của checkpoint thành công: 22.397,91 giây (6 giờ 13 phút 17,91 giây).

Nguồn thời gian là journal của Ralph và trường seconds trong checkpoint. Khoảng thời gian lịch bao gồm các khoảng nghỉ và công việc giữa hai lượt; tổng seconds chỉ cộng thời lượng cấu hình thành công. Thời gian gián đoạn, chạy lại, kiểm tra và vẽ hình chưa được đo riêng.

## Đối chiếu trực tiếp với đường trong bài báo

Nét liền là kết quả mô phỏng local; nét đứt là đường trích từ đúng PDF bài báo. Cùng màu biểu diễn cùng chính sách. Với hình có nhiều nhánh, dấu tròn và dấu chéo phân biệt các biến thể thí nghiệm.

Hình 10a — các chính sách chờ

Phần lớn đường chồng sát. Constant-Wait còn một đoạn khác nhỏ; số đỉnh được giữ trong đường local là 18, còn đường bài báo là 17. Chưa có nhãn tham số tại từng đỉnh PDF để xác định trực tiếp cấu hình gây khác biệt.

[Ảnh đã chèn trong tab Google Docs]

Hình 10b — có và không có OO

Các đường còn lệch rõ về chi phí. Mẫu số chuẩn hóa local là 257219,459722, trong khi cấu hình mốc có chi phí 232810,866944 nên được vẽ ở 0,905106 thay vì 1 như bài báo. Giá trị lớn nhất local thuộc Star-Wait, factor 0,2, không OO. Cần kiểm tra nguyên nhân chênh chi phí ở cấu hình này; ảnh giữ kết quả gốc để thấy sai khác.

[Ảnh đã chèn trong tab Google Docs]

Tọa độ của cả hai nguồn và bảng khoảng cách đường cong được lưu trong reproduction/report/overlays/. Khoảng cách được đo sau khi chia mỗi trục cho độ rộng hoặc chiều cao khung hiển thị; kết quả đánh giá mức trùng hình học của đường biểu diễn. Việc đối chiếu cùng một cấu hình vẫn cần nhãn tham số hoặc log gốc của tác giả.

Thời gian dựng ảnh chồng và tính khoảng cách đường cong: 2026-11-03 22:31:14 đến 2026-11-03 22:31:15 (UTC+07:00), tổng 0,834 giây cho 2 ảnh. Số đo này gồm đọc/hiệu chuẩn tọa độ, đối chiếu và xuất ảnh; thời gian mô phỏng, kiểm tra bố cục và cập nhật Docs được tính riêng.

