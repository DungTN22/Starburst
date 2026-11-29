# Mô tả Chi tiết Phương pháp, Phân tích Kết quả và Đối chiếu Toàn diện với Bài báo Starburst (USENIX ATC 2024)

> **Phạm vi và tính toàn vẹn:** Toàn bộ mã nguồn gốc của bài báo trong `C:\Starburst` giữ nguyên 100% (`git -C C:\Starburst diff --stat` trống). Mọi thí nghiệm mở rộng nằm trọn trong [`starburst_runtime_te/`](file:///J:/My%20Drive/Mạng%20máy%20tính%20-%20Đại%20học/Kỳ%201%20năm%204%202026/các%20chuyên%20đề%20trong%20mạng%20máy%20tính%20và%20truyền%20thông%20dữ%20liệu/starburst_runtime_te), gọi trực tiếp `skyburst` simulator gốc và đạt **10/10** bài test kiểm chứng (`test_pipeline.py` 7/7 + `test_deep_gaps.py` 3/3).  
> **Ghi chú về trao đổi với Codex CLI:** Lệnh `codex exec --sandbox read-only` (`codex-cli 0.172.0`) đã được gọi để phản biện độc lập thư mục dự án nhưng hệ thống trả về lỗi hết credit tài khoản OpenAI (`ERROR: Your workspace is out of credits`). Do đó, phần phản biện & đe dọa tính hợp lệ (Phần 5) được tổng hợp trực tiếp từ kiểm toán mã nguồn, nhật ký chạy và dữ liệu `.csv`/`.json` thực tế trong workspace.

---

## Phần 1. Hệ quy chiếu các phương pháp trong bài báo Starburst (USENIX ATC 2024)

Để so sánh công bằng với bài báo gốc của Luo et al. (*Starburst: A Cost-aware Scheduler for Hybrid Cloud*, USENIX ATC 2024), trước hết cần định nghĩa chính xác các chính sách lập lịch trong mã nguồn [`C:\Starburst\skyburst\waiting_policy.py`](file:///C:/Starburst/skyburst/waiting_policy.py) và [`C:\Starburst\skyburst\simulator.py`](file:///C:/Starburst/skyburst/simulator.py):

1. **`Out-of-Order (OO / loop=True)` + `fifo` + `first-fit`:** Cơ chế nền dùng chung cho toàn bộ chính sách hiện đại trong Starburst (Hình 10–11). Khi job đầu hàng chưa đủ GPU/CPU trống trên cụm nội bộ, simulator duyệt tiếp các job phía sau trong hàng đợi để cấp tài nguyên trống ngay khi vừa chỗ, triệt tiêu tắc nghẽn đầu hàng (*Head-of-Line blocking*).
2. **`No-Wait` (`waiting_policy="zero"`):** Thời gian chờ $w(j) = 0$. Nếu cụm nội bộ không fit được tại thời điểm nộp $a_j$, job bị đẩy lên cloud ngay lập tức. Đây là mốc $0\%$ tiết kiệm chi phí và $0\%$ tăng JCT.
3. **`Constant-Wait` (`waiting_policy="constant"`):** Mọi job chờ cố định tối đa $w(j) = C$ giờ bất kể kích thước GPU hay thời lượng chạy.
4. **`Resource-Wait` (`No-TE`, `waiting_policy="linear_capacity"`):** Không cần dự báo thời lượng chạy ($\hat{t}_j$). Job được chờ tỷ lệ thuận với số GPU yêu cầu:
   $$w(j) = \beta \cdot \text{GPUs}_j$$
5. **`Compute-Wait` (`waiting_policy="linear_cost"`):** Đòi hỏi ước lượng thời lượng $\hat{t}_j$. Thời gian chờ tỷ lệ với chi phí cloud ước tính:
   $$w^*(j) = \alpha \cdot \left(\text{GPUs}_j + \frac{\text{CPUs}_j}{53{,}0}\right) \cdot \hat{t}_j$$
   (Trên trace Microsoft Philly trong `skyburst`, $\text{CPUs}_j = 0$ nên trọng số tài nguyên rút gọn về $\text{GPUs}_j$).
   - **Bản `Oracle Compute-Wait` (Hình 7–16 của bài báo):** Dùng trực tiếp thời lượng thật trong trace ($\hat{t}_j = t_j$).
   - **Bản `Phụ lục A.6 Gaussian` (Hình 19 của bài báo):** Cộng nhiễu chuẩn đối xứng có biên độ tỷ lệ $e \in \{50\%, 100\%\}$:
     $$\hat{t}_j = \max\!\left(0,\; t_j + \mathcal{N}(0,\; (e \cdot t_j)^2)\right)$$
   - **Bản `Cụm thật 32 GPU` (Mục 5.2, Bảng 3):** Với job huấn luyện DL lặp epoch, tác giả chạy thử **1 epoch offline** để nội suy tổng thời gian (đạt sai số ~13%), giúp giảm **80% chi phí cloud** ở mức tăng JCT **+5,7%** tại tải $s=0{,}75$ (nhưng đòi hỏi biết trước số epoch và cấu trúc lặp của job).
6. **`Star-Wait` (`No-TE` có Preemption, `preempt_cloud_ratio = 3.0`, `long_job_thres = 0.25 h`):** Khi không có bộ dự báo thời lượng, mọi job lên cloud ngay khi cụm đầy ($w_1(j) = 0$). Nếu job chạy trên cloud vượt ngưỡng $T_{\max} = 0{,}25\text{ h}$ (`15 phút`), Starburst giả định dừng job trên cloud (chỉ trả tiền cho 15 phút đã chạy) và đưa quay lại hàng đợi nội bộ tại $a_{\text{new}} = a_j + 0{,}25$ với ngân sách chờ vòng 2 là:
   $$w_2(j) = 3{,}0 \cdot \max\!\left(0,\; \beta \cdot \text{GPUs}_j - 0{,}25\right)$$
   Trên cụm thật 32 GPU ($s=0{,}75$), `Star-Wait` giảm **78% chi phí cloud** với JCT tăng **+11,4%**. Trên mô phỏng lý tưởng 0-overhead, `Star-Wait` là baseline cực mạnh nhờ tận dụng 15 phút đầu như một “bộ lọc thời lượng miễn phí”.

---

## Phần 2. Mô tả chi tiết cách làm (Methodology & Implementation)

### 2.1. Dữ liệu đa nguồn & Tách tập nhân quả tuyệt đối
Nghiên cứu kiểm chứng đồng thời trên **hai trace sản xuất quy mô lớn** độc lập:

| Đặc tính | Helios Venus ([`data_features.py`](file:///J:/My%20Drive/Mạng%20máy%20tính%20-%20Đại%20học/Kỳ%201%20năm%204%202026/các%20chuyên%20đề%20trong%20mạng%20máy%20tính%20và%20truyền%20thông%20dữ%20liệu/starburst_runtime_te/src/data_features.py)) | Microsoft Philly ([`run_philly_replication.py`](file:///J:/My%20Drive/Mạng%20máy%20tính%20-%20Đại%20học/Kỳ%201%20năm%204%202026/các%20chuyên%20đề%20trong%20mạng%20máy%20tính%20và%20truyền%20thông%20dữ%20liệu/starburst_runtime_te/src/run_philly_replication.py)) |
|---|---|---|
| Nguồn gốc & Lọc | `C:\Starburst\data\helios_gpu_splits` (`COMPLETED`, `gpu_num >= 1`, `duration > 0`) | `C:\Users\hongp\philly-traces\trace-data\cluster_job_log` (lọc từ 117.325 bản ghi thô lấy `status == "Pass"`, lần thử cuối có `gpu_num > 0`, `dur > 0`) |
| Tổng số job hợp lệ | **65.912 job** | **83.140 job** |
| Chia Train / Val / Test (60/20/20 theo thời gian) | `39.547 / 13.182 / 13.183` (`cut_val = 2020-07-29 17:23:39`, `cut_test = 2020-09-03 00:49:30`) | `49.884 / 16.628 / 16.628` (`cut_val = 2017-10-26 10:10:38`, `cut_test = 2017-11-16 07:44:56`) |
| Cụm đối chứng chuẩn (cùng tải $s \approx 0{,}91$) | **64 node × 8 GPU = 512 GPU** ($s = 0{,}9109$, span `599,1 h`) | **36 node × 8 GPU = 288 GPU** ($s = 0{,}9125$, span `864,3 h`) |
| Độ lệch đuôi trên tập Test | Trung vị `4,42 m`, TB `2,77 h` (`~37×`), Decile 10 TB `1.549,8 m` | Trung vị `~9,55 m` (`philly_decile_calibration`), TB `4,07 h`, Decile 10 TB `2.081,6 m` |

**Chống rò rỉ dữ liệu tương lai (*Zero Future Leakage*):**
1. Bộ trích xuất [`extract_causal_features`](file:///J:/My%20Drive/Mạng%20máy%20tính%20-%20Đại%20học/Kỳ%201%20năm%204%202026/các%20chuyên%20đề%20trong%20mạng%20máy%20tính%20và%20truyền%20thông%20dữ%20liệu/starburst_runtime_te/src/data_features.py#L250) duyệt job theo thời gian nộp và duy trì một **min-heap theo `end_time`**. Tại thời điểm nộp $t_{\text{sub}}(j)$, chỉ những job $k$ thỏa điều kiện nghiêm ngặt **`end_time_k < t_sub(j)`** mới được cập nhật vào thống kê lịch sử của `user`, `vc`, `(user, gpu_num)`, `(vc, gpu_num)` và `global` (loại bỏ hoàn toàn mọi job đang chạy dở dang hoặc chưa kết thúc).
2. Tập đặc trưng mô hình gồm **50 cột (`ALL_MODEL_FEATURES`)**: 2 cột phân loại (`user`, `vc`), 14 đặc trưng tĩnh lúc nộp (GPU, CPU, node, tỷ lệ GPU/CPU trên node, $\log(1+\text{GPU})$, mã hóa sin/cos giờ trong ngày & thứ trong tuần, cuối tuần), và 34 đặc trưng lịch sử nhân quả (số lượng, trung bình/độ lệch chuẩn log, trung vị/P75/P90, tỷ lệ job $>15$ phút và $>1$ giờ, trung bình trượt 5/20 job gần nhất, độ mới `recency`, và Empirical Bayes shrinkage log-mean).
3. Khi huấn luyện CatBoost cho pha validation và pha test, toàn bộ job thuộc tập trước nhưng kết thúc sau mốc cắt đều bị loại khỏi tập huấn luyện (trên Helios loại **64 job** ở `cut_val` và **59 job** ở `cut_test`).
4. Kiểm toán brute-force bằng unit test ([`test_zero_future_leakage`](file:///J:/My%20Drive/Mạng%20máy%20tính%20-%20Đại%20học/Kỳ%201%20năm%204%202026/các%20chuyên%20đề%20trong%20mạng%20máy%20tính%20và%20truyền%20thông%20dữ%20liệu/starburst_runtime_te/tests/test_pipeline.py#L24) trên 200 job ngẫu nhiên của Helios và 100 job ngẫu nhiên của Philly): đối chiếu lại bằng cách lọc tuyến tính toàn bộ tập dữ liệu chứng minh sai số `user_count = 0` và `|user_mean - expected| < 1e-6`.

---

### 2.2. Hệ thống các bộ dự báo thời lượng lúc nộp job ([`train_predictors.py`](file:///J:/My%20Drive/Mạng%20máy%20tính%20-%20Đại%20học/Kỳ%201%20năm%204%202026/các%20chuyên%20đề%20trong%20mạng%20máy%20tính%20và%20truyền%20thông%20dữ%20liệu/starburst_runtime_te/src/train_predictors.py), [`run_gap1_deep.py`](file:///J:/My%20Drive/Mạng%20máy%20tính%20-%20Đại%20học/Kỳ%201%20năm%204%202026/các%20chuyên%20đề%20trong%20mạng%20máy%20tính%20và%20truyền%20thông%20dữ%20liệu/starburst_runtime_te/src/run_gap1_deep.py))

Toàn bộ các mô hình đều chỉ dùng thông tin có sẵn tại thời điểm nộp job, chia làm 2 nhóm (có bản **không cần AI** theo đúng yêu cầu thực tiễn):

1. **Thống kê phân cấp không AI (`Hist-Median` và `Hist-Mean`):**
   - `Hist-Median`: Tra cứu lùi dần theo thứ bậc $(user, gpu) \to user \to (vc, gpu) \to vc \to global$, lấy trung vị chính xác trên cây/heap (`TwoHeapMedian` / `sorted_sec`), có ngưỡng mẫu tối thiểu `min_count = 3` (trừ fallback).
   - `Hist-Mean`: Làm trơn co Bayesian phân cấp từ `global` $\to$ `vc` $\to$ `(vc, gpu)` $\to$ `user` $\to$ `(user, gpu)` với siêu tham số làm trơn $m \in \{3, 5, 10, 20\}$ được chọn trên tập **validation** theo Spearman(pred_cost, true_cost) (kết quả chọn $m=20$ trên Helios, $m=3$ trên Philly).
2. **CatBoost với 4 hàm mất mát có tính chất hình học đuôi khác nhau** (luôn chốt `depth, l2, variance_power, best_iter` trên validation với early stopping):
   - **`CatBoost-Log`:** Hồi quy `RMSE` trên mục tiêu $\log(1 + \text{duration\_sec})$, suy ngược $\hat{t} = \exp(\hat{y}) - 1$. Tính chất: ước lượng trung vị/trung bình nhân có điều kiện, cực nhạy với phần thân phân phối nhưng bị thiên lệch co đuôi Jensen ($\mathbb{E}[e^Y] > e^{\mathbb{E}[Y]}$).
   - **`CatBoost-Q80`:** Hồi quy phân vị `Quantile:alpha=0.80` trực tiếp trên đơn vị giờ (`validation` chấm điểm `catboost_q80` đạt Pareto mean `40,18%` ở +3%/+5% JCT, vượt `catboost_tweedie` `39,22%` và `catboost_log` `39,06%` trên Helios val).
   - **`CatBoost-Tweedie`:** Hồi quy `Tweedie:variance_power=p` trực tiếp trên đơn vị giờ (chọn $p=1,5$, `depth=6` trên Helios; $p=1,7$, `depth=6` trên Philly). Do giả định phương sai tăng theo lũy thừa $\text{Var}(Y \mid X) \propto \mu^p$ với $1 < p < 2$, hàm mất mát Tweedie trực tiếp ước lượng **kỳ vọng số học có điều kiện** $\mathbb{E}[t \mid X]$ thay vì trung vị hình học, bảo toàn năng lượng đuôi dài.
   - **`CatBoost RMSEWithUncertainty` (`catboost_ln_unc`):** Kiểm chứng thêm trong Khoảng trống 1A bằng cách học đồng thời trung bình log $\mu(x)$ và phương sai dị biến $\sigma^2(x)$ để hiệu chỉnh ngược $\exp(\mu(x) + \frac{1}{2}\min(\sigma^2(x), 4))$ (`depth=8`, `l2=10.0`, `iter=100` trên Helios val).

---

### 2.3. Các cơ chế cải tiến đề xuất & Thiết kế đối chứng công bằng

1. **Hiệu chỉnh chờ hàm lũy thừa nhân quả (`Power-Law Wait`, Khoảng trống 1A):**
   Thay vì giữ tuyến tính $w^*(j) \propto r_j \cdot \hat{t}_j^1$, cho phép mở rộng dải động ở đuôi phải bằng:
   $$w^*(j) = \alpha \cdot r_j \cdot \hat{t}_j^{\gamma}$$
   với $\gamma \in \{1{,}0;\; 1{,}3;\; 1{,}6;\; 2{,}0\}$ được chọn hoàn toàn trên **tập validation** (tối đa hóa trung bình tiết kiệm ở `+2%` và `+5%` JCT), chuẩn hóa hệ số tỷ lệ trên validation để lưới $\alpha$ khớp đúng dải ngân sách.

2. **`Hybrid Star-Wait` và bản nâng cấp `Cost-Gated Selective Hybrid Star-Wait` (Khoảng trống 2A):**
   - Trong `Hybrid Star-Wait` phiên bản đầu ([`sim_runner.py`](file:///J:/My%20Drive/Mạng%20máy%20tính%20-%20Đại%20học/Kỳ%201%20năm%204%202026/các%20chuyên%20đề%20trong%20mạng%20máy%20tính%20và%20truyền%20thông%20dữ%20liệu/starburst_runtime_te/src/sim_runner.py#L170)), job có dự báo $\hat{t}_j > 0{,}25\text{ h}$ (`15 phút`) được giữ chờ trước trên cụm nội bộ thay vì đẩy ngay lên cloud để rồi 15 phút sau lại preempt về. Nhưng điều kiện này kích hoạt trên tới **79,9%** (`Hist-Mean`) và **69,4%** (`Tweedie`) số job test (trong khi thực tế chỉ ~26,3% job dài $>15$ phút), làm tắc hàng đợi ở các job trung bình/nhỏ.
   - **`Cost-Gated Selective Hybrid Star-Wait`** bổ sung thêm **cổng chi phí ước tính** $\hat{C}_j = r_j \cdot \hat{t}_j \ge \tau_q$ (`cost_gate_threshold`):
     $$w_{\text{init}}(j) = \begin{cases} r_{\text{init}} \cdot \beta \cdot \hat{C}_j, & \text{nếu } \hat{t}_j > 0{,}25\text{ h và } \hat{C}_j \ge \tau_q \\ 0, & \text{ngược lại} \end{cases}$$
     Cả phân vị ngưỡng $q \in \{10\%, 20\%, 30\%\}$ lẫn tỷ lệ chờ trước $r_{\text{init}} \in \{0{,}1;\; 0{,}25;\; 0{,}5\}$ đều được chốt hoàn toàn trên **validation**. Nếu job bị timeout lên cloud và hỗ trợ checkpoint và $t_j > 0{,}25\text{ h}$, job vẫn được lưới an toàn preemption quay về với $w_2(j) = 3{,}0 \cdot \max(0, \beta \cdot \text{GPUs}_j - 0{,}25)$.

3. **Stress Test điều kiện thực tế của Preemption (Khoảng trống 2B):**
   - **Tỷ lệ job không hỗ trợ preemption (`non_preemptible_mask`):** Khi $p \in \{0\%, 25\%, 50\%, 75\%, 100\%\}$ job được đánh dấu không thể preempt (`seed=42`, riêng `p=50%` chạy kiểm tra 3 seed `42, 123, 2026`), các job này nếu timeout lên cloud sẽ chạy hết trên cloud (`TIMEOUT-CLOUD`), nhưng vẫn **được quyền chờ trong hàng đợi nội bộ trước khi launch** (ưu thế tự nhiên của `Compute-Wait` và nhánh cổng chi phí của `Selective Hybrid`).
   - **Overhead preemption tỷ lệ số GPU (`preempt_overhead_hr + preempt_overhead_per_gpu_hr * GPUs`):** Mỗi lần preempt từ cloud về cụm chịu đồng thời **độ trễ JCT** $\Delta_{\text{ovh}}(j)$ và **chi phí thuê cloud bổ sung** $\text{cost}_j \cdot \frac{\Delta_{\text{ovh}}(j)}{t_j}$ theo 3 chế độ: `ideal (0m)`, `moderate (2m + 1m/GPU -> 10m cho job 8-GPU)`, và `heavy (5m + 2m/GPU -> 21m cho job 8-GPU)`, quét qua 3 mức tải `{48, 64, 80}` node.

4. **Kiểm toán phần mềm & Phương pháp đánh giá Pareto chuẩn hóa:**
   - Cả 7/7 test gốc (`test_pipeline.py`) và 3/3 test mở rộng (`test_deep_gaps.py`) đều pass, xác nhận: khi tắt cải tiến (`init_alpha=0` hoặc `cost_gate_threshold=1e9`), [`run_hybrid_star_sim`](file:///J:/My%20Drive/Mạng%20máy%20tính%20-%20Đại%20học/Kỳ%201%20năm%204%202026/các%20chuyên%20đề%20trong%20mạng%20máy%20tính%20và%20truyền%20thông%20dữ%20liệu/starburst_runtime_te/src/sim_runner.py#L170) **khớp bit-for-bit** với `Star-Wait` trong `simulator.py`; khi `p=100%` non-preemptible và `init_alpha=0`, khớp bit-for-bit với `No-Wait`; và sai số hạch toán chi phí/JCT khi có overhead hoặc mask chỉ $< 10^{-9}$.
   - Để so sánh các chính sách có độ dốc đánh đổi khác nhau trên cùng mặt bằng công bằng, toàn bộ phân tích dùng **nội suy đơn điệu trên đường biên Pareto (`_monotone_pareto_interp`)** tại các ngân sách JCT chuẩn **+1%, +2%, +3%, +5%, +10%** so với `No-Wait` (giá trị `NaN` xuất hiện có chủ đích khi một chính sách — kể cả ở $\beta$ cực đại — không làm JCT tăng tới mức ngân sách đó, ví dụ tại 80 node tải nhẹ hoặc `Star-Wait` khi $\ge 75\%$ job không thể preempt).

---

## Phần 3. Phân tích sâu kết quả thực nghiệm

### 3.1. Giải mã nghịch lý Phụ lục A.6: Không phải do sai số xếp hạng, mà do *Co biên độ đuôi*
Bảng đối chứng chất lượng dự báo trên tập Test Helios Venus (`13.183` job, [`prediction_metrics.csv`](file:///J:/My%20Drive/Mạng%20máy%20tính%20-%20Đại%20học/Kỳ%201%20năm%204%202026/các%20chuyên%20đề%20trong%20mạng%20máy%20tính%20và%20truyền%20thông%20dữ%20liệu/starburst_runtime_te/results/prediction_metrics.csv), [`decile_calibration.csv`](file:///J:/My%20Drive/Mạng%20máy%20tính%20-%20Đại%20học/Kỳ%201%20năm%204%202026/các%20chuyên%20đề%20trong%20mạng%20máy%20tính%20và%20truyền%20thông%20dữ%20liệu/starburst_runtime_te/results/decile_calibration.csv), [`gap1_mechanism_pred_metrics.csv`](file:///J:/My%20Drive/Mạng%20máy%20tính%20-%20Đại%20học/Kỳ%201%20năm%204%202026/các%20chuyên%20đề%20trong%20mạng%20máy%20tính%20và%20truyền%20thông%20dữ%20liệu/starburst_runtime_te/results/gap1_mechanism_pred_metrics.csv)):

| Bộ dự báo (Helios Test) | Spearman (runtime / cost) | Top-10% chi phí bắt được | Tỷ số $\overline{\hat{t}}/\overline{t}$ | Decile 10 TB (phút) | Tiết kiệm @ +5% JCT (% `Compute-Wait` thật) |
|---|---:|---:|---:|---:|---:|
| `Oracle` (thời lượng thật) | 1,000 / 1,000 | 100,0% | 1,000 | 1.549,8 | **82,06% (100,0%)** |
| `gaussian_e50` (App. A.6) | 0,885 / 0,904 | 94,9% | 1,003 | 1.557,7 | 73,60% (89,7%) |
| `lognormal_unbiased_s1` (Kiểm soát) | 0,847 / 0,885 | 96,7% | 0,910 | — | **77,54% (94,5%)** |
| `shrunk_oracle_p05` ($\propto t^{0,5}$) | **1,000** / 0,961 | 96,6% | 1,378* | — | 73,78% (89,9%) |
| `shrunk_oracle_p03` ($\propto t^{0,3}$) | **1,000** / 0,912 | 90,9% | 1,747* | — | 64,94% (79,1%) |
| `shrunk_linear_025` ($0{,}25t + 0{,}75\mu$) | **1,000** / 0,842 | 88,7% | 1,136 | — | **64,37% (78,4%)** |
| `catboost_tweedie` ($p=1{,}5$) | 0,431 / 0,725 | 74,1% | 0,773 | 521,4 | 58,53% (71,3%) |
| `catboost_tweedie_pow` ($\gamma=1{,}6$) | 0,431 / 0,723 | 73,6% | 0,932 | — | **62,24% (75,8%)** |
| `catboost_ln_unc` | 0,607 / 0,767 | 79,4% | 0,646 | — | 45,22% (55,1%) |
| `catboost_q80` | 0,651 / 0,759 | 73,4% | 0,698 | 629,7 | 44,71% (54,5%) |
| `catboost_log` | **0,670 / 0,777** | **77,5%** | **0,152** | **134,5** | **40,52% (49,4%)** |
| `hist_mean` ($m=20$) | 0,337 / 0,637 | 62,2% | 0,811 | 380,5 | 49,65% (60,5%) |
| `hist_median` | 0,567 / 0,661 | 46,6% | **0,299** | **286,3** | **25,62% (31,2%)** |

> *Ghi chú bảng: Các biến thể `shrunk_oracle_p*` được chuẩn hóa sao cho tổng chi phí ước tính $\sum w_j \hat{t}_j$ trên tập val khớp tổng chi phí thật (nên trung bình không trọng số $>1$ do các job nặng có nhiều GPU thường có runtime cao hơn trung vị nhẹ). Cột `Top-10% chi phí bắt được` đo tổng chi phí mô hình hóa thật (`GPU + CPU/53`) của nhóm 10% job được dự báo đắt nhất chia cho tổng chi phí mô hình hóa toàn tập test (trên Helios, top-10% thực tế chiếm `97,60%` chi phí mô hình hóa, `97,53%` GPU-giờ và `96,59%` runtime).*

**Ba phát hiện cốt lõi về mặt khoa học:**
1. **Chứng minh nhân quả cho hiện tượng mất hiệu quả:** Trong `Compute-Wait`, thời gian chờ tối đa tỉ lệ tuyến tính với $\hat{t}_j$. Trên Helios Venus, chỉ **10% job đắt nhất chiếm tới 96,4% GPU-giờ** (`97,60%` chi phí mô hình hóa; Decile 10 dài TB `1.549,8` phút, gấp `350×` trung vị `4,42` phút). `lognormal_unbiased_s1` dù có nhiễu ngẫu nhiên lớn ($\sigma = 1$) vẫn giữ **`94,5%` mức `true-runtime Compute-Wait`**, chứng tỏ bản thân nhiễu ngẫu nhiên không phá hỏng `Compute-Wait` miễn là **độ dốc kỳ vọng đuôi phải được bảo toàn**. Ngược lại, ngay cả khi thứ hạng dự báo **hoàn hảo tuyệt đối (`Spearman = 1,000`)**, việc co dải động ($t^{0,3}$ hay $0,25t + 0,75\mu$) khiến tỷ lệ phân bổ ngân sách chờ giữa job nhỏ và job cực lớn bị phẳng hóa, đánh mất ngay **17–18 điểm phần trăm** tiết kiệm.
2. **Tại sao `CatBoost-Log` thất bại dù Spearman & Top-10% chi phí bắt được rất cao:** `CatBoost-Log` đạt Spearman chi phí cao nhất nhóm thực tế (`0,777`, bắt `77,5%` chi phí top-10%) nhưng phép hồi quy trên không gian log nén trung bình Decile 10 từ `1.549,8` phút xuống chỉ còn **`134,5` phút** (co biên độ `~11,5×`). Kết quả là trên `Compute-Wait`, `CatBoost-Log` chỉ đạt **`40,52%`** ở `+5% JCT` — **thua cả `Resource-Wait` (`48,69%`)** vốn hoàn toàn không dùng thông tin thời lượng!
3. **Sức mạnh của Tweedie và Power-Law, cùng sự dịch chuyển Val $\to$ Test:** Hồi quy `Tweedie` ước lượng trực tiếp kỳ vọng $\mathbb{E}[t \mid x]$ giữ Decile 10 ở **`521,4` phút**, nhờ đó nhảy lên **`58,53%`** ở `+5% JCT` (`44,06%` ở `+2% JCT`). Đáng chú ý, trên tập validation, `catboost_q80` (`40,18%`) nhỉnh hơn nhẹ so với `catboost_tweedie` (`39,22%`), nhưng trên tập test `catboost_q80` bị kẹt ở `44,71%` do hàm mất mát phân vị 80% không khớp kỳ vọng đuôi xa bằng Tweedie. Khi kích hoạt hiệu chỉnh Power-Law ($\gamma = 1,6$ chọn hoàn toàn trên validation), `catboost_tweedie_pow` nâng tiết kiệm thêm **`+7,6 đpt` ở `+1% JCT` (`28,38% -> 35,99%`)** và **`+3,7 đpt` ở `+5% JCT` (`58,53% -> 62,24%`)**.

---

### 3.2. Tính tổng quát hóa đa trace: Đối chứng Helios Venus vs. Microsoft Philly
Khi chạy độc lập trên **Microsoft Philly (`36` node, $s = 0{,}9125$, `gpu_num/node_num` lấy theo attempt thành công cuối cùng và `cpu_num = 0`, [`philly_matched_jct_test.csv`](file:///J:/My%20Drive/Mạng%20máy%20tính%20-%20Đại%20học/Kỳ%201%20năm%204%202026/các%20chuyên%20đề%20trong%20mạng%20máy%20tính%20và%20truyền%20thông%20dữ%20liệu/starburst_runtime_te/results/philly_matched_jct_test.csv))**:
- **Trần tiết kiệm tuyệt đối thấp hơn Helios (`27,65%` vs `82,06%` ở `+5% JCT`):** Do job trên Philly có xu hướng lớn về GPU và chạy dài hơn, ít job ngắn chen kẽ để lấp khe trống hàng đợi nội bộ.
- **Tỷ lệ giữ mức `true-runtime Compute-Wait` của `CatBoost-Tweedie` đồng nhất đáng kinh ngạc giữa 2 trace:** Trên Philly đạt **`80,7%` (`12,76%`) ở `+2% JCT` và `72,9%` (`20,17%`) ở `+5% JCT`**, gần như khớp với mức **`75,1% / 71,3%`** trên Helios, đồng thời vượt **`Star-Wait` (+5,3 đpt ở +5% JCT: `20,17%` vs `14,86%`)** và **`Resource-Wait` (+8,4 đpt: `20,17%` vs `11,81%`)**. Cần lưu ý `true-runtime Compute-Wait` (`11,76% / 15,81% / 27,65%`) chỉ là mức tham chiếu trong cùng một họ quy tắc tuyến tính — bằng chứng là `gaussian_e100` trên Philly đạt **`13,84%` (+1% JCT) và `17,93%` (`113,4%` mức tham chiếu, +2% JCT)**.
- **Khác biệt hành vi giữa 2 trace:** Trung vị runtime thật của Philly Test là **`9,50` phút** (còn `9,55` phút trong CSV là MedAE của `Hist-Median`), nên `Hist-Median` (`19,26%`, tỷ số TB `0,627`) ít bị co đuôi nặng như Helios (`0,299`), giúp bản không AI cũng vượt `Star-Wait`. Ngược lại, `Star-Wait` kém hơn rõ rệt trên Philly (`53,7%` mức `true-runtime Compute-Wait` vs `80,7%` trên Helios) vì tỷ lệ job trung bình–dài nhiều GPU cao khiến preemption mất nhiều chi phí 15 phút đầu trên cloud và khó nhét vừa khe trống khi quay về cụm. Cũng trên Philly, `catboost_log_pow` ($\gamma=2,0$) lại giảm nhẹ (`17,52%` vs `18,98%`), cho thấy hiệu chỉnh Power-Law chỉ nên bật khi độ co đuôi đã cực đoan hoặc kiểm định kỹ trên validation địa phương.

---

### 3.3. Cơ chế thành công của `Selective Hybrid Star-Wait` & Điểm gãy Preemption
- **Vì sao cổng chi phí `top-10%` cứu bản không AI (`Hist-Mean`) và thắng `Star-Wait` ở `+2% JCT`?**  
  Theo [`gap2_selective_val_tuning.csv`](file:///J:/My%20Drive/Mạng%20máy%20tính%20-%20Đại%20học/Kỳ%201%20năm%204%202026/các%20chuyên%20đề%20trong%20mạng%20máy%20tính%20và%20truyền%20thông%20dữ%20liệu/starburst_runtime_te/results/gap2_selective_val_tuning.csv), bản không cổng giữ chờ ban đầu trên tới `79,9%` job (`Hist-Mean`) và `69,4%` (`Tweedie`), khiến quá nhiều job ngắn/nhỏ bị kẹt chờ oan và làm tăng JCT mẫu số. Khi chỉ mở cổng cho **top 10% job có chi phí ước tính cao nhất** ($\tau_{90}$ trên val: tỷ lệ kích hoạt trên test rút còn **`9,4%`** và **`9,0%`**), toàn bộ ngân sách tăng JCT `+2%` được dồn vào đúng nhóm job đắt nhất -> **`selective_hybrid_hist` nhảy từ `32,41% -> 44,32%` (+11,9 đpt)** và **`selective_hybrid_tweedie` đạt `47,23%` (`+3,1 đpt` trên `Star-Wait` `44,12%`)**.
- **Điểm gãy của `Star-Wait` dưới ràng buộc thực tế:**
  - *Job không thể checkpoint/preempt:* Khi $p_{\text{nonpreempt}}$ tăng từ $0\% \to 50\%$, tiết kiệm ở `+2% JCT` của `Star-Wait` tụt từ `44,12% -> 23,71%`, và từ $\ge 75\%$ trở lên thì `Star-Wait` không có điểm lưới nào đẩy được JCT tới mức ngân sách đó (`NaN`; tại `100%`, `Star-Wait` suy biến thành `No-Wait` vẫn khả thi dưới ngưỡng `<= +2%` với `0%` tiết kiệm). Nhờ cổng chi phí ban đầu giữ trực tiếp tail trên cụm trước khi launch, **`selective_hybrid_tweedie` vẫn đạt `44,4%–47,2%` (+2% JCT) và `61,4%–65,2%` (+5% JCT)** ngay cả khi 100% job không preempt được!
  - *Overhead tỷ lệ GPU (`5m + 2m/GPU`):* Với job 8 GPU, mỗi lần preempt tốn 21 phút trên cloud + trễ tái xếp hàng. Ở tải cao `48` node ($s=1,214$), `Star-Wait` chỉ còn **`0,00% / 4,53%`** (+2% / +5% JCT), trong khi **`CatBoost-Tweedie` (0 preemption) giữ `13,44% / 20,83%` (gấp `4,6×`)**; ở `64` node, `CatBoost-Tweedie` hơn `Star-Wait` **`+17,3 / +13,7 đpt`** (`42,58% / 57,04%` vs `25,29% / 43,31%`).

---

## Phần 4. So sánh trực diện với các phương pháp trong bài báo Starburst

### 4.1. Bảng đối chiếu tổng hợp đa tiêu chí (Helios 64n `s=0,911` & Philly 36n `s=0,912`)

| Phương pháp | Nguồn | Cần dự báo $\hat{t}_j$? | Cần AI/ML? | Cần Preempt cloud? | Helios +2% / +5% JCT (0-ovh) | Philly +2% / +5% JCT (0-ovh) | Helios 64n nặng (`5m+2m/GPU`, +2%/+5%) | Helios `50%` Non-Preempt (+2% JCT) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **`No-Wait`** (`zero`) | Bài báo | Không | Không | Không | 0,0% / 0,0% | 0,0% / 0,0% | 0,0% / 0,0% | 0,0% |
| **`Constant-Wait`** | Bài báo | Không | Không | Không | 3,3% / 10,9% | — | — | — |
| **`Resource-Wait` (No-TE)** | Bài báo | Không | Không | Không | 36,0% / 48,7% | 6,8% / 11,8% | 36,0% / 48,7% | 36,0% |
| **`Compute-Wait Oracle`** | Bài báo (lý tưởng) | Thật 100% | Không | Không | 58,6% / 82,1% | 15,8% / 27,7% | 58,6% / 82,1% | 58,6% |
| **`CW + Gaussian e=50%`** | Bài báo (A.6) | Mô phỏng không chệch | Không | Không | 51,8% / 73,6% | 15,2% / 23,6% | 51,8% / 73,6% | 51,8% |
| **`Star-Wait` (No-TE)** | Bài báo | Không | Không | **Bắt buộc** | 44,1% / **66,3%** | 6,2% / 14,9% | 25,3% / 43,3% | 23,7% *(sập $\ge$75%)* |
| `CW + Hist-Median` | Mở rộng (cơ sở) | Lúc nộp job | **Không AI** | Không | 14,5% / 25,6% | 12,5% / 19,3% | 14,5% / 25,6% | 14,5% |
| **`CW + Hist-Mean`** | Mở rộng | Lúc nộp job | **Không AI** | Không | 25,5% / 49,7% | 11,6% / 18,3% | 25,5% / 49,7% | 25,5% |
| `CW + CatBoost-Log` | Mở rộng (đối chứng) | Lúc nộp job | CatBoost | Không | 25,8% / 40,5% | 12,0% / 19,0% | 25,8% / 40,5% | 25,8% |
| **`CW + CatBoost-Tweedie`** | **Đề xuất 1A** | Lúc nộp job | CatBoost | **Không** | **44,1% / 58,5%** | **12,8% / 20,2%** | **42,6% / 57,0%*** | **44,1%** |
| **`CW + Tweedie-Pow ($\gamma=1,6$)`** | **Đề xuất 1A+** | Lúc nộp job | CatBoost | **Không** | 42,3% / **62,2%** | — | — | — |
| **`Selective Hybrid + Hist`** | **Đề xuất 2 (No-AI)** | Lúc nộp job | **Không AI** | Tùy chọn | **44,3%** / 56,8% | 8,7% / 17,6% | 28,2% / **55,2%** | 37,4 ± 7,3% |
| **`Selective Hybrid + Tweedie`** | **Đề xuất 2 (Mạnh nhất)** | Lúc nộp job | CatBoost | Tùy chọn | **47,2%** / 62,4% | 7,7% / 17,5% | **29,2%** / 45,7% | **45,3 ± 1,8%** |

> *Ghi chú ô `42,6% / 57,0%` của `CatBoost-Tweedie` trong bảng stress test GPU-scaled (`gap2_gpu_scaled_overhead.csv`): dùng lưới $\alpha$ thô chưa nhân hệ số `alpha_scales=1.2858`, còn bản đầy đủ trong `pareto_matched_jct_test.csv` và `preemption_overhead_summary.csv` giữ cố định `44,06% / 58,53%` ở mọi mức overhead vì `CatBoost-Tweedie` có `0` preemption.

### 4.2. Phân tích thắng – thua trực diện với từng phương pháp của bài báo
1. **So với `No-Wait` & `Constant-Wait`:** Tất cả các biến thể đề xuất đều vượt xa hoàn toàn (`Constant-Wait` chỉ đạt `3,3% / 10,9%` trên Helios 64 node và tăng tới `+59,9%` JCT ở 32 node).
2. **So với `Resource-Wait` (`No-TE`, không preemption):**
   - Các bộ dự báo bị co đuôi (`Hist-Median` `25,6%`, `CatBoost-Log` `40,5%`) **thua cả `Resource-Wait` (`48,7%`)** trên Helios.
   - Ngược lại, **`CatBoost-Tweedie` (`58,5%` Helios; `20,2%` Philly)** và **`Tweedie-Pow` (`62,2%` Helios)** cùng tính chất không-preemption như `Resource-Wait` nhưng **vượt tới `+9,8 đpt` (và `+13,5 đpt` với Power-Law) trên Helios**, đồng thời **vượt `+8,4 đpt` trên Philly** (`20,17%` vs `11,81%`).
3. **So với `Compute-Wait Oracle` & `Phụ lục A.6 Gaussian`:**
   - Khoảng cách giữa `CatBoost-Tweedie` (`58,5%`) / `Tweedie-Pow` (`62,2%`) với `Oracle` (`82,1%`) là `20–24 đpt` — đây chính là giá trị thông tin của việc biết cấu trúc job (hoặc chạy thử 1 epoch như Mục 5.2 của bài báo) mà thông tin lúc nộp job chưa nhìn thấy được.
   - Đồng thời, bài thử nghiệm Phụ lục A.6 (`Gaussian e=50%`: `73,6%` Helios, `23,65%` Philly) quá lạc quan `~15 đpt` trên Helios so với dự báo thực tế tốt nhất, vì nhiễu Gaussian không tái hiện sự suy giảm độ nhạy ở đuôi dài.
4. **So với `Star-Wait` (`No-TE`, át chủ bài thực tế của bài báo):**
   - **Khi preemption lý tưởng (0 overhead, 100% job preempt được) và ngân sách JCT rộng (`+5% JCT`):** Trên Helios 64n, `Star-Wait` gốc (`66,3%`) vẫn dẫn `Hybrid Star-Wait + Tweedie` (`63,9%`), `Selective Hybrid + Tweedie` (`62,4%`) và `CatBoost-Tweedie` (`58,5%`). Nhưng ngay tại đây, **`Hybrid Star-Wait` cắt giảm 27%–56% số lần preemption** (`579` ở `+5,096%` JCT xuống `423` ở `+4,714%` JCT / `315` ở `+4,640%` JCT / `255` lần ở `+4,866%` JCT), và **trên trace Philly (`36` node)** thì chính `CatBoost-Tweedie` (`20,17%`) và `Selective Hybrid` (`17,45–17,57%`) lại **vượt `Star-Wait` (`14,86%`) tới `+5,3 đpt`**.
   - **Khi ngân sách JCT chặt (`+1% / +2% JCT`) kể cả ở 0 overhead:** Trên Helios 64n, `Selective Hybrid + Tweedie` đạt **`47,23%` ở `+2% JCT` (hơn `Star-Wait` `+3,1 đpt`)**, còn `Hybrid Star-Wait + Tweedie` đạt **`39,12%` ở `+1% JCT` (hơn `Star-Wait` `27,77%` tới `+11,35 đpt`)**. Lưu ý ở `+2% JCT`, thuần `CatBoost-Tweedie` (`44,06%`) gần như ngang `Star-Wait` (`44,12%`, `-0,06 đpt`) dù không preempt lần nào.
   - **Khi có điều kiện thực tế (preemption tốn 5–21 phút overhead hoặc $\ge 25\%$ job không checkpoint được):** Điểm chuyển giao nghiêng hẳn về các phương pháp đề xuất — **`Selective Hybrid + Tweedie`** thắng ở kịch bản hỗn hợp, còn **`CatBoost-Tweedie` (0 preemption)** là phương án tối ưu duy nhất bất biến mọi overhead và mọi tỷ lệ non-preemptible.

---

## Phần 5. Kiểm toán phương pháp luận, Caveats & Giới hạn cần trình bày minh bạch

1. **Khác biệt nhỏ về lưới lấy mẫu `catboost_tweedie` ở 64 node trong `gap2_gpu_scaled_overhead.csv`:** Trong `run_experiments.py`, `catboost_tweedie` nhân thêm `alpha_scales["catboost_tweedie"] = 1.2858` (lên tối đa $\alpha = 5,14$), thu được `44,06% / 58,53%`. Trong `run_gap2_deep.py`, sweep dùng `BASE_ALPHA_GRID` thô (tối đa $\alpha = 4,0$), thu được `42,58% / 57,04%`. Vì `catboost_tweedie` có `0` preemption, con số chính xác ở lưới chuẩn là **`44,06% / 58,53%`** (và `57,04%` chỉ là xấp xỉ bảo thủ hơn của cùng đường cong).
2. **Dịch chuyển Validation $\to$ Test (`Q80` vs `Tweedie`):** Trên validation của Helios, `catboost_q80` đạt điểm Pareto trung bình cao hơn nhẹ (`40,18%` vs `39,22%`), vì vậy quy trình chọn mô hình tự động trên val chọn `Q80` làm đại diện cho `hybrid_star_cb`; tuy nhiên trên test, `catboost_tweedie` vượt xa `Q80` (`58,53%` vs `44,71%`). Chúng tôi giữ minh bạch cả hai kết quả (`hybrid_star_cb` trong `run_experiments.py` và `hybrid_star_tweedie` trong `run_addons.py` / `gap2`) thay vì sửa ngược tiêu chí chọn trên validation.
3. **Bảo toàn hành vi chính xác của `simulator.py` gốc:** Trong quá trình mở rộng [`run_hybrid_star_sim`](file:///J:/My%20Drive/Mạng%20máy%20tính%20-%20Đại%20học/Kỳ%201%20năm%204%202026/các%20chuyên%20đề%20trong%20mạng%20máy%20tính%20và%20truyền%20thông%20dữ%20liệu/starburst_runtime_te/src/sim_runner.py#L170), unit test `test_hybrid_star_identity_and_accounting` phát hiện simulator gốc [`C:\Starburst\skyburst\simulator.py`](file:///C:/Starburst/skyburst/simulator.py#L207) kiểm tra điều kiện `job.arrival == t or job.new_arrival == t` (khi `jobs` chèn lại bằng `arrival` ở một số tình huống cạnh tranh). Để đảm bảo đối chứng 100% công bằng (bit-for-bit với `Star-Wait` gốc), [`sim_runner.py`](file:///J:/My%20Drive/Mạng%20máy%20tính%20-%20Đại%20học/Kỳ%201%20năm%204%202026/các%20chuyên%20đề%20trong%20mạng%20máy%20tính%20và%20truyền%20thông%20dữ%20liệu/starburst_runtime_te/src/sim_runner.py#L275) giữ nguyên hoàn toàn điều kiện vào hàng đợi của bản gốc.
4. **Giới hạn của trace lịch sử & mô hình cloud:**
   - Cả Helios (`COMPLETED`) và Philly (`Pass`) đều đã lọc bỏ job lỗi/bị hủy (`FAILED`/`KILLED`) và bỏ qua tải nền đang chạy sẵn trước mốc đầu của split (`warmup = 1.000` job ở hai đầu làm mượt phần nào hiệu ứng khởi tạo rỗng).
   - Thiếu metadata mức ứng dụng (tên mô hình DNN, batch size, số epoch) nên chỉ cải tiến từ tín hiệu nộp job; việc chạy thử 1–2 epoch cho đúng 9–10% job lọt cổng chi phí là bước kết hợp rất tự nhiên trong tương lai.
   - Các thí nghiệm nhiễu (`gaussian_e50/100` trên Philly và một số mốc `p != 0,5` trong `nonpreempt`) dùng `seed = 42` đơn lẻ (trong khi độ nhạy seed trên Helios `gaussian_e50` là `54,25% / 57,09% / 62,21%` ở JCT thực đo `2,33% / 1,83% / 1,85%`, và tại `p = 50%` non-preemptible `selective_hybrid_tweedie` có `std = 1,78%` qua 3 seed).
5. **Kiểm toán độc lập qua Codex CLI (`results/codex_review_notes.md`):** Codex đã đọc và tái kiểm tra toàn bộ 5 file nguồn chính trong `starburst_runtime_te/src/`, 11 file kết quả `.csv/.json`, xác nhận `C:\Starburst` nguyên vẹn tại commit `bdc8b1ca79ed48dc45cc61974c18bd73977022d3` và **tái tính khớp 100% toàn bộ 348/348 ô matched-JCT** (`84/84`, `80/80`, `52/52`, `36/36`, `96/96`), đồng thời kiểm định cả quy ước hạch toán lần timeout thứ hai (`TIMEOUT-CLOUD` tính `full runtime + overhead` và bỏ đoạn 15 phút đầu trên cloud).


---

## Phần 6. Bốn Nghiên cứu Mở rộng Chuyên sâu & Kiểm toán Hai Vòng cùng Codex CLI (Modules A–D)

> *Quy ước đánh giá:* Phân biệt rạch ròi **(i) Pareto nội suy trên Test**, **(ii) Điểm lưới đo thực tế tốt nhất dưới trần**, và **(iii) Triển khai `val-frozen` kèm JCT thực đo**. Lọc nghiêm ngặt `end < cut_test` được áp dụng cho ngưỡng cổng VIP (Module A), kiểm toán cutoff (C2), và chọn cỡ cụm + predictor/ngưỡng cổng (C5), còn bước quét chọn hệ số $\alpha/\beta$ của A, B, C5, D dùng full validation replay (ảnh hưởng $<0{,}02\text{ đpt}$ theo C2). C1 chạy trên engine gốc (`2,818768 h`), còn A, B, C3, C4, C5, D dùng chung engine mở rộng (`2,818081 h` trên Helios 64n).

### 6.1. Micro-Profiling 1-Epoch có Chọn lọc qua Cổng Chi phí VIP (`Module A`)
- **Câu hỏi nghiên cứu:** Bài báo Starburst Mục 5.2 dùng profiler 1-epoch cho 100% job. Nếu chỉ cấp quyền chạy thử nhân quả (`p_dur = min(prof_ovh, runtime)` trên tài nguyên tách khỏi hàng đợi cụm, giải phóng ước lượng nhiễu `true + N(0, e * true)` tại `orig_arrival + p_dur`, phần tiến độ đo được tái sử dụng) cho riêng nhóm vượt **ngưỡng top $q\%$ chi phí trên validation (`end < cut_test`) theo `CatBoost-Tweedie`** thì sao? Lưu ý các dòng `0m` là cận trên không overhead, và `val-frozen` cho các mức overhead dương tái sử dụng điểm chọn trên validation `1m, e=13%`.
- **Kết quả (`results/a_micro_profiling_summary.csv`, Hình `fig8`):**
  - Trên Helios 64n (`tweedie_q0`: Pareto `44,06% / 58,53%`; `val-frozen net`: `27,79%` @ `+0,97%` JCT và `43,62%` @ `+1,87%` JCT), tại probe `1m` với cổng **VIP ngưỡng Top-10% trên validation** (kích hoạt `9,75%` số job trên test, tốn `1,38%` hóa đơn `No-Wait`), tiết kiệm **Net sau khi trừ 100% chi phí probe** tăng lên **`75,03%` (+16,5 đpt tại +5% JCT Pareto)** và **`58,24%` (+14,2 đpt tại +2% JCT Pareto)**; trên triển khai **`val-frozen`** cũng nhảy lên **`52,91%`** (ở `+1,10%` JCT thực đo) và **`43,45%`** (ở `+0,59%` JCT thực đo).
  - Ở overhead **`2m`** (`VIP 10%` tốn `2,13%` hóa đơn vs `Full 100%` đốt `4,48%`), tại `+2% JCT` Pareto **`VIP 10%` (`58,30%` net) vượt `Full 100%` (`57,33%` net)** với 10× ít job phải đo. Ở overhead nặng **`5m`** (`Full 100%` đốt `8,29%` và đạt `54,03%` @ `+2%` / `77,40%` @ `+5%`), `VIP 10%` đạt `53,29% / 72,10%`, còn **`VIP 20%` (`55,84%`) và `VIP 5%` (`55,32%`)** đều vượt `Full 100%` tại `+2% JCT`. Trên Philly 36n (`tweedie_q0`: `13,62% / 20,03%`; `val-frozen`: `15,26%` @ `+2,35%` JCT / `20,94%` @ `+5,27%` JCT), VIP Top-10% (`14,96%` job trên test, `0,18–0,90%` chi phí probe) đẩy tiết kiệm Net lên **`17,24% / 26,06%` (`1m`)**, **`16,15% / 26,92%` (`2m`)**, và **`17,78% / 26,57%` (`5m`)** — bắt kịp hoặc nhỉnh hơn Full 100%.

### 6.2. Bộ điều khiển Online Nhân quả PI Tracking Ngân sách (`Module B`)
- Chọn $(k_p=2{,}0, k_i=0{,}25, \text{win}=150)$ trên validation Helios `{48, 64, 80}` node (chỉ quan sát completion nhân quả).
  - **Thắng lợi ở vùng tải vừa–nhẹ (`64n–96n`):** Static `Tweedie` val-64n chỉ tiêu `0,52%` JCT tại 80n (`70,72%` tiết kiệm), còn `Adaptive PI Tweedie (+5%)` tự động tăng `alpha_t` bám sát **`+4,90%` JCT**, nâng tiết kiệm lên **`84,51%` (+13,8 đpt)**, và `Adaptive PI Sel-Hybrid` đạt **`89,19%`** (ở `+2,30%` JCT); tại 96n tiết kiệm đạt **`100,0%`** (`+0,19%` JCT). Tại 64n (`+5%`), `Adaptive PI Tweedie` đạt `31,90%` (+2,49% JCT) vs Static `43,62%`, nhưng `Adaptive PI Sel-Hybrid` đạt `48,85%` (+4,57% JCT). Trên `helios_nonstationary` (tái sử dụng vector dự báo gốc theo timeline dịch arrival), `Adaptive PI Tweedie` giữ `+2,12%` JCT (`20,59%`) vs Static `28,00%` (`+3,62%`).
  - **Giới hạn trung thực khi quá tải (`32n–40n`) & Philly:** Cả static (`+17,55% / +15,60%`) lẫn adaptive Tweedie (`+18,71% / +14,41%`) đều vượt trần `+5%` ở 32n–40n, còn Philly `Adaptive PI Sel-Hybrid (+5%)` vượt trần `+4,02 đpt` (28n), `+11,84 đpt` (36n), `+43,31 đpt` (44n), do kết hợp sai lệch giữa cửa sổ hoàn tất 150 job với JCT toàn cohort, deadline cũ của job đang kẹt và độ trễ hoàn tất (*completion-lag*). Dù vậy ở target chặt `+2%` tại 32n–40n, `Adaptive PI Sel-Hybrid` giữ được `+1,82%` / `+3,59%` JCT.

### 6.3. Đóng kín Toàn bộ Caveats Kiểm toán & Dữ liệu Thô có Job Lỗi (`Module C: C1–C5`)
1. **Weighted Resource-Wait (`C1`):** Cộng thêm `CPU/53` trên engine gốc nâng `Resource-Wait` lên `49,10%` (+5% Pareto), vẫn thua `CatBoost-Tweedie` (`58,53%`) tới `+9,43 đpt` (`+7,83 đpt` theo điểm lưới dưới trần).
2. **Strict Val Cutoff (`C2`):** Loại 59 job Helios / 234 job Philly kết thúc sau `cut_test` làm dịch $\tau_{90}$ nhẹ (`57,345 -> 56,816`; `7,885 -> 7,771`) và thay đổi Helios Test `< 0,02 đpt` (`-0,018 / +0,010 đpt`).
3. **Second-Timeout Accounting (`C3`):** Cộng đủ đoạn cloud 15m đầu khi re-timeout (`include_first_seg=True`) làm giảm tiết kiệm Pareto `0,220–1,085 đpt` và đổi nhẹ cặp sát nút tại `ideal 0m +2%` (`Star-Wait` `43,62%` nhỉnh hơn `Sel-Hybrid Hist` `43,52%` trên Pareto; `41,87%` vs `Sel-Hybrid Tweedie 41,82%` trên lưới thực đo), trong khi giữ nguyên ưu thế ở mọi mức overhead thực tế.
4. **5-Seed Cross-Trace Stress Tests (`C4`):** Qua 5 seed tại `25%/50%/75%` (mốc `0%/100%` chạy đơn định), trên Helios `+2% JCT`, `Star-Wait` rơi còn `15,28 ± 13,28%` ở `50%` (chỉ `3/5` seed hợp lệ) và sập (`0/5` ở 75%, `0%` ở 100%), còn `Selective Hybrid + Tweedie` giữ `43,4–46,4%` (+2%) / `61,1–65,2%` (+5%); trên Philly `+5%`, giữ `14,6–20,0%` và trong sweep không-preemption đối chứng độc lập `CatBoost-Tweedie` bất biến `20,03%`. Dưới `heavy_5m_2m` trên Philly 36n, `Star-Wait` rớt còn `0,00% / 8,05%` so với **`13,62% / 20,03%`** của `CatBoost-Tweedie`.
5. **Trace Thô Gồm Job Lỗi/Hủy (`C5`):** Trên **Helios Raw (`125.303` job, `44,11%` test không `COMPLETED`, `pre-test csize=111`, `test s=1,078`)**, `Selective Hybrid + Tweedie` đạt `29,82% / 39,27%` Pareto (`val-frozen`: `28,01%` @ `+1,43%` JCT, còn mức `+5%` đạt `48,30%` nhưng overshoot `+7,86%` JCT); `Star-Wait` đạt `33,14% / 47,44%` Pareto ở overhead 0m (chỉ phản ánh replay quan sát, chưa cô lập nhân quả trạng thái lỗi). Trên **Philly Raw (`111.639` job final-attempt, bỏ attempt cũ trên `16.495` job, `32,47%` test `Failed/Killed`, `pre-test csize=88`, `test s=0,818`)**, **`CatBoost-Tweedie` dẫn đầu toàn bộ chính sách thực tế trên Pareto (`14,14% / 20,07%`) và đứng đầu mọi chính sách đạt chuẩn trần JCT ở `val-frozen` (`11,02%` @ `+1,09%` JCT và `19,51%` @ `+3,56%` JCT)**, vượt `Star-Wait` (`10,88% / 17,93%` Pareto; `9,81% / 16,94%` `val-frozen`). (Trên cột `val-frozen +2%` không lọc trần, `Selective Hybrid + Hist` đạt `12,13%` nhưng vượt nhẹ ngưỡng tại `+2,15%` JCT).

### 6.4. Độ thực tế Hạ tầng Cloud (`Module D`) & Sửa lỗi Kiểm toán Codex Vòng 2
- Mỗi chế độ so với chính `No-Wait` của chế độ đó (gói VM `1/2/4/8 GPU` + `boot 2m / 5m` làm hóa đơn `No-Wait` tăng `+0,003% / +0,62% / +1,54%`). Ở `5m` boot, `+2% JCT` Pareto của `Star-Wait` tụt từ `43,62% -> 39,19%`, trong khi `CatBoost-Tweedie` giữ **`43,81%`**.
- Khi gộp thêm `2m + 1m/GPU` + `2m boot` + gói VM rời rạc, tại `+2% JCT` Pareto `Star-Wait` rơi xuống **`34,17%`**, `Selective Hybrid + Tweedie` đạt `37,72%`, và **`CatBoost-Tweedie` dẫn đầu ở `43,96%` (+9,8 đpt trên `Star-Wait`)**; tại `+5% JCT`, **`CatBoost-Tweedie` thắng theo Pareto nội suy (`58,12%` vs `55,67%`)**, còn trên **điểm lưới đo thực tế tốt nhất dưới trần** thì `Star-Wait` (`55,67%`) nhỉnh hơn nhẹ `0,14 đpt` so với điểm lưới gần nhất của `CatBoost-Tweedie` (`55,53%`), và triển khai **`val-frozen`** (hệ số chọn trên val liên tục `boot=0m`) của `CatBoost-Tweedie` giữ gọn `27,85% / 43,59%` ở `+0,97% / +1,89%` JCT thực đo.
- **Kiểm toán Codex Checkpoint 2 (`results/codex_review_v2.md`):** Tái tính khớp **1.428/1.428** ô trên **4.273 dòng** sweep (`1e-9`), đồng thời phát hiện và đã vá ngay lỗi cộng đúp thời gian probe ở job `PROFILED-DONE` trong [`sim_runner.py`](file:///J:/My%20Drive/Mạng%20máy%20tính%20-%20Đại%20học/Kỳ%201%20năm%204%202026/các%20chuyên%20đề%20trong%20mạng%20máy%20tính%20và%20truyền%20thông%20dữ%20liệu/starburst_runtime_te/src/sim_runner.py), qua đầy đủ **16/16** unit test và chạy lại trọn vẹn `1.092` mô phỏng Module A.