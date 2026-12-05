# Hướng dẫn cài đặt và chạy toàn bộ thực nghiệm Starburst

Tài liệu này hướng dẫn từng bước cách thiết lập môi trường, chạy bộ kiểm thử xác minh (`23/23`), huấn luyện mô hình dự báo nhân quả, chạy lại các thí nghiệm chính cùng **10 mô-đun mở rộng (A–J)**, vẽ **28 biểu đồ khổ A4 (300 DPI)** và biên dịch báo cáo **PDF (XeLaTeX)** và **Word (`.docx`)**.

---

## 1. Yêu cầu môi trường

- **Python**: phiên bản `3.9` trở lên (khuyến nghị `3.10`–`3.12`).
- **Thư viện Python**: cài đặt từ tệp `requirements.txt` tại thư mục `starburst_runtime_te/`:
  ```powershell
  cd starburst_runtime_te
  pip install -r requirements.txt
  ```
- **Tùy chọn biên dịch báo cáo PDF**: cần **TeX Live** hoặc **MiKTeX** có `xelatex` và phông chữ **Times New Roman** (có sẵn trên Windows).
- **Mở báo cáo Word (`.docx`)**: Microsoft Word (hoặc LibreOffice Writer).

---

## 2. Thiết lập đường dẫn dữ liệu

Tất cả đường dẫn dữ liệu được quản lý tập trung tại [`src/core/paths.py`](../src/core/paths.py).

| Biến môi trường | Ý nghĩa | Mặc định nếu không đặt |
|---|---|---|
| `STARBURST_REPO` | Thư mục chứa mã nguồn Starburst gốc (`skyburst/`, `simulator_scripts/`, dữ liệu Helios Venus) | Tự nhận thư mục cha nếu `starburst_runtime_te/` nằm trong repo Starburst; ngược lại fallback `C:\Starburst` |
| `PHILLY_LOG_PATH` | Đường dẫn tới tệp `cluster_job_log` của bộ dữ liệu Microsoft Philly (chỉ cần cho Philly, C4, C5, H, I, J) | Tự tìm các đường dẫn chuẩn hoặc đọc đặc trưng đã trích sẵn |

### Thiết lập trên Windows (PowerShell)
```powershell
$env:STARBURST_REPO = "C:\Starburst"
$env:PHILLY_LOG_PATH = "D:\datasets\philly-traces\trace-data\cluster_job_log"
```

### Thiết lập trên Linux / macOS (Bash)
```bash
export STARBURST_REPO="$HOME/Starburst"
export PHILLY_LOG_PATH="$HOME/datasets/philly-traces/trace-data/cluster_job_log"
```

> **Lưu ý:** Toàn bộ mã nguồn gốc của Starburst (`skyburst/`, `starburst/`, `simulator_scripts/`, `real_scripts/`, `chakra/`) được giữ nguyên trạng 100%, không cần chỉnh sửa bất kỳ tệp nào trong đó.

---

## 3. Chạy kiểm thử tự động xác minh nhanh (`23/23`)

Trước khi chạy thí nghiệm nặng, chạy toàn bộ 4 bộ kiểm thử đơn vị để xác nhận môi trường, tính nhân quả (không rò rỉ tương lai), đối đẳng với simulator gốc và hạch toán của các mô-đun mở rộng:

```powershell
cd starburst_runtime_te
python tests/test_pipeline.py
python tests/test_deep_gaps.py
python tests/test_extended_6h.py
python tests/test_realism_extensions.py
```

Hoặc chạy gộp bằng `pytest`:
```powershell
pytest -v tests/
```

Kết quả đạt chuẩn: **23/23 kiểm thử PASS** (`7 + 3 + 6 + 7`).

---

## 4. Quy trình chạy thí nghiệm đầy đủ

Mọi lệnh dưới đây chạy từ thư mục `starburst_runtime_te/`. Các bảng kết quả tổng hợp được lưu vào `results/` (`.csv`, `.json`).

### Bước 4.1. Trích xuất đặc trưng nhân quả & huấn luyện bộ dự báo
```powershell
python src/core/train_predictors.py
```
- **Chức năng**: Chia tập Helios Venus ngặt theo thời gian (`huấn luyện / kiểm định / kiểm tra`), trích xuất đặc trưng nhân quả bằng `min-heap` theo mốc hoàn tất, huấn luyện CatBoost-Log, CatBoost-Q80, CatBoost-Tweedie và các baseline lịch sử.
- **Đầu ra chính**: các tệp dự báo và `results/protocol.json`, `results/decile_calibration.csv`.

### Bước 4.2. Thí nghiệm chính & hai khoảng trống cốt lõi (Helios + Philly)
```powershell
# Biên Pareto 64 nút & quét tải 32-112 nút trên Helios
python src/experiments/run_experiments.py
python src/experiments/run_addons.py

# Khoảng trống 1: Giải mã co biên độ đuôi & hiệu chỉnh lũy thừa (gamma)
python src/experiments/run_gap1_deep.py

# Khoảng trống 2: Cổng lọc chi phí chọn lọc & độ bền thu hồi thực tế
python src/experiments/run_gap2_deep.py

# Kiểm chứng chéo trên cụm Microsoft Philly (36 nút)
python src/experiments/run_philly_replication.py
```

### Bước 4.3. Chạy 10 mô-đun kiểm chứng mở rộng (A–J)

Bạn có thể chạy từng mô-đun độc lập tùy nhu cầu:

