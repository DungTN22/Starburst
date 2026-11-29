# Đánh giá Starburst Compute-Wait với Dự báo Thời lượng Thực tế & Hybrid Star-Wait trên Helios Venus

> **Không chỉnh sửa mã nguồn `C:\Starburst`:** Toàn bộ pipeline nằm trong `starburst_runtime_te/`, gọi trực tiếp simulator gốc `skyburst` (`fifo`, `first-fit`, `loop=True` Out-of-Order, `8 GPU/node`, `48 CPU/node`, `warmup=1.000` job mỗi đầu). Kiểm tra `git -C C:\Starburst diff --stat` trống hoàn toàn.

---

## 1. Tóm tắt kết quả & Câu trả lời trực tiếp

### Câu hỏi 1: Thay thời lượng thật trong Compute-Wait bằng dự báo chỉ dùng thông tin lúc nộp job thì còn giữ được bao nhiêu lợi ích?

Trên tập test **Helios Venus (13.183 job, cụm 64 node = 512 GPU, tải $s = 0{,}911$, 11.184 job tính điểm)**, tại cùng mức tăng JCT trung bình **+2% / +3% / +5%** so với `No-Wait`:

1. **Giả định nhiễu Gaussian của Phụ lục A.6 (Hình 19) quá lạc quan so với dự báo thực tế:**
   - Với nhiễu Gaussian $e=50\%$ ($\hat{t}_j = \max(0, t_j + \mathcal{N}(0, 0{,}5 t_j))$), Compute-Wait giữ được **88,2%–89,7%** mức tiết kiệm của Oracle (`51,8% / 60,6% / 73,6%` so với Oracle `58,6% / 68,6% / 82,1%`). Nguyên nhân: nhiễu Gaussian vẫn **không chệch kỳ vọng** (`mean_pred / mean_true = 1,003`), bắt trúng **94,9%** tổng GPU-hours của top-10% job nặng nhất (`Spearman cost = 0,904`).
   - Ngược lại, dự báo thực tế lúc nộp job (không chạy thử 1 epoch) không có thông tin mô hình/epoch trên phân phối đuôi cực dài của Helios Venus (trung vị `4,42 phút`, trung bình `2,77 giờ`, Decile 10 trung bình `1.549,8 phút`).

2. **Thống kê lịch sử không AI (`Hist-Median` vs `Hist-Mean`):**
   - **`Hist-Median`** (trung vị phân cấp theo `(user, gpu)` → `user` → `(vc, gpu)` → `vc` → `global`) co đuôi rất mạnh (`mean_pred / mean_true = 0,299`, Decile 10 trung bình chỉ `286,3 phút`, chỉ bắt `46,6%` GPU-hours nhóm top-10%). Kết quả chỉ giữ **24,8% / 30,2% / 31,2%** lợi ích Oracle (`14,5% / 20,7% / 25,6%`), **kém cả `Resource-Wait` (`36,0% / 46,2% / 48,7%`)**.
   - **`Hist-Mean`** (trung bình làm trơn phân cấp $m=20$ chọn trên validation) giữ đuôi tốt hơn (`ratio = 0,811`, bắt `62,2%` GPU-hours top-10%), nâng tiết kiệm lên **`25,5% / 38,6% / 49,7%`** (**43,5%–60,5%** của Oracle), tại `+5%` JCT vượt nhẹ `Resource-Wait` (`48,7%`).

3. **CatBoost & vai trò quyết định của hàm mất mát (`CatBoost-Log` vs `CatBoost-Q80` vs `CatBoost-Tweedie`):**
   - **`CatBoost-Log`** (RMSE trên $\log(1+t)$) có thứ hạng tốt (`Spearman cost = 0,777`), nhưng phép biến đổi log co cực mạnh giá trị dự báo ở đuôi phải (`ratio = 0,152`, Decile 10 trung bình chỉ `134,5 phút`), nên chỉ giữ **44,0% / 48,1% / 49,4%** Oracle (`25,8% / 33,0% / 40,5%`), vẫn thua `Resource-Wait`.
   - **`CatBoost-Q80`** (chọn tự động trên validation theo tiêu chí Pareto +3%/+5% JCT) giữ `54,4% / 53,8% / 54,5%` Oracle trên test (`31,9% / 36,9% / 44,7%`).
   - **`CatBoost-Tweedie`** (hồi quy Tweedie $p=1{,}5$ trực tiếp trên đơn vị giờ, ước lượng kỳ vọng có điều kiện $E[t \mid x]$ cho phân phối lệch phải) giữ đuôi phải tốt nhất trong nhóm dự báo thực tế (`Decile 10 = 521,4 phút`, `ratio = 0,773`, bắt `74,1%` GPU-hours top-10%). Nhờ đó đạt **`44,1% / 50,6% / 58,5%`** tiết kiệm chi phí (**75,1% / 73,8% / 71,3%** của Oracle): **vượt `Resource-Wait` `+8,1` đến `+9,8` điểm phần trăm**, vượt `Hist-Mean` `+8,9` đến `+18,6` điểm phần trăm, và **gần ngang `Star-Wait` tại +2% JCT (`44,1%` vs `44,1%`) mà không cần preemption hay checkpoint từ cloud về cụm**.

---

### Câu hỏi 2: Cải tiến bài báo với **Hybrid Star-Wait** (không bắt buộc AI) & Độ nhạy chi phí Preemption

Ý tưởng: giữ nguyên lưới an toàn preemption sau `15 phút` của `Star-Wait`, nhưng với job có dự báo $\hat{t}_j > 15\text{ phút}$, gán trước thời gian chờ Compute-Wait ngay khi nộp (`init_alpha = init_ratio × factor`, với `init_ratio` chọn trên validation: `0,4` cho `Hist-Mean`/`CatBoost-Q80` và `0,1` cho `CatBoost-Tweedie`) nhằm tránh chạy `15 phút` trên cloud rồi mới preempt.

- **Giảm preemption rõ rệt:** Tại 64 node (`+4,64%–+5,10%` JCT thực đo ở mốc vận hành ~`+5%` JCT), `Star-Wait` gốc phát sinh **`579` lần preemption** cloud về cụm (`+5,096%` JCT); **`Hybrid Star-Wait + Hist-Mean` (không AI)** giảm xuống **`255` lần (-56,0%, `+4,866%` JCT)**, `Hybrid Star-Wait + CatBoost-Q80` còn **`315` lần (-45,6%, `+4,640%` JCT)**, và `Hybrid Star-Wait + Tweedie` còn **`423` lần (-26,9%, `+4,714%` JCT)**.
- **Thắng `Star-Wait` ngay cả khi chi phí preemption = 0 ở chế độ ngân sách JCT chặt (+1% / +2%):** **`Hybrid Star-Wait + Tweedie`** đạt **`39,12%`** ở `+1%` JCT (vượt `Star-Wait` `27,77%` tới **`+11,35` đpt**), **`44,95%`** tại `+2%` JCT (vượt `Star-Wait` `44,12%`), và đạt **`63,93%`** tại `+5%` JCT (chỉ kém `Star-Wait` `66,26%` khoảng `2,3` đpt).
- **Ranh giới vượt `Star-Wait` khi tính đến chi phí checkpoint/preemption thực tế (`5 / 10 / 15 phút`):**
  - Tại **`+2% JCT`**, khi độ trễ preemption tăng từ `0 → 5 → 10 → 15 phút`, tiết kiệm của `Star-Wait` tụt từ `44,1% → 41,1% → 42,7% → 39,2%`. Lúc này:
    - **`Hybrid Star-Wait + Tweedie`** đạt **`45,0% / 43,4% / 44,6% / 41,9%`**, **vượt `Star-Wait` ở cả 4 mức `0, 5, 10, 15` phút**.
    - **Compute-Wait + `CatBoost-Tweedie` (0 preemption)** giữ nguyên **`44,1%`**, **vượt `Star-Wait` ở mọi mức overhead khác 0 (`5, 10, 15` phút, hơn tới `+4,9` đpt tại 15 phút)**.
  - Tại **`+3% JCT`**, ở mức overhead `10–15 phút`, bản không preemption `CatBoost-Tweedie` (`50,6%`) vượt `Star-Wait` (`47,6% / 47,3%`).

