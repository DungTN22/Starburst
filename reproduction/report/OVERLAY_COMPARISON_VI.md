# Đối chiếu đường bài báo và mô phỏng — Hình 7–16

Đã tạo 18 ảnh chồng, gồm 28 panel. Nét liền là kết quả local; nét đứt là đường vector trích trực tiếp từ PDF bài báo. Các panel được xác nhận theo caption, hệ trục được hiệu chuẩn bằng nhãn tick và grid. PDF có SHA-256 `12cfc750c192201ac604302e6c899b746e5f5957ba1b0933946ae634ae06dbc9`.

## Kết quả chính

- Hình 7 cả Helios và Philly, Hình 9, 11, 12, 14, 15 và 16: đường biểu diễn gần như trùng trong phép đối chiếu này; khoảng cách chuẩn hóa hình học hai chiều không quá khoảng 9,1e-9. Hình 13 Helios cũng ở mức này.
- Hình 7: biểu đồ tiết kiệm đầu tiên phải chuẩn hóa về 0–1 khi so với bài báo. Ảnh local trước đó hiển thị giá trị USD quy đổi theo notebook. Việc đổi thang hiển thị không thay kết quả simulator.
- Hình 8 dùng snapshot ngày 27/10: 58/73 Helios và 40/80 Philly. Các điểm Philly đã có rất sát đường, nhưng chiều so từ đường bài báo về đường local còn chênh do thiếu điểm. Helios còn một số điểm khác. Không dùng snapshot này để công bố bộ chạy lại mới đã hoàn tất.
- Hình 10a: phần lớn đường sát, Constant-Wait còn một đoạn khác nhỏ (18 đỉnh local, 17 đỉnh bài báo).
- Hình 10b: còn khác chi phí rõ. Mẫu số local 257219,459722 làm mốc chi phí 232810,866944 có tọa độ 0,905106 thay vì 1 như bài báo. Điểm chi phí local lớn nhất là Star-Wait factor0,2, loop0. Đây là nguyên nhân của thành phần co tỷ lệ dọc; nguyên nhân khác biệt chi phí tại cấu hình đó chưa được xác định.
- Hình 13 Philly: Constant-Wait và Starburst sát; No-TE khác chi phí ở một số đỉnh dù JCT rất sát. Chênh tọa độ y lớn nhất khi xếp hai dãy theo cùng thứ tự vẽ là khoảng0,106746. Đây chưa phải phép ghép cặp cấu hình theo log gốc.

## Bảng khoảng cách hình học

Mỗi trục được chia cho độ rộng/chiều cao khung hiển thị. Bảng dưới dùng giá trị lớn nhất của hai chiều đỉnh→đường. Giá trị không phải phần trăm sai số chi phí hoặc ngưỡng kiểm định thống kê.

| Nhóm | Khoảng cách hai chiều lớn nhất | Thời gian dựng/đối chiếu (giây) |
|---|---:|---:|
| fig07_helios | 5.2038e-9 | 1.047 |
| fig07_philly | 4.7386e-9 | 0.819 |
| fig08_helios_snapshot | 1.1635e-2 | 0.392 |
| fig08_philly_snapshot | 1.0144e-2 | 0.354 |
| fig09_waiting_policies | 7.4169e-9 | 0.541 |
| fig10_oo | 8.6268e-2 | 0.367 |
| fig10_waiting_policies | 2.9765e-3 | 0.467 |
| fig11_oo | 7.9336e-9 | 0.591 |
| fig12_jct_p90 | 0.0000e+0 | 0.480 |
| fig12_jct_p99 | 0.0000e+0 | 0.459 |
| fig12_wait_p90 | 6.7293e-9 | 0.462 |
| fig12_wait_p99 | 0.0000e+0 | 0.468 |
| fig13_helios | 4.8792e-9 | 0.379 |
| fig13_philly | 4.3048e-2 | 0.416 |
| fig14_data_gravity | 5.6409e-9 | 0.694 |
| fig15_burstiness | 9.0999e-9 | 0.667 |
| fig16_binpacking | 5.9309e-9 | 0.385 |
| fig16_scheduling | 4.7220e-9 | 0.392 |

## Ảnh và nhận xét từng phần

### Hình 7 — Helios

Bốn biểu đồ chồng gần như trùng với đường trong bài báo. Biểu đồ tiết kiệm đầu tiên được chia cho mức tiết kiệm lớn nhất của toàn bộ sweep để dùng cùng thang 0–1 của bài báo; các số liệu chi phí gốc được giữ nguyên.

![Ảnh chồng](overlays/fig07_helios/overlay.png)

### Hình 7 — Philly

Bốn biểu đồ cũng chồng gần như trùng. Sai khác khoảng thời gian trace đã nêu ở trên vẫn là điểm cần làm rõ về nguồn dữ liệu; hình đối chiếu sử dụng cách tính tải bằng hằng số notebook.

![Ảnh chồng](overlays/fig07_philly/overlay.png)

### Hình 8 — Helios — bộ kết quả ngày 27/10/2026

Ảnh dùng 58/73 cấu hình Helios của bộ kết quả lịch sử. Một số điểm No-TE và Constant-Wait + No-SJ khác đường bài báo. Đây là bộ đã đối chiếu trước đây, tách biệt với bộ chạy mới đang tiếp tục.

![Ảnh chồng](overlays/fig08_helios_snapshot/overlay.png)

### Hình 8 — Philly — bộ kết quả ngày 27/10/2026

Ảnh dùng 40/80 cấu hình Philly của bộ lịch sử. Những điểm đã có nằm rất sát đường bài báo; đoạn nối còn thưa do thiếu cấu hình. Hai ảnh Hình 8 cộng lại có 98/153 cấu hình, chưa thể hiện kết quả full của bộ chạy mới.

