# Quy chuẩn Vận hành, Thực nghiệm và Phản biện Dự án Starburst (`PROJECT_RULES.md`)

Tài liệu này quy định **Input, Output, Rule vận hành, Được làm / Không được làm, Rationale bắt buộc và Vai trò của Codex** áp dụng xuyên suốt cho quá trình phát triển mã nguồn, chạy thực nghiệm (mô phỏng & cụm GPU sống trên máy lớn) và hoàn thiện bản thảo công bố (B-tier / Workshop / FAIR–RIVF / Q1 / Top-tier).

---

## 1. INPUT (Đầu vào chuẩn — Nguồn sự thật duy nhất)

Mọi thực nghiệm và chỉnh sửa bài báo chỉ được phép lấy dữ liệu từ:
- **Mã lõi gốc (chỉ đọc):** `C:\Starburst\{skyburst, starburst, simulator_scripts, real_scripts, chakra}`.
- **Dữ liệu vết tải & dự báo đã niêm phong theo thời gian:**
  - Helios Venus (`train / val / test`) & Microsoft Philly (`train / val / test`), kèm dữ liệu thô lỗi/hủy (Mô-đun C5).
  - Mọi tham số ngưỡng ($\tau_q$, $\gamma$, hệ số $\alpha$ khóa) chỉ được chọn và khóa từ **tập kiểm định (`val`)**, tuyệt đối không lấy từ `test`.