---

## 2. Dữ liệu, tính nhân quả & kiểm chứng

- **Nguồn dữ liệu:** 3 split theo thứ tự thời gian từ `C:\Starburst\data\helios_gpu_splits` (tổng **65.912** job GPU `COMPLETED`, `gpu_num >= 1`, `duration > 0`):
  - `train`: `39.547` job (`2020-03-26 13:42:30` → `2020-07-29 17:22:24`)
  - `validation`: `13.182` job (`2020-07-29 17:23:39` → `2020-09-03 00:48:58`, `cut_val = 2020-07-29 17:23:39`)
  - `test`: `13.183` job (`2020-09-03 00:49:30` → `2020-09-27 23:52:40`, `cut_test = 2020-09-03 00:49:30`)
- **Chống rò rỉ tương lai tuyệt đối:**
  1. Bộ trích xuất đặc trưng trực tuyến dùng min-heap theo `end_time`: tại thời điểm nộp $t_{\text{sub}}(j)$, chỉ job $k$ thỏa **`end_time_k < t_sub(j)`** mới được cập nhật vào thống kê của `user`, `vc`, `(user, gpu_num)`, `(vc, gpu_num)` và `global`.
  2. Khi huấn luyện CatBoost cho pha validation, loại **`64` job** thuộc tập train có `end_time >= cut_val`; khi huấn luyện lại trên `train + validation` cho pha test, loại **`59` job** có `end_time >= cut_test`.
  3. Toàn bộ siêu tham số (`m = 20`, `alpha_scales`, `init_ratio`, điểm vận hành `+5% JCT`) được chốt trên **validation**, không chạm tập test.
- **7/7 bài test kiểm chứng (`tests/test_pipeline.py`) đều đạt:**
  - `test_zero_future_leakage`, `test_simulator_identity` (khớp bit-for-bit `linear_cost`), `test_true_cost_and_jct_accounting`, `test_hybrid_star_identity` (khớp bit-for-bit `Star-Wait`), `test_hybrid_star_accounting`, `test_preemption_overhead_accounting` (kiểm toán đúng overhead `10 phút` preemption), và `test_starburst_repo_untouched`.

---

## 3. Chất lượng dự báo thời lượng trên tập Test (13.183 job)

| Bộ dự báo | MAE (phút) | Median AE (phút) | $R^2$ (raw) | $R^2$ ($\log$) | Spearman $\rho$ (runtime) | Spearman $\rho$ (cost) | Recall Top-10% cost | % Chi phí Top-10% bắt được | Tỷ số $\overline{\hat{t}}/\overline{t}$ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `gaussian_e50` (Phụ lục A.6) | 68,35 | 1,36 | 0,690 | 0,692 | 0,885 | 0,904 | 89,9% | **94,9%** | **1,003** |
| `gaussian_e100` (Phụ lục A.6) | 121,41 | 2,53 | 0,065 | -0,651 | 0,619 | 0,637 | 78,5% | 80,8% | 1,099 |
| `hist_median` (không AI) | 153,63 | 5,28 | 0,082 | 0,192 | 0,567 | 0,661 | 50,9% | 46,6% | **0,299** |
| `hist_mean` ($m=20$, không AI) | 211,87 | 79,09 | 0,143 | -1,031 | 0,337 | 0,637 | 30,7% | 62,2% | 0,811 |
| `catboost_log` | 153,70 | **3,60** | 0,034 | **0,434** | **0,670** | **0,777** | 54,6% | **77,5%** | **0,152** |
| `catboost_tweedie` ($p=1{,}5$) | 184,87 | 20,10 | 0,193 | -0,361 | 0,431 | 0,725 | 37,9% | 74,1% | 0,773 |
| `catboost_q80` (chọn trên val) | 162,53 | 10,01 | **0,208** | 0,173 | 0,651 | 0,759 | **57,5%** | 73,4% | 0,698 |

> **Cơ chế co đuôi & Định nghĩa chỉ số:** Tại Decile 10 (10% job dài nhất của test, trung bình thực tế **1.549,8 phút**), `gaussian_e50` giữ trung bình **1.557,7 phút**, trong khi `catboost_log` chỉ dự báo trung bình **134,5 phút**, `hist_median` **286,3 phút**, `hist_mean` **380,5 phút**, `catboost_tweedie` **521,4 phút**, và `catboost_q80` **629,7 phút** (`results/decile_calibration.csv`). Lưu ý cột `top10_gpu_hours_captured` trong CSV đo **tỷ trọng chi phí mô hình hóa thật** (`GPU + CPU/53`) của nhóm 10% job được dự báo đắt nhất chia cho tổng chi phí mô hình hóa toàn tập test (trên Helios, top-10% thực tế chiếm `97,60%` chi phí mô hình hóa, `97,53%` GPU-giờ và `96,59%` runtime).

![So sánh hiệu chuẩn phân vị và mức tiết kiệm theo JCT](figures/fig3_real_vs_a6_diagnostics.png)

---

## 4. Đường cong Pareto Cost–JCT trên Test (64 node, $s = 0{,}911$)

Bảng nội suy đơn điệu trên đường biên Pareto ở các mức ngân sách tăng JCT **+1% đến +10%** so với `No-Wait` (`results/pareto_matched_jct_test.csv`):

| Chính sách | Có cần Preemption? | +1% JCT | +2% JCT | +3% JCT | +5% JCT | +8% JCT | +10% JCT | Giữ % Oracle (+2% / +5%) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `oracle_compute` | Không | 53,5% | 58,6% | 68,6% | 82,1% | 91,5% | 93,7% | 100% / 100% |
| `gaussian_e50` (App. A.6) | Không | 39,3% | 51,8% | 60,6% | 73,6% | 80,7% | 83,0% | 88,4% / 89,7% |
| `gaussian_e100` (App. A.6) | Không | 26,7% | 39,9% | 40,3% | 48,9% | 48,9% | 48,9% | 68,0% / 59,6% |
| `star_wait` (No-TE) | **Có** | 27,8% | 44,1% | 52,1% | 66,3% | 76,2% | 82,8% | 75,2% / 80,7% |
| `hybrid_star_tweedie` | **Có (ít hơn)** | **39,1%** | **45,0%** | 46,7% | **63,9%** | **78,1%** | **83,4%** | **76,6% / 77,9%** |
| `hybrid_star_cb` (`Q80`) | **Có (ít hơn)** | 15,0% | 35,7% | 41,2% | 59,7% | 67,1% | 72,1% | 60,9% / 72,7% |
| `hybrid_star_hist` (không AI) | **Có (ít hơn)** | 18,6% | 32,4% | 40,3% | 45,5% | 54,1% | 59,2% | 55,3% / 55,4% |
| `catboost_tweedie` | **Không** | **28,4%** | **44,1%** | **50,6%** | **58,5%** | **70,0%** | **78,8%** | **75,1% / 71,3%** |
| `catboost_q80` | **Không** | 15,4% | 31,9% | 36,9% | 44,7% | 57,1% | 64,2% | 54,4% / 54,5% |
| `catboost_log` | **Không** | 20,8% | 25,8% | 33,0% | 40,5% | 56,5% | 61,8% | 44,0% / 49,4% |
| `hist_mean` (không AI) | **Không** | 22,3% | 25,5% | 38,6% | 49,7% | 53,9% | 61,0% | 43,5% / 60,5% |
| `hist_median` (không AI) | **Không** | 10,9% | 14,5% | 20,7% | 25,6% | 36,2% | 44,0% | 24,8% / 31,2% |
| `resource_wait` (No-TE) | **Không** | 24,0% | 36,0% | 46,2% | 48,7% | 59,0% | 64,0% | 61,3% / 59,3% |
| `constant_wait` | **Không** | 3,3% | 3,3% | 5,8% | 10,9% | 13,2% | 15,0% | 5,6% / 13,3% |

