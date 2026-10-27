# Tái lập Figure 7 và Figure 8

Các adapter ở đây chạy **simulator gốc trong `skyburst/`**. Không sửa thuật toán để ép kết quả khớp hình. Bộ tham số xuất phát từ `simulator_scripts/fig7.sh`, `fig8.sh` và bộ lọc của tác giả; baseline upstream là commit `39a380a451619dd99bb03bbab14b8012f3f2bd4b`.

**Ảnh bằng chứng, kết quả và giới hạn nằm trong [báo cáo](report/REPORT_VI.md).** Code không chứa trace, pickle kết quả dung lượng lớn hoặc đường dẫn riêng của máy đã chạy thí nghiệm.

## Cài đặt

Từ thư mục gốc repo, với Python 3.9+ và Git:

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r reproduction/requirements.txt
```

Chuẩn bị trace từ các nguồn tác giả chỉ ra trong [README gốc](../README.md):

- Helios Venus: thư mục có `cluster_log.csv`.
- Philly: thư mục có `cluster_job_log`.

Đường dẫn trong các lệnh dưới đây là ví dụ; thay bằng nơi lưu trace của bạn. Không tải raw trace hoặc checkpoint `.pkl` lên GitHub. Chỉ đọc pickle do chính pipeline của bạn tạo ra.

## Figure 7

```bash
python reproduction/fig07/run_helios.py --dry-run
python reproduction/fig07/run_philly.py --dry-run
python reproduction/fig07/run_helios.py --trace-dir /path/to/Venus --workers 2 --out reproduction_results/fig07_helios
python reproduction/fig07/run_philly.py --trace-dir /path/to/trace-data --workers 2 --out reproduction_results/fig07_philly
```

Mặc định chạy raw trace đầy đủ, seed 1994, warmup 5.000 job mỗi đầu và đúng 32 kích thước cluster trong script phát hành, tạo 160 cấu hình mỗi trace. Giữ cả việc danh sách node gốc không có 128. `--nodes 64` chỉ chạy một kích thước; `--resume` dùng lại checkpoint khi trace, cấu hình và hash source khớp manifest.

Kiểm tra pipeline nhanh; **không coi lượt này là kết quả tái lập bài báo**:

```bash
python reproduction/fig07/run_helios.py --trace-dir /path/to/Venus --nodes 64 --limit 2000 --warmup 100 --workers 1 --out reproduction_results/smoke_fig07
```

Đầu ra: `manifest.json`, `summary.csv`, `checks.json`, checkpoint/log từng cấu hình và hình PNG/PDF/SVG. Phép đổi chi phí sang USD và chuẩn hóa load lấy từ notebook tác giả; không phải bảng giá cloud hiện tại. Figure 7 Helios đã có bằng chứng full; Figure 7 Philly mới được kiểm tra pipeline, xem phạm vi chính xác trong báo cáo.

## Figure 8

```bash
python reproduction/fig08/run_fig8.py --dataset helios --dry-run
python reproduction/fig08/run_fig8.py --dataset philly --dry-run
python reproduction/fig08/run_fig8.py --dataset helios --trace-dir /path/to/Venus
python reproduction/fig08/run_fig8.py --dataset philly --trace-dir /path/to/trace-data
```

Mỗi trace sinh 300.000 job, seed 1337, cv_factor=1; FIFO, first-fit, 64 node × 8 GPU, 48 CPU/node. Arrival rate: Helios 36 và Philly 32 job/giờ. Giữ warmup 5.000 job mỗi đầu theo code gốc. Bộ lọc giữ 73 cấu hình Helios và 80 Philly sau khi sửa lỗi gõ tên policy trong shell script. Mỗi cấu hình ghi checkpoint nguyên tử; chạy lại lệnh sẽ kiểm tra manifest và tiếp tục phần còn thiếu.

Kết quả mặc định nằm ở `reproduction/fig08/results/` và được Git bỏ qua. Có thể dùng `--out /path/to/results` hoặc biến môi trường `STARBURST_FIG8_RESULTS` để đổi nơi lưu. Các script kiểm tra/vẽ đọc cùng biến môi trường này; `--out` của runner tự truyền nó cho các tiến trình vẽ con. Nếu dùng đường dẫn mặc định thì không cần đặt biến.

Kiểm tra pipeline có cửa sổ đo hợp lệ:

```bash
python reproduction/fig08/run_fig8.py --dataset helios --trace-dir /path/to/Venus --total-jobs 20000 --max-configs 1 --out reproduction_results/smoke_fig08
```

Không dùng 10.000 job với warmup 5.000 mỗi đầu. Pipeline từ chối trường hợp này. Lượt 20.000 job chỉ là kiểm tra pipeline; script vẽ full dùng các checkpoint 300.000 job.

## Kiểm chứng trực tiếp với Figure 8 trong bài báo

Sau khi có các checkpoint local và PDF bài báo:

```bash
python reproduction/fig08/plot_fig8.py
python reproduction/fig08/extract_reference_curves.py
python reproduction/fig08/verify_paper_figure.py --paper /path/to/atc24-luo.pdf
python reproduction/fig08/audit_raw_results.py
python reproduction/fig08/compare_fig8.py
```

Các bước trên kiểm tra PDF figure được Git theo dõi, trích 8 đường từ Figure 8 của bài báo, xác nhận hệ trục, tính lại JCT từ mảng job, rồi tạo `figure8_overlay.png` và `figure8_point_comparison.csv`. Nét liền/chấm là mô phỏng mới; nét đứt là đường vector từ bài báo. PDF figure riêng trong repo và bài báo khác nhau ở đường Helios No-TE, nên bản so sánh ưu tiên dữ liệu trích trực tiếp từ bài báo.

`matches_reference_vertex_to_1e_minus_7` là kiểm tra trùng tọa độ, **không phải** chứng minh cùng waiting factor hoặc một tiêu chuẩn thống kê. PDF không có nhãn tham số từng đỉnh hay chi phí tuyệt đối. Mọi điểm ngoài khung trục vẫn giữ trong CSV. Các delta tới hình chiếu trên đường cong không phải sai số giữa hai cấu hình được ghép cặp.

Có thể kiểm tra riêng factor 0,25 ghi trong notebook bằng `run_notebook_factor_check.py --trace-dir /path/to/Venus`. Đây là lượt phụ, không thay thế factor 0,2 trong script full và không tính vào 153 cấu hình.

Các notebook trong `fig07/` và `fig08/` là giao diện cho những lệnh này. Trên Colab cần clone repo, cài dependencies và gắn trace trước khi chạy mô phỏng. Không nhúng ảnh tác giả rồi coi đó là kết quả simulator mới.
