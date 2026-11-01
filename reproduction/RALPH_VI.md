# Vòng lặp Ralph cho các hình còn lại

Chạy từ repo: `python reproduction/ralph_figures.py`.
Kiểm tra grid: `python reproduction/ralph_figures.py --dry-run`.
Kiểm tra một cấu hình nhỏ: `python reproduction/ralph_figures.py --smoke`.

Vòng lặp chạy Figure 10, 11, 12, 13, data gravity, burstiness và queue/binpacking theo script gốc. Script upstream gọi burstiness là fig14 và queue/binpacking là fig15; thứ tự tab Docs có thể khác. Figure 9 chạy riêng bằng `fig09/run_fig9.py`.

Checkpoint, log và manifest nằm trong `reproduction_results/ralph/`; thư mục này bị Git bỏ qua. Mỗi cấu hình lưu kết quả simulator nén và summary JSON trước khi chạy tiếp. Khi chạy lại, kiểm tra manifest và bỏ qua cấu hình hoàn tất. Không chạy hai controller cùng thư mục. Nếu controller dừng đột ngột, kiểm tra PID trong lock.json trước khi xử lý lock cũ.

Sửa lỗi gõ `contant-0.25` trong fig10 thành `constant-0.25`, bỏ các cấu hình trùng hoàn toàn và ghi lại trong manifest. Không chỉnh simulator hoặc tham số để ép khớp ảnh. Tối đa ba lần thử mỗi cấu hình; khi vẫn lỗi hoặc dung lượng trống dưới 3 GiB, dừng và giữ checkpoint.

`diagnostic_local.png` chỉ là hình kiểm tra số liệu đang chạy, chưa phải bố cục của bài báo. Hoàn tất simulator không đồng nghĩa hoàn tất kiểm chứng: cần dựng hình theo notebook đúng số hình, kiểm tra đầy đủ cấu hình/metric và đối chiếu với bài báo rồi mới cập nhật kết luận báo cáo. Ảnh PDF upstream không được gọi là kết quả mô phỏng mới.

Figure 11: `python reproduction/render_fig11.py --audit-only` kiểm tra snapshot checkpoint đã hoàn tất mà không vẽ hình dở dang. Khi đủ 224 cấu hình, chạy `python reproduction/render_fig11.py` để kiểm tra lại hash, cấu hình và JCT từng job, rồi chạy cells 3–4 notebook tác giả. Output báo cáo ở `reproduction/report/fig11_local/`. Hình này dùng trace Philly thực, không phải 300.000 job synthetic; số job cần lấy từ output.

Figure 13: kiểm tra phần đã hoàn tất bằng `python reproduction/render_fig13.py --dataset philly --audit-only` (hoặc `helios`). Khi đủ 53 cấu hình Philly / 56 Helios, bỏ `--audit-only` để dựng bằng đúng cell notebook cho từng trace. Chưa kiểm thử nhánh vẽ cuối khi sweep còn thiếu. Snapshot 27 cấu hình Philly đã kiểm tra hash, cấu hình, 300.000 job/cấu hình và tính lại JCT với sai lệch tối đa 1,563 × 10⁻¹³ giờ; chưa phải kết quả Figure 13 đầy đủ.