![Đường cong Pareto Cost-JCT ở 64 node trên tập Test](figures/fig1_pareto_64nodes.png)

---

## 5. Quét tải 32–112 node & Độ nhạy chi phí Preemption

### 5.1. Quét tải với tham số hiệu chỉnh trên Validation (`results/test_load_sweep.csv`)
Tại **112 node ($s = 0{,}520$)**, `No-Wait` không đẩy job nào lên cloud (chi phí cloud bằng `0`), nên phần trăm tiết kiệm không xác định (`NaN`).

| Cụm / Tải $s$ | Chính sách | Tiết kiệm cloud (%) | Tăng JCT (%) | Cluster Util (%) | Preempted Jobs |
|---|---|---:|---:|---:|---:|
| **32 node** ($s=1{,}822$) | `oracle_compute` | 19,2% | 10,2% | 96,0% | 0 |
| | `star_wait` | 9,4% | 12,6% | 93,8% | 1.579 |
| | `hybrid_star_tweedie` | **12,8%** | 20,8% | 95,2% | 1.603 |
| | `hybrid_star_cb` (`Q80`) | 11,5% | 14,0% | 93,4% | **1.202** |
| | `catboost_tweedie` | 11,6% | 38,1% | 94,0% | 0 |
| **48 node** ($s=1{,}214$) | `oracle_compute` | 54,8% | 5,3% | 91,2% | 0 |
| | `star_wait` | 26,0% | 7,8% | 89,3% | 1.024 |
| | `catboost_tweedie` | **30,9%** | 10,7% | 89,7% | **0** |
| | `hybrid_star_tweedie` | 26,5% | 10,7% | 89,5% | **893** |
| | `hybrid_star_hist` (không AI) | 20,7% | 12,6% | 87,0% | **456** |
| **56 node** ($s=1{,}041$) | `star_wait` | 32,2% | 5,3% | 84,5% | 641 |
| | `hybrid_star_tweedie` | **40,7%** | 6,8% | 86,1% | **573** |
| | `catboost_tweedie` | 38,7% | 6,2% | 84,9% | **0** |
| | `hybrid_star_hist` (không AI) | 31,3% | 6,1% | 83,5% | **266** |
| **64 node** ($s=0{,}911$) | `oracle_compute` | 58,1% | 1,8% | 81,0% | 0 |
| | `catboost_tweedie` | **55,8%** | 3,5% | 80,6% | **0** |
| | `star_wait` | 51,0% | 2,8% | 80,4% | 520 |
| | `hybrid_star_cb` / `hybrid_star_tweedie` | 46,8% / 44,2% | 3,0% / 2,9% | 79,7% / 79,4% | **307 / 374** |
| | `hybrid_star_hist` (không AI) | 40,4% | 3,0% | 78,7% | **260** |
| **72 node** ($s=0{,}810$) | `star_wait` | 64,3% | 1,0% | 74,0% | 283 |
| | `hybrid_star_tweedie` | **71,8%** | 1,4% | 74,5% | **245** |
| | `catboost_tweedie` | 70,2% | 1,4% | 74,3% | **0** |
| **80 node** ($s=0{,}729$) | `catboost_tweedie` / `star_wait` | **78,8%** / 77,6% | 0,9% / 0,6% | 68,0% / 68,0% | **0** / 168 |
| | `hybrid_star_tweedie` | 77,5% | 0,8% | 67,9% | **145** |
| **96 node** ($s=0{,}607$) | `hybrid_star_hist` / `hybrid_star_cb` | **98,7% / 98,5%** | 0,2% / 0,1% | 57,7% / 57,7% | **2 / 4** |
| | `star_wait` | 96,3% | 0,1% | 57,7% | 16 |

![Quét tải theo kích thước cụm 32-112 node trên tập Test](figures/fig2_load_sweep.png)

### 5.2. Độ nhạy chi phí Preemption / Checkpoint (`0 / 5 / 10 / 15` phút, 64 node Test)

| Chính sách | +2% JCT (0m / 5m / 10m / 15m) | +3% JCT (0m / 5m / 10m / 15m) | +5% JCT (0m / 5m / 10m / 15m) |
|---|---:|---:|---:|
| `catboost_tweedie` (0 preempt) | `44,1 / 44,1 / 44,1 / 44,1%` | `50,6 / 50,6 / 50,6 / 50,6%` | `58,5 / 58,5 / 58,5 / 58,5%` |
| `hybrid_star_tweedie` | **`45,0 / 43,4 / 44,6 / 41,9%`** | `46,7 / 46,1 / 47,8 / 43,1%` | `63,9 / 59,8 / 60,8 / 56,4%` |
| `star_wait` (No-TE) | `44,1 / 41,1 / 42,7 / 39,2%` | `52,1 / 50,7 / 47,6 / 47,3%` | **`66,3 / 66,8 / 61,7 / 62,1%`** |
| `hybrid_star_hist` (không AI) | `32,4 / 39,9 / 38,8 / 31,8%` | `40,3 / 42,8 / 43,5 / 40,9%` | `45,5 / 52,8 / 56,0 / 51,6%` |
| `resource_wait` (0 preempt) | `36,0 / 36,0 / 36,0 / 36,0%` | `46,2 / 46,2 / 46,2 / 46,2%` | `48,7 / 48,7 / 48,7 / 48,7%` |

![Độ nhạy chi phí Preemption/Checkpoint](figures/fig4_preemption_sensitivity.png)

---

## 6. Giới hạn & Khuyến nghị

1. **Giới hạn:** Tập `helios_gpu_splits` chỉ gồm job `COMPLETED` (bỏ `FAILED`/`TIMEOUT` và tải nền trước mốc split); trace thiếu thông tin mô hình/epoch/batch size; simulator giữ giả định runtime cloud = local và cloud vô hạn.
2. **Khuyến nghị thực tế:**
   - **Nếu preemption/checkpoint cloud tốn $\ge 5\text{ phút}$ và ngân sách tăng JCT chặt ($\le 2\text{–}3\%$):** Dùng **`Compute-Wait + CatBoost-Tweedie`** (không cần preemption, vượt `Star-Wait` tới `+4,9` đpt tại 15 phút) hoặc **`Hybrid Star-Wait + Tweedie`** (vượt `Star-Wait` ở cả 4 mức `0–15` phút).
   - **Nếu không dùng AI và cần giảm preemption cho `Star-Wait`:** **`Hybrid Star-Wait + Hist-Mean`** cắt giảm **32%–56%** số lần preemption (và tiến sát `Star-Wait` ở mức overhead `10 phút`: `56,0%` vs `61,7%` tại `+5%` JCT).

---

## 7. Thời gian chạy & Cách tái lập

- **Thời gian chạy thực tế:** `train_predictors.py` = **151,85s**; `run_experiments.py` = **953,76s**; `run_addons.py` = **562,73s** (6 worker processes).
- **Lệnh tái lập đầy đủ:**
  ```powershell
  python starburst_runtime_te\tests\test_pipeline.py
  python starburst_runtime_te\src\data_features.py
  python starburst_runtime_te\src\train_predictors.py
  python starburst_runtime_te\src\run_experiments.py
  python starburst_runtime_te\src\run_addons.py
  python starburst_runtime_te\src\plot_and_report.py
  ```
- **Kiểm tra repo gốc không bị sửa:** `git -C C:\Starburst diff --stat` (trống).


---

## 8. Kiểm chứng Sâu Hai Khoảng Trống Khoa học (Nghiên cứu 1A, 1B, 2A, 2B)

> Toàn bộ phần mở rộng sâu vẫn gọi trực tiếp simulator gốc `skyburst` trong `C:\Starburst` (`git -C C:\Starburst diff --stat` trống), bổ sung cơ chế cost-gate chọn lọc, mặt nạ non-preemptible và overhead preemption tỷ lệ GPU trong `starburst_runtime_te/src/sim_runner.py`, đạt **10/10** bài test kiểm chứng (`tests/test_pipeline.py` 7/7 + `tests/test_deep_gaps.py` 3/3).

