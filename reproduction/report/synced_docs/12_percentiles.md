Nguồn đồng bộ: https://docs.google.com/document/d/1rjhOPMoRO0BcVyg7dYwuV8q6wrOW15Fqd60DylP-9yA/edit?tab=t.oberk3juzk0z

# Hình 12 — Phân vị thời gian chờ và hoàn thành

## Mô hình tái lập Hình 12

[Ảnh đã chèn trong tab Google Docs]

Hình 12 đánh giá thời gian chờ và JCT của từng công việc, sau đó tính giá trị trung bình cùng các phân vị P90 và P99. Cách đánh giá này cho biết các công việc chậm nhất chịu ảnh hưởng như thế nào khi thay đổi chính sách chờ.

Thí nghiệm đã hoàn tất 96/96 cấu hình ngày 01/11/2026.

## 1. Mục tiêu và khái niệm

Hình 12 đánh giá chính sách chờ qua cả giá trị trung bình và nhóm công việc có thời gian dài nhất. P90 là ngưỡng mà khoảng 90% công việc có giá trị thấp hơn hoặc bằng; P99 là ngưỡng tương ứng với 99%. Hai phân vị này mô tả phần đuôi của phân bố thời gian trong tập công việc.

Thời gian chờ được tính bằng thời điểm bắt đầu trừ thời điểm đến. JCT bằng thời gian chờ cộng thời gian thực thi. So sánh các chỉ số này giúp nhận biết chính sách ưu tiên được phần lớn công việc nhưng có thể khiến một nhóm nhỏ phải chờ lâu hơn.

## 2. Cách đọc và điểm cần chú ý

Trục ngang là tải hệ thống, bằng tổng GPU-giờ chia cho tích của khoảng thời gian trace, số node và 8 GPU/node; các hằng số lấy từ notebook. Trục dọc tính bằng giờ. Bốn biểu đồ lần lượt so sánh trung bình với P90 thời gian chờ, trung bình với P99 thời gian chờ, trung bình với P90 JCT và trung bình với P99 JCT. Màu xanh biểu diễn Constant-Wait, cam biểu diễn Star-Wait và đỏ biểu diễn Compute-Wait.

Trong notebook, nét liền mang nhãn “50%” nhưng được vẽ từ avg_waiting hoặc avg_jct, tức giá trị trung bình. Báo cáo diễn giải nét này là trung bình và giữ nguyên ảnh notebook để đối chiếu mã nguồn. Nét chấm biểu diễn P90 hoặc P99 tùy biểu đồ. Chỉ số 99_wait trong simulator bị giới hạn tối đa ở 24 giờ, nên P99 thời gian chờ được trình bày theo giới hạn này.

## 3. Dữ liệu và tham số

Thí nghiệm phát lại trace Helios gồm 170.384 công việc cho mỗi cấu hình. Có 32 kích thước cụm × 3 chính sách chờ, tổng cộng 96 cấu hình. Mỗi node có 8 GPU, 48 CPU; seed = 1994; hàng đợi dùng FIFO, cấp tài nguyên bằng first-fit. Warmup loại phần đầu và cuối theo biên chỉ số gốc của simulator, với tham số 5.000. Các chính sách, loop và tham số được giữ theo fig12.sh và bộ lọc của tác giả.

## 4. Cách thực hiện và chạy lại

Sau khi chạy simulator theo bộ cấu hình gốc, chương trình lưu kết quả từng công việc vào checkpoint. Bộ kiểm tra đối chiếu hash, tham số và số công việc, rồi tính lại trung bình, P90 và P99. Phân vị dùng phương pháp nearest và giữ giới hạn 24 giờ của 99_wait. Kết quả được chuyển thành bảng dữ liệu để vẽ bằng các ô mã 3–6 và 8–11 của notebook; ảnh ghép giữ bố cục 2×2 của bài báo.

python reproduction/render_fig12.py

Lệnh được chạy tại C:\Starburst và sử dụng checkpoint đã lưu để kiểm tra, dựng lại biểu đồ.

## 5. Kết quả

Star-Wait và Compute-Wait có P90 thời gian chờ gần 0 ở nhiều mức tải, trong khi P99 cao hơn rõ rệt. Phần lớn công việc vì vậy được bắt đầu sớm, còn một nhóm nhỏ phải chờ lâu hơn. P99 JCT vẫn cao do bao gồm cả thời gian thực thi của các công việc dài.