- **Cấu hình thực nghiệm cố định:** hạt giống ngẫu nhiên (seed), mức tải $s$, kích thước cụm, mặt nạ không tạm dừng, và số đo phần cứng thật (NVMe `write+fsync`, `step_CV`, băng thông WAN/GPU khi chạy trên máy chủ GPU `i2s5090`).
- **Tài liệu nguồn đối chiếu:** bài báo gốc *Starburst* (USENIX ATC'24) và mã thực nghiệm chính thức trong `starburst_runtime_te/src/`.

---

## 2. OUTPUT (Đầu ra bắt buộc & Tiêu chuẩn nghiệm thu)

Mỗi vòng thực nghiệm hoặc cập nhật bản thảo phải xuất đủ **4 loại đầu ra có vết đối chiếu (traceable)**:
1. **Dữ liệu số nguyên bản:** tệp `.csv` / `.jsonl` đầy đủ từng cấu hình (không chỉ ghi số tóm tắt), kèm câu lệnh tái chạy chính xác.
2. **Đầy đủ 3 thước đo đánh đổi:**
   - **Biên nội suy (Pareto envelope):** tại đúng trần $+2\%$ và $+5\%$ JCT.
   - **Điểm lưới (Grid point):** cấu hình thực đo tốt nhất dưới trần, báo kèm độ trễ đuôi $p_{90}$ / $p_{95}$ JCT.
   - **Cấu hình đã khóa (Val-frozen):** tham số khóa từ `val`, báo **đồng thời** tiết kiệm và $\Delta\text{JCT}$ thực đo trên `test`, đánh dấu rõ mọi ca vượt trần.
3. **Biểu đồ & bản thảo đồng bộ:** hình 300 DPI không cắt nhãn/marker, PDF biên dịch `0` lỗi tham chiếu (`??`), đồng bộ 100% giữa bản tiếng Việt (`deliverables/paper_12p/main_vi.tex`) và bản tiếng Anh (`deliverables/paper_12p/main.tex`).
4. **Kiểm chứng tự động:** `23/23` unit tests PASS (chống rò rỉ tương lai, bất biến hạch toán) + log chạy thật trên cụm GPU sống (với thí nghiệm testbed).

---

## 3. RULE VẬN HÀNH (Quy tắc cứng)

1. **Nhân quả tuyệt đối (Zero-Leakage):** Tại thời điểm nộp $t_{\text{sub}}(j)$, đặc trưng và quyết định chỉ được đọc các công việc đã hoàn tất với $t_{\text{finish}} < t_{\text{sub}}(j)$. Không dùng thông tin tương lai hoặc chỉnh siêu tham số trên `test`.
2. **Đối chứng công bằng (Apples-to-Apples):** Khi so sánh cơ chế mới (`Pull-on-Free`) với chính sách nền (`Star-Wait`), bắt buộc chạy trên **cùng động cơ, cùng tập chấm điểm, cùng đặt máy, cùng mặt nạ không tạm dừng và cùng giả định lưu--phục hồi (`checkpoint-resume`)**.
3. **Khớp 100% giữa Công thức – Mã – Số liệu:** Mọi phương trình trong bài báo phải khớp từng biến và từng nhánh điều kiện với đúng hàm Python sinh ra bảng số liệu; tuyệt đối không lấy công thức của bản prototype gắn cho kết quả của simulator, hoặc quy nhầm bộ điều khiển của nhóm cho Starburst gốc.
4. **Trung thực với ngoại lệ:** Nếu giải pháp đề xuất thua ở một chế độ biên (ví dụ Helios lý tưởng $+5\%$ hoặc mặt nạ $33{,}9\%$ đa GPU không tạm dừng), bắt buộc báo thẳng con số và thu hẹp phạm vi kết luận tương ứng.
5. **Tách biệt mô phỏng và phần cứng thật:** Luôn ghi rõ số liệu nào đo trên phần cứng thật (`i2s5090` / NVMe) và số liệu nào chạy trên bộ mô phỏng sự kiện rời rạc dựa trên trace.

---

## 4. ĐƯỢC LÀM vs. KHÔNG ĐƯỢC LÀM

| Được làm (Allowed) | Không được làm (Forbidden) |
|---|---|
| Đọc mã gốc `skyburst`/`starburst` để tái lập và đối chiếu công thức. | Sửa bất kỳ tệp nào trong `C:\Starburst\{skyburst, starburst, simulator_scripts, real_scripts, chakra}`. |
| Thêm mô-đun, kiểm thử, báo cáo, testbed trong `starburst_runtime_te/`. | Push lên GitHub (`origin/phuc`) hoặc ghi đè `Slide_Bao_cao_Starburst.pptx` khi chưa có xác nhận rõ ràng của người dùng. |
| Báo đầy đủ cả ca đạt trần lẫn ca vượt trần (như Philly $+5{,}55\% / +5{,}87\%$). | Giấu ngoại lệ, lọc bỏ điểm xấu, hoặc chỉnh trục đồ thị để che đường cắt nhau. |
| Dùng tham số khóa từ `val` để đánh giá trên `test`. | Quét/chọn tham số tốt nhất trực tiếp trên `test` rồi gọi là "cấu hình khóa". |
| Chạy thực nghiệm cụm GPU sống trên máy chủ GPU (Ray/K8s/PyTorch DDP) để đo checkpoint-resume đầu–cuối. | Gọi kết quả `dry-run` giả lập CPU hoặc adapter khung là "thực nghiệm cụm GPU sống". |
| Dùng ngôn ngữ khoa học chính xác (*"trong kịch bản mô phỏng này"*, *"hướng tới $\mathbb{E}[y\mid x]$"*). | Phóng đại phạm vi chứng minh (*"mọi mô hình học máy"*, *"vượt tại mọi mốc"*, *"chứng minh cho mọi trần JCT"*). |

---

## 5. RATIONALE (Yêu cầu giải trình bắt buộc)

Trước và sau mỗi quyết định kỹ thuật (thuật toán, tham số, công thức, cấu trúc bài báo), tác nhân thực thi **bắt buộc phải nêu rõ 4 điểm**:
1. **Vấn đề là gì?** Dẫn chứng bằng số liệu, dòng mã hoặc ảnh chụp lỗi cụ thể — không suy đoán.
2. **Tại sao chọn giải pháp này thay vì phương án khác?** Nêu rõ lý do bác bỏ phương án thay thế (ví dụ: vì sao giữ khung giải tích Starburst + Tweedie/Power-Law thay vì RL/PPO/CatBoost-Log; vì sao giữ cổng VIP `10%` ở vùng $+2\%\text{--}+8{,}5\%$ thay vì bỏ cổng).
3. **Giả định và đánh đổi (Trade-off) là gì?** Ghi nhận tường minh điều kiện áp dụng và chi phí đánh đổi (ví dụ: `Pull-on-Free` yêu cầu tác vụ hỗ trợ `checkpoint-resume`; `SLA-Fair` đưa vi phạm SLA về `0%` nhưng đổi lại giảm biên tiết kiệm).
4. **Cách kiểm chứng độc lập là gì?** Chỉ rõ lệnh chạy, unit test, tệp `.csv`/`.jsonl` hoặc hình đối chứng sau khi sửa.

---

## 6. VAI TRÒ CỦA CODEX (Phản biện viên & Kiểm toán viên độc lập)

Codex **không** đóng vai trò người viết bài hay người chạy thực nghiệm chính, mà giữ đúng **4 vai trò cổng kiểm soát chất lượng độc lập (Read-Only Gatekeeper)**:
1. **Kiểm toán Công thức – Mã – Số liệu (`Code-to-Paper Audit`):** Đối chiếu từng con số trong bảng với `.csv`, đối chiếu từng phương trình LaTeX với từng dòng mã Python và với bài báo gốc Starburst (USENIX ATC'24) để phát hiện lỗi quy nguồn, sai ký hiệu hoặc thiếu nhánh điều kiện.
2. **Phản biện đối kháng (`Adversarial Peer Review`):** Đóng vai Senior PC Member khó tính (USENIX ATC / EuroSys / FGCS–JPDC / FAIR–RIVF) để soi lỗ hổng đối chứng, rò rỉ dữ liệu, phóng đại kết luận và lệch nội dung giữa bản Việt–Anh.
3. **Chấm điểm & Cổng duyệt theo vòng:** Chấm điểm thang `1–5` tách bạch cho từng nhóm venue (B-tier/FAIR–RIVF, Q1 hệ thống–mạng, Top-tier) và xếp hạng lỗi theo thứ tự ưu tiên để tác nhân chính sửa dứt điểm.
4. **Cách ly tuyệt đối (`Sandboxed Read-Only`):** Luôn chạy trong bản sao sạch ở chế độ chỉ đọc (`-s read-only`), không tự ý sửa mã nguồn dự án nhằm đảm bảo tính khách quan 100%.
