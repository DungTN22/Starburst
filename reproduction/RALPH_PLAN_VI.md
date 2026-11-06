# Kế hoạch chạy và cập nhật báo cáo Starburst

## Trạng thái kết thúc 06/11/2026

Các sweep Hình 7–16 đã hoàn tất. Hình 8 mới đủ 153/153 checkpoint và audit đạt; đã dựng ảnh, đối chiếu PDF, kiểm tra bố cục/cỡ chữ, cập nhật Docs tab 08 và bảng thời gian tab 00. Xuất PDF từ Docs và xem trang 42 xác nhận hai ảnh mới hiển thị; đây là xác minh nội dung lưu phía máy chủ, không phải quan sát badge Saved to Drive. Bản sao tab 00/08 đã đồng bộ. Các sai khác còn lại được ghi rõ trong báo cáo, không ép số liệu khớp. Không còn tiến trình Python mô phỏng/ghi kết quả Starburst khi kiểm tra cuối. GitHub phuc đã đồng bộ. Các mục bên dưới là kế hoạch và nhật ký lịch sử.


## Nhật ký trạng thái 04/11/2026 (lịch sử, đã được thay thế)

Hàng đợi Ralph Hình 10–16 đã kết thúc, Hình 7 Philly đủ160/160. Hình 7–16 đã có ảnh chồng với đường vector từ PDF bài báo trong `reproduction/report/overlays/`; riêng Hình8 vẫn dùng snapshot lịch sử98/153 cho phần đối chiếu hiện có. Các tab Docs đã có mục thời gian và ảnh chồng. Hình10b và No-TE Philly Hình13 còn sai khác được giữ rõ trong báo cáo.

Bộ chạy mới Hình8 còn thiếu: Philly65/80 khi kiểm tra07:19 ngày04/11, Helios chưa chạy. Bộ điều phối `reproduction/fig08/resume_queue.ps1` đã resume theo manifest hợp lệ và sẽ chuyển tuần tự Philly→Helios; không chạy trùng. Khi giám sát, ưu tiên `reproduction_results/fig08_full_1103/queue_status.json` và stdout/stderr được ghi trong đó; status Ralph cũ không mô tả tiến trình Hình8. Chỉ sau khi hai sweep đủ mới kiểm tra toàn bộ số liệu, thay ảnh snapshot và thời gian trong Docs/GitHub. Quy tắc hoàn tất và tắt máy bên dưới vẫn áp dụng.

## Yêu cầu tắt máy sau khi hoàn tất (02/11/2026)

Người dùng đã yêu cầu chạy xong thì tắt máy. Chỉ thực hiện khi toàn bộ kế hoạch hoàn tất, kết quả đã lưu, Docs/GitHub đã cập nhật thành công và không còn tiến trình mô phỏng hoặc ghi dữ liệu. Không tắt khi chỉ xong một sweep, khi có lỗi hay còn hình thiếu. Khi đủ điều kiện: lưu tổng kết, xóa lịch giám sát rồi gọi `shutdown.exe /s /t 0`, không dùng `/f` hoặc timeout dương (Windows ngầm ép đóng khi timeout dương). Nếu ứng dụng chưa lưu chặn tắt máy, không ép đóng. Không lên lịch tắt theo thời gian ước lượng.

Cập nhật 01/11/2026. Thư mục làm việc: C:\Starburst; nhánh công bố: phuc.

## Mục tiêu hoàn thành

Yêu cầu bổ sung 02/11/2026: mỗi tab hình trong Docs phải có mục **Thời gian chạy**, cập nhật hồi tố cả các hình đã hoàn tất. Ghi thời điểm bắt đầu/kết thúc theo Asia/Saigon khi có log, số cấu hình hoàn tất/tổng, tổng seconds của cấu hình thành công, thời gian kiểm tra/vẽ nếu có đo. Tách thời gian lịch với thời gian thực thi, gián đoạn và retry. Không gọi tổng thời lượng cấu hình song song là elapsed thực. Thiếu log thì ghi chưa có số liệu, không ước lượng thành kết quả đo. Đây là điều kiện hoàn tất tài liệu trước khi tắt máy.

Mỗi hình cần đủ cấu hình local, kiểm tra dữ liệu và cấu hình, dựng bằng đúng notebook, đối chiếu bài báo, rồi có ảnh và phần giải thích dễ trình bày trong đúng tab Google Docs. Chạy xong simulator chỉ hoàn thành một bước.

## Thứ tự thực hiện