![Ảnh chồng](overlays/fig08_philly_snapshot/overlay.png)

### Hình 9 — Hai biểu đồ Hình 9

Các đường tiết kiệm và JCT gần như trùng với đường của bài báo. Nhận xét trước đây về mức tăng 4,89% và con số khoảng 6% trong phần văn bản không thể dùng để kết luận đường vẽ Hình 9 bị lệch.

![Ảnh chồng](overlays/fig09_waiting_policies/overlay.png)

### Hình 10 — Hình 10a — các chính sách chờ

Phần lớn đường chồng sát. Constant-Wait còn một đoạn khác nhỏ; số đỉnh được giữ trong đường local là 18, còn đường bài báo là 17. Chưa có nhãn tham số tại từng đỉnh PDF để xác định trực tiếp cấu hình gây khác biệt.

![Ảnh chồng](overlays/fig10_waiting_policies/overlay.png)

### Hình 10 — Hình 10b — có và không có OO

Các đường còn lệch rõ về chi phí. Mẫu số chuẩn hóa local là 257219,459722, trong khi cấu hình mốc có chi phí 232810,866944 nên được vẽ ở 0,905106 thay vì 1 như bài báo. Giá trị lớn nhất local thuộc Star-Wait, factor 0,2, không OO. Cần kiểm tra nguyên nhân chênh chi phí ở cấu hình này; ảnh giữ kết quả gốc để thấy sai khác.

![Ảnh chồng](overlays/fig10_oo/overlay.png)

### Hình 11 — Hai biểu đồ Hình 11

Đường local gần như trùng với đường bài báo ở cả tiết kiệm chi phí và JCT, gồm các nhánh có/không OO.

![Ảnh chồng](overlays/fig11_oo/overlay.png)

### Hình 12 — Thời gian chờ — trung bình và P90

Các đường local và bài báo gần như trùng. Trong ảnh chồng, nhánh từng được notebook ghi 50% được gọi đúng là mean, tức trung bình.

![Ảnh chồng](overlays/fig12_wait_p90/overlay.png)

### Hình 12 — Thời gian chờ — trung bình và P99

Các đường trùng về tọa độ vector trong phép trích hiện tại; giới hạn P99 thời gian chờ của simulator vẫn được giữ.

![Ảnh chồng](overlays/fig12_wait_p99/overlay.png)

### Hình 12 — JCT — trung bình và P90

Các đường trùng về tọa độ vector trong phép trích hiện tại.

![Ảnh chồng](overlays/fig12_jct_p90/overlay.png)

### Hình 12 — JCT — trung bình và P99

Các đường trùng về tọa độ vector trong phép trích hiện tại.

![Ảnh chồng](overlays/fig12_jct_p99/overlay.png)

### Hình 13 — Ngân sách chờ — Helios

Ba đường chồng gần như trùng với bài báo.

![Ảnh chồng](overlays/fig13_helios/overlay.png)

### Hình 13 — Ngân sách chờ — Philly

Constant-Wait và Starburst chồng gần như trùng. Đường Starburst No-TE có chênh lệch chi phí rõ ở một số điểm dù tọa độ JCT rất sát. Trong hai dãy có cùng số đỉnh và cùng thứ tự vẽ, chênh tọa độ chi phí lớn nhất khoảng 0,106746 trên thang 0–1. Đây là đối chiếu hình học, chưa xác nhận cặp cấu hình từ log gốc.

![Ảnh chồng](overlays/fig13_philly/overlay.png)

### Hình 14 — Hai biểu đồ ảnh hưởng độ trễ dữ liệu

Các đường chồng gần như trùng với bài báo, gồm cả trường hợp có và không có độ trễ dữ liệu.

![Ảnh chồng](overlays/fig14_data_gravity/overlay.png)

### Hình 15 — Hai biểu đồ mức độ dồn công việc

Các đường theo CV và đường No-Wait chồng gần như trùng với bài báo.

![Ảnh chồng](overlays/fig15_burstiness/overlay.png)

### Hình 16 — Thuật toán hàng đợi

Các đường FCFS, SJF và EDF chồng gần như trùng với bài báo.

![Ảnh chồng](overlays/fig16_scheduling/overlay.png)

### Hình 16 — Thuật toán cấp tài nguyên

Các đường first-fit và best-fit chồng gần như trùng với bài báo.

![Ảnh chồng](overlays/fig16_binpacking/overlay.png)

## Phạm vi kiểm tra

Đối chiếu hình học sử dụng tọa độ vector đường vẽ, không thay thế log gốc có nhãn cấu hình. Các đỉnh ngoài khung được giữ nguyên trong CSV; chỉ cắt đường theo giới hạn trục khi hiển thị. Các đường local Hình9–16 được đọc từ PDF do renderer local đã kiểm tra tạo ra, không lấy từ PDF tác giả. Hình7 đọc summary CSV, Hình8 đọc CSV đối chiếu lịch sử. Không chỉnh tham số hoặc fit đường để ép khớp.

18/18 PDF đạt kiểm tra va chạm chữ/đường và cỡ chữ; các panel nhiều biểu đồ đạt kiểm tra căn chỉnh. Đã kiểm tra trực quan từng nhóm ảnh và chèn đủ18 ảnh vào các tab7–16 trong Google Docs, cùng nhận xét và thời gian đối chiếu/vẽ. Thời gian ghi trong bảng chưa bao gồm mô phỏng, trích form PDF ban đầu, QA và cập nhật Docs.

Cách chạy lại: [paper_overlay/README.md](../paper_overlay/README.md). Nguồn bài báo: [USENIX](https://www.usenix.org/system/files/atc24-luo.pdf).

