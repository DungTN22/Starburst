# Tái lập & Cải tiến Starburst (USENIX ATC 2024): Dự báo thời lượng bảo toàn đuôi và kiểm chứng đa chiều

Dự án tái lập toàn bộ các thí nghiệm mô phỏng công bố trong bài báo **Starburst: A Cost-aware Scheduler for Cloud Bursting** (USENIX ATC 2024), phân tích hai khoảng trống thực tiễn về dự báo thời lượng công việc và phụ trội thu hồi (preemption), đồng thời đề xuất phương án kết hợp **CatBoost-Tweedie / Two-Stage Hurdle**, **Guardrail PI bám ngân sách trực tuyến qua vùng quá tải `s > 1.4`**, **đo thử VIP 1 epoch (A)**, **chuyển việc về khi cụm nội bộ có GPU trống (`Pull-on-Free Migration`, J)** và bộ kiểm chứng thực tế **10 mô-đun mở rộng (Modules A–J)** qua dữ liệu thô, VM rời rạc, thị trường Spot/egress/quota, dị thể GPU & mạng WAN, công bằng Jain/SLA và lỗi hạ tầng.

## 1. Cấu trúc thư mục

```text
starburst_runtime_te/
├── README.md
├── requirements.txt
├── .gitignore
├── docs/                                # Hướng dẫn chạy & tài liệu kỹ thuật
│   └── HUONG_DAN_CHAY.md                # Hướng dẫn cài đặt, chạy 10 mô-đun A-J & biên dịch PDF/DOCX
├── src/
│   ├── core/                            # Hạ tầng đường dẫn, đặc trưng nhân quả, mô hình & simulator
│   │   ├── paths.py                     # Định nghĩa đường dẫn dùng chung & biến môi trường đa máy
│   │   ├── data_features.py             # Trích xuất đặc trưng nhân quả (không rò rỉ tương lai)
│   │   ├── train_predictors.py          # Huấn luyện CatBoost (Log / Q80 / Tweedie) & baseline
│   │   ├── sim_runner.py                # Wrapper quanh skyburst simulator + Hybrid Star-Wait + PI
│   │   ├── realism_sim.py               # Động cơ mô phỏng thực tế (Modules E-I) + Guardrail PI
│   │   └── eval_utils.py                # Nội suy Pareto đơn điệu & đánh giá đóng băng từ tập kiểm định
│   ├── experiments/                     # Kịch bản thí nghiệm chính & 10 mô-đun kiểm chứng mở rộng
│   │   ├── run_experiments.py           # Hiệu chuẩn tập kiểm định, Pareto 64 nút & quét tải 32-112 nút
│   │   ├── run_addons.py                # Bổ sung Tweedie load sweep, Hybrid & phụ trội thu hồi
│   │   ├── run_gap1_deep.py             # Nghiên cứu sâu Khoảng trống 1 (co đuôi & hiệu chỉnh lũy thừa)
│   │   ├── run_gap2_deep.py             # Nghiên cứu sâu Khoảng trống 2 (cổng lọc chi phí & độ bền)
│   │   ├── run_philly_replication.py    # Tái lập chéo trên trace Microsoft Philly (83k+ GPU jobs)
│   │   ├── run_micro_profiling.py       # Mô-đun A: Đo thử VIP 1 epoch trên top-q% chi phí
│   │   ├── run_adaptive_controller.py   # Mô-đun B: Bộ điều khiển PI bám ngân sách JCT nhân quả
│   │   ├── run_rigor_audit_pack.py      # Mô-đun C: Kiểm toán C1-C5 (5 hạt giống & trace thô lỗi/hủy)
│   │   ├── run_cloud_vm_realism.py      # Mô-đun D: Bậc VM rời rạc (1/2/4/8 GPU) & khởi động 2-5 phút
│   │   ├── run_module_e_gaps_upgrade.py # Mô-đun E: Two-Stage Hurdle, microbench NVMe/CPU & nghẽn E2
│   │   ├── run_module_f_cloud_market.py # Mô-đun F: Hạn mức GPU đám mây, giá Spot, thu hồi & egress
│   │   ├── run_module_g_heterogeneity.py # Mô-đun G: Dị thể GPU/liên nút & nghẽn WAN chia sẻ
│   │   ├── run_module_h_fairness_sla.py # Mô-đun H: Công bằng Jain, P95/P99 & SLA ưu tiên cao
│   │   ├── run_module_i_controller_drift_faults.py # Mô-đun I: Guardrail PI, cập nhật trượt Q1-Q4 & lỗi nút
│   │   └── run_module_j_pull_migration.py # Mô-đun J: Pull-on-Free Migration (100% nhân quả, Helios & Philly)
│   ├── visualization/                   # Sinh biểu đồ & hình minh họa khổ A4 (300 DPI)
│   │   ├── plot_and_report.py           # Sinh biểu đồ fig1-fig4 (PNG/SVG)
│   │   ├── plot_deep_gaps.py            # Sinh biểu đồ fig5-fig7 (Gap 1 & Gap 2)
│   │   ├── plot_extended_6h.py          # Sinh biểu đồ fig8-fig11 (Module A-D)
│   │   └── replot_report_a4.py          # Vẽ bộ 28 hình tiếng Việt chuẩn khổ A4 -> assets_a4/
│   └── reporting/                       # Đóng gói báo cáo UET & slide thuyết trình
│       ├── build_latex_pdf.py           # Biên dịch XeLaTeX report_uet/main.tex -> PDF
│       ├── build_docx.py                # Sinh báo cáo Word (.docx) chuẩn trình bày UET
│       └── build_pptx.py                # Sinh bộ slide thuyết trình 16:9 (.pptx)
├── tests/                               # Bộ kiểm thử tự động (chứng minh không sửa lõi & không rò rỉ)
│   ├── test_pipeline.py                 # Kiểm tra zero-leakage, đối đẳng simulator & repo gốc nguyên vẹn
│   ├── test_deep_gaps.py                # Kiểm tra cổng lọc chi phí & kế toán phụ trội
│   ├── test_extended_6h.py              # Kiểm tra VM rời rạc, khởi động lạnh, đo thử VIP & PI
│   └── test_realism_extensions.py       # Kiểm tra Modules E-J & Guardrail PI (23/23 pass)
├── results/                             # Bảng CSV & protocol JSON tổng hợp (< 2 MB)
└── deliverables/                        # Sản phẩm hoàn thiện
    ├── report_uet/                      # Mã nguồn LaTeX tách chương theo mẫu VNU-UET
    ├── assets_a4/                       # 28 hình minh họa tiếng Việt 300 DPI
    ├── Bao_cao_Starburst_Tai_lap_va_Cai_tien.pdf
    ├── Bao_cao_Starburst_Tai_lap_va_Cai_tien.docx
    └── Slide_Bao_cao_Starburst.pptx
```