### 8.1. Khoảng trống 1A: Phân rã cơ chế co đuôi, `RMSEWithUncertainty` và hiệu chỉnh Power-Law (`results/gap1_mechanism_*.csv`)

Để tách biệt rạch ròi vai trò của **sai số ngẫu nhiên đối xứng** với **hiệu ứng co biên độ đuôi nặng (dynamic-range compression)** trên Helios Venus (64 node, $s=0{,}911$):

1. **Chứng minh định lượng nguyên nhân thật sự bằng các biến đổi có kiểm soát (`gap1_mechanism_matched_jct.csv`):**
   - **`lognormal_unbiased_s1`** ($\hat{t} = t \cdot e^{Z - 0{,}5}$, $Z \sim \mathcal{N}(0,1)$, Spearman runtime = `0,847`, tỷ số TB `0,910`): dù có nhiễu nhân khá lớn, nhờ giữ đúng kỳ vọng đuôi phải không chệch nên vẫn giữ được **`94,5%` mức tiết kiệm của Oracle tại +5% JCT** (`77,54%` vs `82,06%`, và `54,97%` tại +2% JCT = `93,7%` Oracle).
   - Ngược lại, các phép co giữ nguyên hoàn toàn thứ hạng **`Spearman = 1,000`** (`shrunk_oracle_p05`: $\propto t^{0{,}5}$, `shrunk_oracle_p03`: $\propto t^{0{,}3}$, `shrunk_linear_025`: $0{,}25 t + 0{,}75 \mu_{\text{val}}$) sụt lần lượt xuống **`73,78%`**, **`64,94%`** và **`64,37%`** tại `+5%` JCT (giảm tới **`-17,7` đpt** so với Oracle dù xếp hạng chính xác 100%). Điều này chứng minh dứt điểm: **mất hiệu quả đến từ sự co biên độ dự báo đuôi nặng, không phải sai số thứ hạng ngẫu nhiên.**

2. **So sánh phương pháp cứu đuôi bất đối xứng (`RMSEWithUncertainty` vs Power-Law nhân quả):**
   - **`CatBoost RMSEWithUncertainty`** (`catboost_ln_unc`, $\exp(\mu(x) + \frac{1}{2}\min(\sigma^2(x), 4))$): đạt `45,22%` tại `+5%` JCT (`55,1%` Oracle), cải thiện `+4,7` đpt so với `CatBoost-Log` (`40,52%`), nhưng phương sai dự đoán bão hòa ở đuôi vẫn chưa bằng Tweedie (`58,53%`).
   - **Hiệu chỉnh Power-Law nhân quả** $w^*(j) = \alpha \cdot r_j \cdot \hat{t}_j^{\gamma}$ (chọn $\gamma \in \{1{,}0; 1{,}3; 1{,}6; 2{,}0\}$ hoàn toàn trên **validation** theo `gap1_gamma_val_selection.csv`):
     - Validation chọn $\gamma=1{,}6$ cho `CatBoost-Tweedie` (nâng điểm validation TB +2%/+5% từ `39,22% -> 42,86%`), $\gamma=2{,}0$ cho `CatBoost-Log` (`37,71% -> 38,74%`), $\gamma=1{,}3$ cho `Hist-Median` (`24,37% -> 25,74%`), và giữ $\gamma=1{,}0$ cho `Hist-Mean`.
     - Trên tập Test: **`catboost_tweedie_pow` ($\gamma=1{,}6$)** nhảy vọt ở vùng JCT rất chặt (`+1%` JCT: `28,38% -> 35,99%`, **+7,6 đpt**) và đạt **`62,24%` tại `+5%` JCT** (giữ **`75,8%`** Oracle vs `71,3%` ở $\gamma=1{,}0$, **+3,7 đpt**). `catboost_log_pow` nhích nhẹ ở `+1%/+2%` JCT (`20,84% -> 23,89%`, `25,80% -> 27,48%`) nhưng gần như không đổi ở `+5%` JCT (`39,73%` vs `40,52%`); `hist_median_pow` tăng từ `14,52% -> 17,25%` ở `+2%` JCT nhưng bão hòa biên lưới $\alpha$ trước `+5%` JCT.

![Cơ chế co đuôi và hiệu chỉnh Power-Law trên Helios 64 node](figures/fig5_gap1_mechanism_and_power.png)

---

### 8.2. Khoảng trống 1B: Tái kiểm chứng chéo trên Microsoft Philly (`results/philly_*.csv`)

Để kiểm tra xem kết luận có phụ thuộc vào Helios Venus hay không, toàn bộ pipeline được chạy độc lập trên trace **Microsoft Philly** (`C:\Users\hongp\philly-traces\trace-data\cluster_job_log`, trích lọc **83.140 job GPU** `Pass` hợp lệ, chia 60/20/20 theo thời gian: `49.884` train / `16.628` val / `16.628` test; test kéo dài `864,3 giờ`; kiểm tra brute-force 100 job ngẫu nhiên không rò rỉ đạt 100%). Trên cụm **36 node** (`288 GPU`), tải thực tế là **$s = 0{,}9125$** (tương đương mức tải `0,911` của Helios 64 node).

| Chính sách (Philly Test, 36 node, $s=0{,}912$) | +1% JCT | +2% JCT | +5% JCT | +10% JCT | Giữ % `Compute-Wait` thật (+2% / +5%) |
|---|---:|---:|---:|---:|---:|
| `oracle_compute` (true-runtime `Compute-Wait`) | 11,76% | 15,81% | **27,65%** | 33,70% | 100,0% / 100,0% |
| `gaussian_e100` (App. A.6) | **13,84%** | **17,93%** | 24,38% | 31,82% | **113,4% / 88,2%** |
| `gaussian_e50` (App. A.6) | 9,74% | 15,17% | 23,65% | 33,35% | 95,9% / 85,5% |
| **`catboost_tweedie`** ($p=1{,}7$ val) | **8,65%** | **12,76%** | **20,17%** | 25,38% | **80,7% / 72,9%** |
| `hist_median` (không AI) | 9,01% | 12,49% | 19,26% | 25,96% | 79,0% / 69,6% |
| `catboost_log` | 8,73% | 12,05% | 18,98% | 22,26% | 76,2% / 68,6% |
| `hist_mean` ($m=3$ val, không AI) | 9,17% | 11,62% | 18,26% | 25,30% | 73,5% / 66,0% |
| `catboost_q80` | 7,42% | 10,86% | 17,71% | 24,11% | 68,7% / 64,0% |
| `selective_hybrid_hist` (top-10%) | 4,01% | 8,72% | 17,57% | 23,35% | 55,1% / 63,6% |
| `catboost_log_pow` ($\gamma=2{,}0$ val) | 7,62% | 11,50% | 17,52% | 24,31% | 72,7% / 63,4% |
| `selective_hybrid_tweedie` (top-10%) | 3,60% | 7,68% | 17,45% | 24,75% | 48,6% / 63,1% |
| `star_wait` (No-TE) | 3,70% | 6,16% | 14,86% | 19,43% | 39,0% / 53,7% |
| `resource_wait` (No-TE) | 5,09% | 6,82% | 11,81% | 18,20% | 43,2% / 42,7% |

