# Rà soát Hình 11–16

Đề xuất 116 sửa đổi đoạn văn, chia theo tab: 26 / 23 / 20 / 15 / 19 / 13. Mỗi chuỗi `old` đã được xác nhận khớp duy nhất với một đoạn trong `paragraphs_N.json`, kể cả tiêu đề bảng Hình 12. Các sửa đổi chỉ thay chữ, giữ nguyên ảnh và bảng gốc.

## Mâu thuẫn đã xử lý

- Hình 11 có phần kết quả 224/224 nhưng bên dưới còn hướng dẫn cũ và nhật ký 25/10 ghi chưa chạy, trace không đạt hash. Đã đề xuất xóa các đoạn cũ kể từ “HƯỚNG DẪN TÁI LẬP HÌNH 11” đến cuối. Nguồn script/notebook hiện hành đã được giữ trong phần kết quả mới.
- Hình 16 còn ghi ảnh chưa chèn dù tab hiện chứa sơ đồ và hai ảnh kết quả. Đã sửa thành ảnh đã chèn qua API, giữ rõ bố cục Docs chưa được kiểm tra trực quan.
- Diễn giải nhãn trục `$` và `%` được viết trực tiếp theo giá trị chuẩn hóa thực dùng, không để người đọc hiểu là USD hay phần trăm tuyệt đối.

## Các giới hạn được giữ

- Hình 12: nét mang nhãn “50%” thực tế là trung bình; P99 chờ bị giới hạn 24 giờ; phân vị dùng nearest và giữ biên warmup gốc. Bảng 64 node giữ toàn bộ số đo; chỉ dịch tên cột và viết đủ tên chính sách.
- Hình 14: độ trễ 0,25 giờ là giả định; khi kiểm tra phải cộng cho TIMEOUT-CLOUD do mảng runtime lưu trước DG.
- Hình 15: CV tăng không làm JCT giảm tại mọi tốc độ đến; giữ ví dụ phản chứng tại λ = 32 và số JCT cực đại theo CV.
- Hình 16: hai nhóm thuật toán đã đủ cấu hình; chưa đối chiếu trực tiếp với PDF bài báo trong lượt đã báo cáo.
- Mọi sai lệch tính lại JCT được diễn giải là nhất quán nội bộ, còn đối chiếu số từng điểm với bài báo vẫn để chờ xác minh khi chưa có.
- Toàn bộ mốc thời gian và tổng seconds giữ đúng số cũ, phân biệt tổng thời gian checkpoint với thời gian lịch. Các thành phần chưa đo vẫn được ghi rõ.

## Đề nghị bố cục cho parent

Hình 11 và 12 hiện bắt đầu bằng khối thời gian chạy rồi mới đến tiêu đề chính, trong khi các hình sau đặt thời gian ở cuối. Parent nên chuyển các đoạn runtime lên mục riêng gần cuối hoặc tối thiểu thống nhất tiêu đề/bố cục. Không di chuyển ảnh bằng các sửa đổi văn bản này.

Một số đoạn đầu Hình 11/12 bị đặt HEADING_1 dù là nội dung thường (caption, mốc chạy, tổng seconds). Parent nên đổi chúng về NORMAL_TEXT và giữ HEADING_2 chỉ cho tiêu đề mục. Giữ đúng tên riêng policy và các lệnh file để người đọc đối chiếu mã.

Lệnh renderer được giữ dạng python như nguồn. Nếu parent đồng bộ toàn bộ báo cáo theo môi trường .venv ở tab 02, có thể thay tiền tố lệnh thành `.\\.venv\\Scripts\\python.exe` xuyên suốt.