## 2. Thiết lập môi trường & biến đường dẫn

Cài đặt các thư viện cần thiết (nên dùng Python >= 3.9):

```bash
pip install -r requirements.txt
```

Các đường dẫn dữ liệu được quản lý tập trung tại [`src/core/paths.py`](src/core/paths.py):
- `STARBURST_REPO`: Tự động nhận thư mục cha nếu `starburst_runtime_te/` nằm trực tiếp trong repo Starburst; ngược lại có thể khai báo biến môi trường `STARBURST_REPO` (mặc định fallback `C:\Starburst`).
- `PHILLY_LOG_PATH`: Tùy chọn đường dẫn tới tệp `cluster_job_log` của trace Microsoft Philly khi chạy `run_philly_replication.py` hoặc `run_rigor_audit_pack.py`.

Ví dụ trong PowerShell:

```powershell
$env:STARBURST_REPO = "C:\Starburst"
$env:PHILLY_LOG_PATH = "D:\datasets\philly-traces\trace-data\cluster_job_log"
```

## 3. Chạy kiểm thử xác minh

Từ thư mục gốc `starburst_runtime_te/`:

```bash
python tests/test_pipeline.py
python tests/test_deep_gaps.py
python tests/test_extended_6h.py
python tests/test_realism_extensions.py
```

Hoặc dùng `pytest`:

```bash
pytest -v tests/
```

## 4. Tái lập thí nghiệm và biên dịch báo cáo

```bash
# 1. Trích xuất đặc trưng nhân quả & huấn luyện bộ dự báo
python src/core/train_predictors.py

# 2. Chạy thí nghiệm chính, bổ sung & kiểm chứng mở rộng (A-J)
python src/experiments/run_experiments.py
python src/experiments/run_addons.py
python src/experiments/run_gap1_deep.py
python src/experiments/run_gap2_deep.py
python src/experiments/run_philly_replication.py
python src/experiments/run_micro_profiling.py
python src/experiments/run_adaptive_controller.py
python src/experiments/run_rigor_audit_pack.py
python src/experiments/run_cloud_vm_realism.py
python src/experiments/run_module_e_gaps_upgrade.py
python src/experiments/run_module_f_cloud_market.py
python src/experiments/run_module_g_heterogeneity.py
python src/experiments/run_module_h_fairness_sla.py
python src/experiments/run_module_i_controller_drift_faults.py
python src/experiments/run_module_j_pull_migration.py

# 3. Vẽ lại toàn bộ 28 hình khổ A4 & biên dịch báo cáo PDF/DOCX
python src/visualization/replot_report_a4.py
python src/reporting/build_latex_pdf.py
python src/reporting/build_docx.py
```