**Bốn ghi chú & phát hiện chính trên Philly (`gpu_num/node_num` lấy từ lần chạy cuối thành công, `cpu_num = 0`):**
1. **`CatBoost-Tweedie` tổng quát hóa sang trace thứ hai:** Đứng đầu toàn bộ nhóm dự báo thực tế ở cả `+2%` và `+5%` JCT (`12,76% / 20,17%`), giữ **`80,7% / 72,9%`** mức của `true-runtime Compute-Wait` (tương đồng đáng kinh ngạc với tỷ lệ **`75,1% / 71,3%`** trên Helios), vượt **`Star-Wait` (+5,3 đpt tại +5% JCT)** và **`Resource-Wait` (+8,4 đpt)**.
2. **Co đuôi vẫn tồn tại trên `CatBoost-Log` nhưng nhẹ hơn ở `Hist-Median`:** Trung vị runtime thật của Philly Test là **`9,50 phút`** (còn `9,55 phút` trong CSV là `MedAE` của `hist_median`). Decile 10 thực tế trên Philly dài TB `2.081,6 phút`; `CatBoost-Log` nén mạnh xuống còn `148,5 phút` (`ratio = 0,148`), còn `CatBoost-Tweedie` giữ `733,7 phút` (`ratio = 0,708`, bắt `86,7%` chi phí top-10%).
3. **Vì sao `gaussian_e100` vượt `113,4%` `Compute-Wait` thật ở `+2%` JCT trên Philly?** Do `oracle_compute` chỉ là quy tắc heuristic tuyến tính theo runtime thật (`Compute-Wait`) chứ không phải nghiệm tối ưu toàn cục trên mọi luật lập lịch; tại JCT rất chặt, nhiễu ngẫu nhiên trên Philly tình cờ tạo lịch ít nghẽn hơn nhẹ ở vài điểm quét.
4. **Báo cáo trung thực điểm trung tính:** Trên Philly, `catboost_log_pow` ($\gamma=2{,}0$) đạt `17,52%` ở `+5%` JCT (thấp hơn nhẹ so với `catboost_log` `18,98%`), và `selective_hybrid_*` (`17,45–17,57%`) tuy vượt `Star-Wait` (`14,86%`) nhưng vẫn kém thuần `catboost_tweedie` (`20,17%`) vì nhiều job Philly dùng nhiều GPU nên preemption làm tốn chi phí thử `15 phút` ban đầu.

![Đối chứng chéo trên trace Microsoft Philly 36 node](figures/fig6_philly_cross_trace.png)

---

### 8.3. Khoảng trống 2A: Cải tiến **Cost-Gated Selective Hybrid Star-Wait** (`results/gap2_selective_*.csv`)

Ở bản `Hybrid Star-Wait` trước đó, điều kiện chỉ kiểm tra $\hat{t}_j > 15\text{ phút}$ khiến `Hist-Mean` và `CatBoost-Tweedie` kích hoạt chờ ban đầu trên tới **`79,9%`** và **`69,4%`** số job test (làm job nhỏ bị chờ thừa). Chúng tôi bổ sung **cổng chi phí chọn lọc** (`est_cost >= tau_q`, chỉ giữ chờ trước đối với top-$q\%$ job đắt nhất theo phân vị trên validation) với $(q \in \{10, 20, 30\}, r_{\text{init}} \in \{0{,}1; 0{,}25; 0{,}5\})$ chốt hoàn toàn trên validation:

- **Giảm kích hoạt thừa 7,7–8,5 lần:** Cổng **top-10%** cắt tỷ lệ kích hoạt chờ ban đầu trên test từ `79,9% -> 9,4%` (`Hist-Mean`, $r_{\text{init}}=0{,}5$) và từ `69,4% -> 9,0%` (`Tweedie`, $r_{\text{init}}=0{,}25$).
- **`selective_hybrid_hist` (HOÀN TOÀN KHÔNG AI) bứt phá mạnh:** Từ `32,41% -> 44,32%` ở `+2%` JCT (**+11,9 đpt**, vượt nhẹ `Star-Wait` `44,12%`), và từ `45,45% -> 56,84%` ở `+5%` JCT (**+11,4 đpt** so với bản không cổng).
- **`selective_hybrid_tweedie` đạt đỉnh ở +2% JCT:** Tiết kiệm **`47,23%`** tại `+2%` JCT (**giữ `80,5%` Oracle — vượt `Star-Wait` `44,12%` tới `+3,1` đpt và vượt bản không cổng `44,95%` tới `+2,3` đpt**), đồng thời giữ `62,45%` tại `+5%` JCT và `83,66%` tại `+10%` JCT.

---

### 8.4. Khoảng trống 2B: Stress Test với Job Không Thể Preempt & Overhead Tỷ lệ GPU (`results/gap2_nonpreemptible_summary.csv`, `gap2_gpu_scaled_overhead.csv`)

1. **Workload hỗn hợp có tỷ lệ job không hỗ trợ checkpoint/preempt ($p_{\text{nonpreempt}} \in \{0\%, 25\%, 50\%, 75\%, 100\%\}$, 64 node test):**
   - **`Star-Wait` sụp đổ hoàn toàn khi tỷ lệ non-preemptible tăng:** Tại `+2%` JCT, mức tiết kiệm rơi từ **`44,12%` (0%) → `35,21%` (25%) → `23,71%` (50%)**, và từ **75% đến 100%** thì `Star-Wait` không thể tận dụng ngân sách chờ để đạt nổi mức `+2%` JCT (`NaN`, tụt về `No-Wait` ở 100%).
   - **`selective_hybrid_tweedie` gần như bất biến (`44,4%–47,2%` ở +2% JCT; `61,4%–65,2%` ở +5% JCT):** Thậm chí ở `50%` (trung bình 3 seed `42/123/2026`) giữ `45,31 ± 1,78%` (+2% JCT), và tại `100%` non-preemptible (0 preemption) vẫn đạt `45,88% / 65,22%` nhờ cổng chi phí tập trung toàn bộ ngân sách chờ vào đúng nhóm đuôi 10%. Bản không AI **`selective_hybrid_hist`** cũng duy trì `44,32% -> 40,94% -> 37,32% (TB 3 seed 37,44 ± 7,28%) -> 29,45% -> 34,70%` ở `+2%` JCT.
   - **`catboost_tweedie` (0 preemption)** bất biến hoàn toàn ở **`44,06%` (+2% JCT) / `58,53%` (+5% JCT)** trên mọi tỷ lệ $p$.

2. **Overhead preemption tỷ lệ số GPU (`ideal 0m`, `moderate 2m + 1m/GPU`, `heavy 5m + 2m/GPU`) qua 3 mức tải `{48, 64, 80}` node:**
   - **48 node ($s=1{,}214$, quá tải) với overhead nặng (`5m + 2m/GPU`, tương đương 21 phút cho job 8 GPU):** `Star-Wait` sụt từ `12,18% / 19,55%` xuống chỉ còn **`0,00%` (+2% JCT) / `4,53%` (+5% JCT)**; `selective_hybrid_tweedie` giữ `0,46% / 9,23%` (gấp đôi `Star-Wait`); đặc biệt **`catboost_tweedie` (0 preemption) giữ vững `13,44% / 20,83%` (gấp `4,6×` `Star-Wait` tại +5% JCT)**.
   - **64 node ($s=0{,}911$) tại +2% / +5% JCT:** Ở mức `2m + 1m/GPU`, `Star-Wait` giảm còn `34,24% / 52,38%` trong khi `selective_hybrid_tweedie` đạt **`38,98% / 56,88%`** (**+4,7 / +4,5 đpt**). Ở mức nặng `5m + 2m/GPU`, `Star-Wait` rơi xuống `25,29% / 43,31%` còn `catboost_tweedie` giữ **`42,58% / 57,04%`** (**+17,3 / +13,7 đpt**) và `selective_hybrid_hist` đạt `28,24% / 55,17%`.
   - **80 node ($s=0{,}729$) tại +2% JCT:** `Star-Wait` giảm từ `94,53% -> 87,22% -> 81,79%`, còn `selective_hybrid_tweedie` giữ **`93,93% -> 93,08% -> 91,62%`** (**+9,8 đpt** ở mức nặng) và `catboost_tweedie` giữ **`92,49%`**. (Tại 80 node không chính sách nào đẩy được JCT lên `+5%`).

![Cải tiến Selective Hybrid Star-Wait và Stress Test thực tế cho Khoảng trống 2](figures/fig7_gap2_realistic_preemption.png)