| Mô-đun | Lệnh chạy (từ `starburst_runtime_te/`) | Nội dung kiểm chứng | Tệp kết quả chính trong `results/` | Thời gian ước lượng |
|---|---|---|---|---|
| **A** | `python src/experiments/run_micro_profiling.py` | Đo thử 1-epoch chọn lọc qua cổng VIP (Helios & Philly) | `a_micro_profiling_summary.csv` | ~3–5 phút |
| **B** | `python src/experiments/run_adaptive_controller.py` | Bộ điều khiển trực tuyến PI bám ngân sách JCT | `b_adaptive_load_sweep.csv`, `b_adaptive_trajectory_64n_32n.csv` | ~2–4 phút |
| **C** | `python src/experiments/run_rigor_audit_pack.py` | 5 phép kiểm toán C1–C5 (5 hạt giống & dữ liệu thô lỗi/hủy) | `c_rigor_audit_summary.csv` | ~5–8 phút |
| **D** | `python src/experiments/run_cloud_vm_realism.py` | Gói máy ảo rời rạc (`1/2/4/8` GPU) & khởi động `2–5` phút | `d_cloud_vm_realism_summary.csv` | ~2–3 phút |
| **E** | `python src/experiments/run_module_e_gaps_upgrade.py` | `Two-Stage Hurdle`, đo thật NVMe/CPU & thu hồi tương quan E2 | `e1_local_microbench.json`, `e1_tail_predictor_summary.csv`, `e1_profiling_stress.csv`, `e2_correlated_and_contention.csv` | ~4–6 phút |
| **F** | `python src/experiments/run_module_f_cloud_market.py` | Hạn mức GPU đám mây, giá Spot, thu hồi Spot & phí egress | `f_cloud_market_summary.csv` | ~3–5 phút |
| **G** | `python src/experiments/run_module_g_heterogeneity.py` | Dị thể GPU/liên nút & nghẽn mạng WAN chia sẻ | `g_heterogeneity_summary.csv` | ~3–5 phút |
| **H** | `python src/experiments/run_module_h_fairness_sla.py` | Công bằng Jain, P95/P99 & SLA ưu tiên cao (`SLA-Fair`) | `h_fairness_sla_summary.csv` | ~3–5 phút |
| **I** | `python src/experiments/run_module_i_controller_drift_faults.py` | `Guardrail PI` (`s > 1.4`), cập nhật trượt Q1–Q4 & lỗi nút | `i1_guardrail_pi_summary.csv`, `i2_drift_retraining_summary.csv`, `i3_infra_faults_summary.csv` | ~5–8 phút |
| **J** | `python -u src/experiments/run_module_j_pull_migration.py` | `Pull-on-Free Migration` (100% nhân quả, Helios & Philly) | `j_pull_migration_full.csv`, `j_pull_migration_summary.csv` | ~10–12 phút |

> **Mẹo:** Mô-đun J tự động tận dụng đa nhân CPU (`ProcessPoolExecutor`, tối đa 8 worker). Nên truyền cờ `-u` để xem tiến trình in ra ngay lập tức.

---

## 5. Vẽ lại toàn bộ 28 biểu đồ khổ A4 (300 DPI)

Sau khi có đầy đủ các tệp kết quả trong `results/`, chạy một lệnh duy nhất để xuất lại toàn bộ **28 hình minh họa tiếng Việt** (gồm sơ đồ khái niệm Chương 1 & 3, ảnh chồng nét tái lập Hình 7–16 Chương 2, và 17 đồ thị thực nghiệm Hình 4.1–4.17 Chương 4):

```powershell
cd starburst_runtime_te
python src/visualization/replot_report_a4.py
```

- **Đầu ra**: `deliverables/assets_a4/` (28 tệp `.png`, 300 DPI).

---

## 6. Biên dịch báo cáo PDF (LaTeX) và Word (`.docx`)

### 6.1. Biên dịch báo cáo PDF (XeLaTeX theo mẫu VNU-UET)
```powershell
cd starburst_runtime_te
python src/reporting/build_latex_pdf.py
```
- **Đầu ra**: `deliverables/Bao_cao_Starburst_Tai_lap_va_Cai_tien.pdf`
- Tập lệnh tự động chạy nhiều lượt `xelatex` để cập nhật Mục lục, Danh sách hình vẽ, Danh sách bảng và các tham chiếu chéo.

### 6.2. Sinh báo cáo Word (`.docx` chuẩn VNU-UET)
```powershell
cd starburst_runtime_te
python src/reporting/build_docx.py
```
- **Đầu ra**: `deliverables/Bao_cao_Starburst_Tai_lap_va_Cai_tien.docx`
- **Lưu ý khi mở bằng Microsoft Word lần đầu**: nhấn **`Ctrl + A`** rồi nhấn **`F9`** (chọn *Update entire table*) để Word tự điền đầy đủ số trang cho Mục lục, Danh sách hình vẽ và Danh sách bảng.

---

## 7. Xử lý một số lỗi thường gặp

1. **Không tìm thấy `skyburst` hoặc dữ liệu Helios**: kiểm tra lại biến `$env:STARBURST_REPO` (trỏ đúng thư mục chứa `skyburst/`).
2. **Lỗi khi chạy thí nghiệm Philly**: kiểm tra biến `$env:PHILLY_LOG_PATH` trỏ tới tệp `cluster_job_log`.
3. **PowerShell 5.1 báo lỗi toán tử `&&`**: trên Windows PowerShell 5.1, dùng dấu `;` để nối lệnh thay vì `&&`.
4. **XeLaTeX báo thiếu phông Times New Roman trên Linux**: cài gói `ttf-mscorefonts-installer` hoặc dùng môi trường Windows đã cài sẵn TeX Live/MiKTeX.