Ví dụ 64 node (giờ):

| Chính sách chờ | Chờ trung bình | P90 chờ | P99 chờ | P99 JCT |
| --- | --- | --- | --- | --- |
| Constant-Wait | 0,019044 | 0,024444 | 0,446944 | 38,768722 |
| Compute-Wait | 0,036718 | 0 | 0,416919 | 39,903889 |
| Star-Wait | 0,026470 | 0 | 0,25 | 39,143333 |

## 6. Bằng chứng và giới hạn

Cả 96 cấu hình đã được kiểm tra hash của nguồn và trace, tham số từng kết quả và sự nhất quán giữa giá trị thống kê với dữ liệu từng công việc. Sai lệch lớn nhất khi tính lại trung bình JCT, trung bình chờ và các phân vị P90/P99 là 9,004 × 10⁻¹³ giờ. Đối chiếu trực quan với Hình 12 ở trang 12 của PDF (trang in 47) cho thấy xu hướng tương tự. Sai lệch tính lại ở trên đánh giá tính nhất quán của dữ liệu local; sai lệch giữa từng điểm local và bài báo còn cần xác minh.

Ảnh cùng metrics.csv, audit.csv và checks.json được lưu tại reproduction/report/fig12_local/. Nguồn cấu hình là simulator_scripts/fig12.sh; nguồn vẽ là skyburst/notebooks/fig12_ablate_jct_percentile.ipynb.

## 7. Biểu đồ kết quả

[Ảnh đã chèn trong tab Google Docs]

## Thời gian chạy (Asia/Saigon)

Đã hoàn tất 96/96 cấu hình. Theo Asia/Saigon: bắt đầu 01/11/2026 21:22:43, hoàn tất 23:17:42 cùng ngày; khoảng thời gian lịch 1 giờ 54 phút 59 giây.

Tổng thời gian thực thi ghi trong 96 checkpoint thành công là 6.873,77 giây (1 giờ 54 phút 33,77 giây). Nguồn là nhật ký Ralph và checkpoint. Khoảng thời gian lịch ở trên tính từ lúc bắt đầu đến khi hoàn tất thí nghiệm.

Nhật ký chưa tách riêng thời gian gián đoạn, chạy lại, kiểm tra và vẽ. Phần chênh lệch giữa hai số thời gian còn bao gồm ghi kết quả và chuyển cấu hình.

## Đối chiếu trực tiếp với đường trong bài báo

Nét liền là kết quả mô phỏng local; nét đứt là đường trích từ đúng PDF bài báo. Cùng màu biểu diễn cùng chính sách. Với hình có nhiều nhánh, dấu tròn và dấu chéo phân biệt các biến thể thí nghiệm.

Thời gian chờ — trung bình và P90

Các đường local và bài báo gần như trùng. Trong ảnh chồng, nhánh từng được notebook ghi 50% được gọi đúng là mean, tức trung bình.

[Ảnh đã chèn trong tab Google Docs]

Thời gian chờ — trung bình và P99

Các đường trùng về tọa độ vector trong phép trích hiện tại; giới hạn P99 thời gian chờ của simulator vẫn được giữ.

[Ảnh đã chèn trong tab Google Docs]

JCT — trung bình và P90

Các đường trùng về tọa độ vector trong phép trích hiện tại.

[Ảnh đã chèn trong tab Google Docs]

JCT — trung bình và P99

Các đường trùng về tọa độ vector trong phép trích hiện tại.

[Ảnh đã chèn trong tab Google Docs]

Tọa độ của cả hai nguồn và bảng khoảng cách đường cong được lưu trong reproduction/report/overlays/. Khoảng cách được đo sau khi chia mỗi trục cho độ rộng hoặc chiều cao khung hiển thị; kết quả đánh giá mức trùng hình học của đường biểu diễn. Việc đối chiếu cùng một cấu hình vẫn cần nhãn tham số hoặc log gốc của tác giả.

Thời gian dựng ảnh chồng và tính khoảng cách đường cong: 2026-11-03 22:31:16 đến 2026-11-03 22:31:17 (UTC+07:00), tổng 1,870 giây cho 4 ảnh. Số đo này gồm đọc/hiệu chuẩn tọa độ, đối chiếu và xuất ảnh; thời gian mô phỏng, kiểm tra bố cục và cập nhật Docs được tính riêng.