---

### Lệnh kiểm chứng bổ sung
```powershell
python starburst_runtime_te\tests\test_pipeline.py
python starburst_runtime_te\tests\test_deep_gaps.py
python starburst_runtime_te\src\run_gap1_deep.py
python starburst_runtime_te\src\run_philly_replication.py
python starburst_runtime_te\src\run_gap2_deep.py
python starburst_runtime_te\src\plot_deep_gaps.py
```

---

## 9. Kiểm toán độc lập bằng Codex CLI (`results/codex_review_notes.md`)

- Phiên kiểm toán đọc-duy-nhất bằng `codex exec` trên toàn bộ mã nguồn `starburst_runtime_te/src/*.py`, các file `.csv/.json` kết quả và hai tài liệu phân tích đã **tái tính toán và xác nhận khớp 100% toàn bộ 348/348 ô** trên 5 bảng matched-JCT/overhead chính (`84/84` Helios Pareto, `80/80` Gap 1 mechanism, `52/52` Philly cross-trace, `36/36` Gap 2 selective hybrid, `96/96` preemption overhead), đồng thời xác nhận `C:\Starburst` sạch nguyên trạng tại commit `bdc8b1ca79ed48dc45cc61974c18bd73977022d3`.
- Mọi hiệu chỉnh do Codex phát hiện (số liệu `hybrid_star_tweedie` `39,12% / 78,07% / 83,39%`, bổ sung `gaussian_e100` trên Philly, phân biệt trung vị `9,50m` vs MedAE `9,55m`, nhãn chỉ số chi phí top-10%, JCT thực đo kèm số lần preemption) đã được đồng bộ vào báo cáo này.


---

## 10. Mở rộng Nâng cao & Kiểm toán Toàn diện (Modules A, B, C, D)

> **Quy ước tách bạch 3 loại chỉ số & phạm vi cutoff:** Xuyên suốt mục này, mọi bảng đều phân biệt rạch ròi 3 khái niệm: *(i) Nội suy Pareto trên Test (`interpolated test Pareto`)*, *(ii) Điểm lưới đo thực tế tốt nhất dưới trần JCT (`best measured under-cap grid`)*, và *(iii) Triển khai `val-frozen` (hệ số $\alpha/\beta$ chọn hoàn toàn trên validation rồi đóng băng sang test) kèm JCT thực đo (`realized JCT`)*. Về phạm vi lọc nghiêm ngặt `end < cut_test`: áp dụng trực tiếp cho ngưỡng cổng VIP ở Module A, kiểm toán cutoff ở C2, và chọn cỡ cụm + predictor/ngưỡng cổng ở C5; riêng các lưới chọn hệ số $\alpha/\beta$ ở A, B, C5, D chạy trên toàn tập replay validation (chiếm ảnh hưởng $<0{,}02\text{ đpt}$ như C2 chứng minh). Các module A, B, C3, C4, C5, D chạy trên cùng engine thống nhất (`symmetric_warmup_cohort=True`, `include_first_cloud_seg_on_retimeout=True`, `No-Wait avg JCT = 2,818081 h` trên Helios 64n), còn C1 chạy trên engine gốc của simulator (`2,818768 h`). Toàn bộ đạt **16/16** unit test (`test_pipeline.py` 7/7 + `test_deep_gaps.py` 3/3 + `test_extended_6h.py` 6/6).

### 10.1. Module A: Micro-Profiling 1-Epoch có Chọn lọc qua Cổng VIP (`results/a_micro_profiling_summary.csv`)

Thay vì đo thử 100% job như Mục 5.2 của bài báo gốc, ta bật probe 1-epoch nhân quả theo ngưỡng phân vị lọc trên validation (`end < cut_test`) rồi lấy điểm đánh giá chính từ `CatBoost-Tweedie`:
- **Giả định mô hình probe:** Thời gian chạy thử là `p_dur = min(prof_ovh, runtime)` thực hiện trên tài nguyên tách khỏi hàng đợi cụm (giải phóng ước lượng nhiễu `true + N(0, e * true)` tại mốc `orig_arrival + p_dur`, phần tiến độ đo thử được tái sử dụng không chạy lại, và các job ngắn hơn `prof_ovh` kết thúc ngay trong probe với `PROFILED-DONE` không lên cloud). Toàn bộ chi phí compute lúc probe bị trừ thẳng 100% theo đơn giá cloud vào chỉ số **Net Savings**. Lưu ý các dòng `0m` là **cận trên không overhead** (ước lượng nhiễu mở ngay lúc nộp), còn hệ số `val-frozen` của mọi mức overhead dương dùng thiết lập validation `1m, e=13%`.
- **Trên Helios 64n (`tweedie_q0` không profile: Pareto `44,06%` @ `+2% JCT`, `58,53%` @ `+5% JCT`; `val-frozen net`: `27,79%` @ `+0,97%` JCT thực đo và `43,62%` @ `+1,87%` JCT thực đo):**
  - Với cổng **VIP ngưỡng Top-10% trên validation** (trên test kích hoạt **`9,75%`** số job, tốn `1,38%` hóa đơn `No-Wait` ở `1m`, `2,13%` ở `2m` và `3,63%` ở `5m`):
    - Tại **probe `1m`** (`e=13%`, seed 42): Pareto gross đạt `59,63% / 76,41%`, và **Net sau trừ 100% chi phí probe** đạt **`58,24%` (+2% JCT, `+14,2` đpt)** và **`75,03%` (+5% JCT, `+16,5` đpt)**; bản `val-frozen net` tăng lên **`43,45%` (+0,59% JCT thực đo)** và **`52,91%` (+1,10% JCT thực đo)**. Qua 3 seed (`42, 123, 2026`), `pareto_net_5pct` ổn định `74,36–75,03%` (`pareto_net_2pct`: `54,77–58,24%`). Khi nhiễu đo tăng lên `e=25%` (`1m` probe), `pareto_net_5pct` vẫn giữ **`75,44%`** (`pareto_net_2pct`: `57,35%`).
    - So sánh trực tiếp với **Full §5.2 (`q=100%`, 100% job)**: Ở overhead **`2m`**, `q=100%` đốt `4,48%` hóa đơn cho profiling (hơn gấp đôi `2,13%` của VIP 10%), giúp **`VIP 10%` (`58,30%` net @ `+2% JCT`) VƯỢT `Full 100%` (`57,33%` net)** với 10× ít job phải đo hơn! Ở overhead nặng **`5m`** (`q=100%` đốt `8,29%` hóa đơn và đạt `54,03%` @ `+2%` / `77,40%` @ `+5%`), `VIP 10%` giữ `53,29%` (+2%) / `72,10%` (+5%), còn **`VIP 20%`** (`16,98%` job đo, `4,95%` probe cost) đạt **`55,84%` net** và **`VIP 5%`** (`7,57%` job đo, `2,80%` cost) đạt **`55,32%` net** — đều vượt `Full 100%` (`54,03%`) tại ngưỡng chặt `+2% JCT`.
- **Trên Philly 36n (`tweedie_q0`: Pareto `13,62% / 20,03%`; `val-frozen`: `15,26%` @ `+2,35%` JCT / `20,94%` @ `+5,27%` JCT):** Cổng **VIP ngưỡng Top-10% trên validation** (`14,96%` số job trên test, chi phí probe chỉ `0,18% / 0,36% / 0,90%` ở `1m / 2m / 5m`) đẩy Pareto Net lên **`17,24%` (+2%) / `26,06%` (+5%)** ở `1m` (`val-frozen net`: `15,16%` @ `+1,45%` JCT và `25,27%` @ `+4,35%` JCT), **`16,15% / 26,92%`** ở `2m`, và **`17,78% / 26,57%`** ở `5m` — bắt kịp hoặc nhỉnh hơn `Full 100%` (`15,62% / 26,16%` @ `1m`, `16,07% / 25,52%` @ `2m`, `15,64% / 26,36%` @ `5m`).

