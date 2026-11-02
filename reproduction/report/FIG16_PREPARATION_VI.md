# Hình 16 — Chuẩn bị kiểm tra và dựng hình

Nguồn cấu hình: `simulator_scripts/fig15.sh`; notebook `skyburst/notebooks/fig15_ablate_queue_binpack.ipynb`. Hình báo cáo là Hình 16, cần tiếp tục đối chiếu caption PDF khi dựng ảnh cuối.

Hai sweep chờ sau burstiness:

- `sched_alg_pareto`: 51 cấu hình = 3 thuật toán FIFO/SJF/EDF × 17 waiting factor.
- `binpack_pareto`: 34 cấu hình = 2 thuật toán first-fit/best-fit × 17 waiting factor.

Workload: philly_gen, 300.000 job, arrival rate 32, cluster 64 node, seed 1337, loop 1 theo script. Cấu hình đầy đủ cuối cùng phải đối chiếu manifest sau filter.

Lệnh cho từng panel:

```powershell
python reproduction/render_fig16.py --panel scheduling --audit-only
python reproduction/render_fig16.py --panel binpacking --audit-only
# Chỉ dựng hình khi đủ checkpoint:
python reproduction/render_fig16.py --panel scheduling
python reproduction/render_fig16.py --panel binpacking
```

Renderer kiểm tra source/trace hash, simulator_spec, số job, scalar hữu hạn và JCT tính lại từ mảng từng job trước khi chạy nguyên cells 3–4 hoặc 7–8 của notebook. Đầu ra gọn gồm metrics.csv, audit.csv, checks.json và PNG/PDF của từng panel. Snapshot thiếu cấu hình không được xuất thành hình kết quả đầy đủ.

Notebook scheduling chuẩn hóa cloud cost bằng giá trị lớn nhất trong tập dữ liệu vẽ, dù nhãn trục ghi %. Khi diễn giải phải phân biệt tỷ lệ 0–1 và phần trăm. Baseline filter có waiting_factor 0; không tự coi mọi đường cong là các lần chạy No-Wait riêng. Marker nhấn mạnh một waiting factor theo notebook, không phải dữ liệu tham chiếu từ PDF.

Trạng thái: script đã qua kiểm tra cú pháp; chưa chạy kiểm tra trên checkpoint hoặc dựng ảnh vì hai sweep chưa tới lượt. Chưa cập nhật tab Docs bằng kết quả Hình 16. Sau khi đủ dữ liệu cần kiểm tra notebook runtime, metric, ảnh, caption PDF, thời gian chạy và đồng bộ Docs/GitHub.