| Bước | Công việc | Điều kiện và đầu ra |
|---|---|---|
| 1 | Giữ Ralph hiện tại chạy Figure 11 | Không khởi chạy controller trùng. Đủ 224 cấu hình thì chạy `python reproduction/render_fig11.py`; kiểm tra JCT, hash và ảnh. |
| 2 | Tiếp hàng đợi đang có: Figure 12, 13, data gravity, burstiness, queue/binpacking | Giữ grid/filter trong script, dựng từng hình ngay sau khi sweep tương ứng đủ; chưa có renderer thì tạo từ notebook đúng số hình. |
| 3 | Bổ sung Figure 7 Philly và Figure 8 | Kiểm tra manifest/checkpoint cũ trước; không bỏ qua hash mismatch hoặc tự bổ sung bằng chứng nguồn còn thiếu. Figure 7 Philly dùng trace thực, Figure 8 dùng workload synthetic. Không ghi đè output cũ khi nguồn không tương thích. |
| 4 | Hoàn thiện đối chiếu và Google Docs cho mọi hình | Cập nhật cả hình đã xong trước đó (9, 10). Có ảnh local, cách đọc, tham số, kết quả và giới hạn. Lưu riêng ngày snapshot và trạng thái kiểm chứng. |
| 5 | Tổng kiểm tra và kết thúc | Mọi hình đủ cấu hình, ảnh và báo cáo khớp output; những sai khác được giải thích hoặc ghi rõ chưa giải quyết. Chỉ tắt lịch khi không còn việc bắt buộc. |

Ralph đang chạy dùng hàng đợi đã nạp trong bộ nhớ. Kế hoạch này hướng dẫn phiên giám sát; không làm thay đổi thứ tự của tiến trình đang hoạt động. Các bước bổ sung 7/8 cần được khởi chạy có kiểm soát sau khi kiểm tra tiến trình và tài nguyên.

## Quy trình bắt buộc sau mỗi sweep

1. Kiểm tra đủ cấu hình, không trùng, trace/source hash, số job, seed, warmup và metric hữu hạn.
2. Tính lại metric từ mảng output khi có dữ liệu; công bố rõ trường hợp chỉ còn scalar (Figure 9).
3. Dùng đúng notebook và công thức chuẩn hóa. Không dùng diagnostic làm hình bài báo. Kiểm tra nhãn tỷ lệ 0–1 dù notebook ghi % hoặc $.
4. Đối chiếu đúng hình trong PDF bài báo. Phân biệt so xu hướng, so tọa độ trích PDF và so cùng cấu hình; không gọi những mức này tương đương.
5. Lưu ảnh, metrics CSV, checks và nhận xét vào báo cáo repo. Commit/push chọn file trên phuc; không đẩy trace, pickle hoặc checkpoint lớn.
6. Cập nhật Google Docs: mục tiêu → khái niệm/cách đọc → dữ liệu và tham số → cách chạy → kết quả → bằng chứng đánh giá → giới hạn. Chèn ảnh local trực tiếp; với OO/No-OO, nét liền/đứt đều có thể là local, phải ghi đúng ý nghĩa.
7. Xác nhận Docs đã lưu và ảnh hiển thị. Nếu kết nối lỗi, lưu bản dự phòng local, ghi rõ chưa đồng bộ; lần giám sát sau xử lý tiếp.

## Nguồn trạng thái và tài liệu

- Tiến trình: `reproduction_results/ralph/status.json`, `journal.jsonl`, log stdout/stderr và PID thực tế.
- Figure 9: `reproduction/report/fig09_local/`; Figure 10: `reproduction/report/fig10_local/`; Figure 11: `reproduction/report/fig11_local/`.
- Báo cáo repo: `reproduction/report/REPORT_VI.md`.
- Google Docs: https://docs.google.com/document/d/1rjhOPMoRO0BcVyg7dYwuV8q6wrOW15Fqd60DylP-9yA/edit
- Tab 00 là kế hoạch; các tab 07–16 chứa báo cáo hình. Số tab có thể khác số hình upstream: xác minh caption, script và notebook trước khi ghi.

Nếu dừng: đọc lỗi, sửa dựa trên bằng chứng, xác nhận PID/lock, rồi resume manifest hợp lệ. Không khởi chạy lại cấu hình đã hoàn tất. Giữ thông báo theo yêu cầu người dùng: chỉ thông báo khi có hoàn tất, lỗi hoặc cần can thiệp.

## Nhật ký 05/11/2026 — đóng sweep Hình 8 (lịch sử)
Philly 80/80 và Helios 73/73 đã hoàn tất, audit đủ 153 checkpoint đạt. Bộ mới và ảnh chồng ở reproduction/report/fig08_fresh và overlays/fig08_*_fresh, đã push phuc. Tab 08 Docs đã thay snapshot bằng hai ảnh mới; tab 00 đã cập nhật thời lượng Philly 12 giờ 56 phút và Helios 4 giờ 28 phút qua API và đọc lại xác nhận. Chưa xác minh trực quan ảnh mới và trạng thái Saved to Drive vì browser iab hiện không khả dụng. Cần rà soát nội dung cũ còn nhắc snapshot trước khi chốt báo cáo. Chưa đủ điều kiện tắt máy.