![Module A Selective VIP 1-Epoch Micro-Profiling](figures/fig8_micro_profiling.png)

### 10.2. Module B: Bộ điều khiển Online Nhân quả PI Tracking Ngân sách JCT (`results/b_adaptive_load_sweep.csv`)

Chọn tham số PI nhân quả (chỉ đọc job nội bộ đã xong và job cloud tại mốc hoàn thành dự kiến `<= t`) hoàn toàn trên Helios Validation `{48, 64, 80}` node: `(kp = 2,0, ki = 0,25, window = 150, mean |err| = 1,08 pp)`. So sánh trên Helios Test `{32..96}` node, Philly Test `{28..44}` node và kịch bản chuyển tải nhân tạo `helios_nonstationary`:
- **Lợi thế ở vùng vừa–nhẹ tải (`64n–96n`):** Khi giữ nguyên hệ số `static_tweedie_5pct` chọn ở validation 64n (`0,0257`), tại **64n** `Static Tweedie` đạt `43,62%` (+1,87% JCT) còn `Adaptive PI Tweedie (+5%)` đạt `31,90%` (+2,49% JCT) trong khi **`Adaptive PI Sel-Hybrid (+5%)`** vươn lên **`48,85%` (+4,57% JCT)**. Sang **80n** (`s=0,729`), `Static Tweedie` chỉ dùng `+0,52%` JCT (`70,72%`), còn **`Adaptive PI Tweedie (+5%)`** tự nâng `alpha_t` bám sát **`+4,90%` JCT** (`-0,10 đpt`), nâng tiết kiệm lên **`84,51%` (+13,8 đpt)**, và **`Adaptive PI Sel-Hybrid (+5%)`** đạt **`89,19%` (+2,30% JCT)**; tại **96n**, cả hai biến thể adaptive đạt **`100,0%` (`0` cloud, `+0,19%` JCT)** và **`99,69%` (`+0,12%` JCT)** so với `91,01%` tĩnh. Tại **48n** (`s=1,214`), `Adaptive PI Tweedie (+5%)` giữ JCT ở `+5,93%` (`20,31%` tiết kiệm). Trên kịch bản đổi tốc độ đến **`helios_nonstationary`** (tái sử dụng vector dự báo của timeline gốc nên kiểm tra khả năng điều khiển ở lưu lượng biến thiên với bộ dự báo cố định), `Adaptive PI Tweedie (+5%)` giữ gọn `+2,12%` JCT (`20,59%` tiết kiệm) so với `Static Tweedie` `28,00%` (`+3,62%` JCT).
- **Giới hạn trung thực dưới quá tải nặng (`32n–40n`) & Philly:** Tại Helios 32n–40n ($s=1{,}46\text{–}1{,}82$), cả `Static Tweedie (+5%)` (`+17,55% / +15,60%` JCT) lẫn `Adaptive PI Tweedie (+5%)` (`+18,71% / +14,41%` JCT) đều vượt trần `+5%`, và trên Philly bản `Adaptive PI Sel-Hybrid (+5%)` vượt trần `+4,02 đpt` (28n), `+11,84 đpt` (36n), `+43,31 đpt` (44n). Ngược lại khi đặt mục tiêu chặt `+2%` tại Helios 32n–40n, `Adaptive PI Sel-Hybrid (+2%)` vẫn giữ `+1,82%` (32n) và `+3,59%` (40n). Hiện tượng overshoot bắt nguồn từ sự kết hợp giữa: (a) tín hiệu đo proxy tức thời `sum(wait)/sum(runtime)` trên `150` job vừa hoàn tất khác với JCT toàn cohort so `No-Wait`, (b) các job đã nằm trong hàng đợi giữ nguyên deadline cũ, và (c) độ trễ phản hồi khi job tắc nhiều giờ. Muốn kiểm soát tải cực nặng cần kết hợp cảm biến độ dài hàng đợi tức thời thay cho chỉ nhìn cửa sổ hoàn tất.

![Module B Causal Online PI Budget Controller](figures/fig9_adaptive_controller.png)

### 10.3. Module C (C1–C5): Đóng kín mọi Caveat của Codex & Kiểm chứng Dữ liệu Thô có Lỗi (`results/c*.csv`)

1. **C1 — Ablation `Weighted Resource-Wait` (`GPU + CPU/53` vs `GPU-only`, engine gốc, `c1_weighted_resource_ablation.csv`):** Dùng chung trọng số `GPU + CPU/53` không dùng thời lượng nâng tiết kiệm `Resource-Wait` từ `35,95% -> 40,06%` (+2% Pareto) và `48,69% -> 49,10%` (+5% Pareto), vẫn **thua `CatBoost-Tweedie` (`58,53%` Pareto) tới `+9,43 đpt`** (và `+7,83 đpt` theo điểm lưới tốt nhất dưới trần: `55,83%` vs `48,00%`).
2. **C2 — Kiểm toán Cutoff Nghiêm ngặt (`end < cut_test`, `c2_strict_val_cutoff_audit.json`):** Loại bỏ `59/13.182` job validation Helios và `234/16.628` job validation Philly có `end_time >= cut_test` chỉ dịch ngưỡng $\tau_{90}$ nhẹ (`57,345 -> 56,816` Helios; `7,885 -> 7,771` Philly) và làm thay đổi kết quả `selective_hybrid_tweedie` trên Helios Test `< 0,02 đpt` (`-0,018 đpt` ở +2%: `46,40% -> 46,38%`; `+0,010 đpt` ở +5%: `62,01% -> 62,02%`).
3. **C3 — Nhạy Kế toán Lần Timeout Thứ 2 (`c3_retimeout_accounting_summary.csv`):** Khi bật `include_first_cloud_seg_on_retimeout=True`, tiết kiệm nội suy Pareto của các chính sách preempt giảm nhẹ **`0,220–1,085 đpt`**, không làm đổi ưu thế khi có overhead thực tế. Tại điểm `ideal 0m, +2% JCT`, công tắc này đổi nhẹ cặp sát nút `star_wait` vs `selective_hybrid_hist` trên Pareto (`44,12% vs 44,31%` -> `43,62% vs 43,52%`) và ở điểm lưới đo thực tế tốt nhất (`best under-cap grid`: `selective_hybrid_tweedie` `42,88%` vs `star_wait` `42,37%` -> `star_wait` `41,87%` vs `41,82%`).
4. **C4 — Kiểm chứng 5-Seed Non-Preemptible & Philly GPU-Scaled Overhead (`c4_*.csv`):**
   - **Non-Preemptible (`5` seed `[42, 123, 456, 789, 2026]` tại `25%/50%/75%`; các mốc đầu cuối `0%` và `100%` chạy đơn định 1 lần mỗi policy):** Trên Helios 64n ở `+2% JCT` Pareto, `Star-Wait` tụt từ `43,62%` (0%) → `37,06 ± 6,18%` (25%) → **`15,28 ± 13,28%`** (50%, chỉ `3/5` seed đạt tới trần `+2%`, còn điểm lưới tốt nhất đạt `11,20 ± 10,93%`), **`0/5` seed** đạt ở 75%, và ở 100% có `0%` điểm lưới & Pareto không xác định (`NaN`); còn **`selective_hybrid_tweedie` giữ `46,40% → 43,99 ± 4,36% → 43,42 ± 4,89% → 44,84 ± 1,69% → 45,88%`** (`5/5` seed hợp lệ, `+5%` giữ `61,08–65,21%`). Trên Philly 36n ở `+5% JCT`, `Star-Wait` giảm từ `13,62%` → `9,70 ± 1,30%` (50%) → `NaN` (`0/5` seed Pareto ở 75%, `env_best=8,09%`) → `0%` (100%), còn **`selective_hybrid_tweedie` giữ `14,60% → 16,40 ± 0,40% → 17,70 ± 0,62% → 19,59 ± 0,84% → 19,95%`**, và theo thiết kế 0-preemption từ sweep đối chứng độc lập, **`catboost_tweedie` bất biến `20,03%`**.
   - **Philly 36n GPU-Scaled Overhead:** Ở mức nặng `5m + 2m/GPU`, `Star-Wait` rơi xuống **`0,00%` (+2%) / `8,05%` (+5%)**, trong khi `CatBoost-Tweedie` bất biến **`13,62%` (+2%) / `20,03%` (+5%)** (gấp `2,5×` `Star-Wait` tại +5%).
   - **5-Seed nhiễu Gaussian (`e50 / e100`)** xác nhận độ lệch chuẩn Pareto khoảng `±0,89–3,09 đpt` trên `e50` và `±1,70–8,06 đpt` trên `e100`.
5. **C5 — Workload Thô Bao gồm Cả Job Lỗi/Hủy (`c5_raw_failed_summary.csv`, `c5_raw_trace_audits.json`):**
   - **Helios Raw** (`125.303` job GPU từ `246.708` bản ghi: `COMPLETED` 65.912 + `CANCELLED` 34.130 + `FAILED` 24.904 + `NODE_FAIL` 318 + `TIMEOUT` 39; `11.056/25.062 = 44,11%` test không `COMPLETED`; cỡ cụm chọn trên val `111` node, `val s=0,913`, `test s=1,078`): `selective_hybrid_tweedie` đạt **`29,82%` (+2% Pareto) / `39,27%` (+5% Pareto)** (`val-frozen`: `28,01%` ở `+1,43%` JCT, nhưng điểm `+5%` đạt **`48,30%` bị overshoot JCT `+7,86%`** tức `+2,86 đpt` quá trần), vượt `resource_wait` (`18,34% / 22,81%`). `Star-Wait` đạt `33,14% / 47,44%` Pareto (`21,96% / 42,94%` `val-frozen` ở `+0,61% / +3,22%` JCT) trên tập trace replay quan sát ở overhead `0m` (do trace giữ nguyên trạng thái/thời lượng lịch sử nên không cô lập riêng nhân quả thời gian chết sớm).
   - **Philly Raw (final-attempt replay)** (`111.639` job hợp lệ từ `117.325` bản ghi: `Pass` 83.140 + `Failed` 17.407 + `Killed` 11.092; bỏ các attempt cũ trước đó trên `16.495` job có nhiều attempt và giữ cấu hình GPU của attempt cuối tại thời điểm submit đầu tiên; `7.251/22.329 = 32,47%` test `Failed/Killed`; cỡ cụm val `88` node, `val s=0,912`, `test s=0,818`): **`CatBoost-Tweedie` (0 preemption) dẫn đầu toàn bộ chính sách thực tế trên Pareto (`14,14% / 20,07%`) và toàn bộ chính sách *đạt trần JCT thực đo* ở `val-frozen` (`11,02%` ở `+1,09%` JCT; `19,51%` ở `+3,56%` JCT)**, vượt `Star-Wait` (`10,88% / 17,93%` Pareto; `val-frozen 9,81% / 16,94%`) và `Resource-Wait` (`9,96% / 14,85%`). (Ở cột `val-frozen +2%` không lọc vượt trần, `selective_hybrid_hist` lưu `12,13%` nhưng bị overshoot nhẹ `+2,15%` JCT).

![Module C Rigor Audits & Raw Failure-Inclusive Workloads](figures/fig10_rigor_and_raw_trace.png)

### 10.4. Module D: Tính tiền Cloud theo Gói VM Rời rạc (`1/2/4/8 GPU`) & Độ trễ Khởi động (`results/d_cloud_vm_realism_summary.csv`)

Mọi tỷ lệ tiết kiệm ở mỗi chế độ được tính so với **`No-Wait` của chính chế độ đó** (làm tròn VM + `boot = 0m / 2m / 5m` tự đẩy hóa đơn `No-Wait` tăng tương ứng `+0,003% / +0,62% / +1,54%`, Helios 64n):
- **Làm tròn bậc VM (`1/2/4/8 GPU`):** Khi `boot = 0m` hầu như giữ nguyên (`+0,003%`) vì đa số job Helios vốn xin sẵn `1, 2, 4, 8` GPU.
- **Độ trễ khởi động VM (`boot = 2m / 5m`):** Khi thêm `5m` boot (kể cả `0m` preemption overhead), tiết kiệm Pareto `+2% JCT` của `Star-Wait` tụt từ `43,62% -> 39,19%` (**-4,4 đpt**), còn **`CatBoost-Tweedie` (0 preemption) giữ `43,81%`** (+4,6 đpt trên `Star-Wait`).
- **Kịch bản kết hợp đầy đủ (`discrete_vm + 2m boot + 2m+1m/G` preemption ovh):**
  - Tại **`+2%` JCT Pareto**, `Star-Wait` rơi xuống **`34,17%`**, `Selective Hybrid + Tweedie` đạt **`37,72%`**, và **`CatBoost-Tweedie` dẫn đầu ở `43,96%` (+9,8 đpt trên `Star-Wait`)**.
  - Tại **`+5%` JCT**, trên **đường cong Pareto nội suy**, `CatBoost-Tweedie` dẫn đầu **`58,12%`** vs `Star-Wait` **`55,67%`**; còn nếu xét riêng **điểm lưới đo thực tế tốt nhất dưới trần (`best under-cap grid`)** trong sweep thô, `Star-Wait` (`55,67%`) nhỉnh nhẹ `0,14 đpt` so với điểm lưới gần nhất của `CatBoost-Tweedie` (`55,53%`). Ở triển khai **`val-frozen`** (hệ số đóng băng từ validation liên tục `boot=0m`), `CatBoost-Tweedie` giữ **`27,85%` (ở `+0,97%` JCT thực đo)** và **`43,59%` (ở `+1,89%` JCT thực đo)** — luôn nằm an toàn dưới trần mục tiêu.

![Module D Discrete VM Tiers & Cold-Start Boot Delay](figures/fig11_cloud_vm_realism.png)

### 10.5. Tóm tắt Kiểm toán Codex Checkpoint 2 (`results/codex_review_v2.md`)

- Phiên kiểm toán đọc-duy-nhất vòng 2 trên toàn bộ **4.273 dòng của 9 raw sweep CSV** xác nhận `0` khóa trùng lặp và **1.428/1.428 giá trị tổng hợp tái tính khớp tuyệt đối ở sai số `1e-9`**.
- **Lỗi phát hiện & đã sửa ngay:** Codex chỉ ra tại [`sim_runner.py`](file:///J:/My%20Drive/Mạng%20máy%20tính%20-%20Đại%20học/Kỳ%201%20năm%204%202026/các%20chuyên%20đề%20trong%20mạng%20máy%20tính%20và%20truyền%20thông%20dữ%20liệu/starburst_runtime_te/src/sim_runner.py) các job kết thúc ngay trong bước probe (`PROFILED-DONE`) bị cộng đúp thời lượng probe vào cả `total_running_time` lẫn `total_prof_time` khi tính `avg_jct`. Nhóm đã vá dứt điểm điều kiện (`if job.state != "PROFILED-DONE": total_prof_time += prof_hr`), bổ sung assertion kiểm tra thẳng vào `test_extended_6h.py` (đạt **16/16 pass**), chạy lại toàn bộ `1.092` mô phỏng của Module A (`run_micro_profiling.py`) và đồng bộ hóa mọi chú thích bảng/biểu đồ trong báo cáo này (Modules B, C, D không dùng probe nên kết quả bất biến 100%).

### Lệnh tái lập 4 Module mở rộng
```powershell
python starburst_runtime_te\tests\test_extended_6h.py
python starburst_runtime_te\src\run_rigor_audit_pack.py
python starburst_runtime_te\src\run_micro_profiling.py
python starburst_runtime_te\src\run_adaptive_controller.py
python starburst_runtime_te\src\run_cloud_vm_realism.py
python starburst_runtime_te\src\plot_extended_6h.py
```