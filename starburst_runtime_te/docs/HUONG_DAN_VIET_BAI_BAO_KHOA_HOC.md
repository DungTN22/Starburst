# Hướng dẫn Cách viết, Trình bày và Format Bài báo Khoa học Hệ thống – Mạng
*(Đúc kết từ chuẩn Best-Paper USENIX ATC / OSDI / NSDI, tạp chí Q1 FGCS / IEEE TCC và 6 vòng phản biện thực chiến của dự án Starburst)*

---

## 1. Cấu trúc câu chuyện thống nhất (Không viết rời rạc)

Một bài báo mạnh không bao giờ đọc giống danh sách *"chúng tôi sửa lỗi A, thêm mô-đun B, thử nghiệm C"*. Toàn bộ bài phải xoay quanh **một khung kiến trúc thống nhất** gắn với **vòng đời dữ liệu / công việc** (ví dụ: *Tiếp nhận $\to$ Di chuyển $\to$ Điều khiển vòng kín*).

### Khung chuẩn 12 trang (2 cột)
1. **Tiêu đề (Title):** Nêu rõ *khung thống nhất* + *bài toán* + *3 trụ cột cốt lõi* (12–18 từ, tránh chung chung).
2. **Tóm tắt (Abstract — 180–250 từ, đúng 4 nhịp):**
   - *Nhịp 1 (2 câu):* Bối cảnh bài toán & giới hạn của phương pháp dẫn đầu hiện tại (SOTA) kèm con số chẩn đoán.
   - *Nhịp 2 (1 câu):* Ý tưởng cốt lõi / khung kiến trúc thống nhất đề xuất.
   - *Nhịp 3 (2–3 câu):* Các thành phần chính và kết quả định lượng nổi bật trên tập thực tế (báo cả cấu hình khóa `val-frozen` và thừa nhận gọn ngoại lệ nếu có).
   - *Nhịp 4 (1 câu):* Phạm vi kiểm chứng thực tế / phần cứng.
3. **Mục 1 — Giới thiệu (1–1,2 trang, mô hình Phễu 4 nhịp):**
   - *Tầm quan trọng:* Vì sao bài toán đáng giải?
   - *Đứt gãy thực tế:* Nêu đúng 2–3 giả định lý tưởng bị phá vỡ (dẫn số liệu định lượng ngay).
   - *Giải pháp thống nhất:* Giới thiệu khung 3 tầng liền mạch (không liệt kê rời rạc).
   - *Tóm tắt đóng góp:* Đúng 3 gạch đầu dòng đánh số, mỗi gạch gắn rõ tên Mục tương ứng (`Mục 3.1`, `Mục 3.2`, ...).
4. **Mục 2 — Đặc trưng SOTA, Tái lập và Hạn chế (1,5 trang):**
   - **2.1:** Trình bày công bằng, đầy đủ đặc trưng & công thức gốc của SOTA (kèm 1 sơ đồ kiến trúc tổng quan).
   - **2.2:** Chứng minh tái lập độc lập nguyên bản (tạo uy tín khoa học trước khi phê bình).
   - **2.3:** Phân tích dữ liệu thực (biểu đồ phân phối) $\to$ chỉ ra rành mạch **3 hạn chế cốt lõi** (và bài học từ các hướng thử thất bại) để dẫn tự nhiên sang Mục 3.
5. **Mục 3 — Khung kiến trúc thống nhất & Phân tích lý thuyết (2,5–3 trang):**
   - Mở đầu bằng **1 đoạn tổng quan vòng đời** + **Bảng Bản đồ thiết kế (Design-Map Table)** + **Hộp mã giả Thuật toán 1** (12–18 dòng gom toàn bộ các tầng vào một vòng lặp duy nhất).
   - Lần lượt trình bày **Tầng 1 $\to$ Tầng 2 $\to$ Tầng 3**, xen kẽ **Mệnh đề / Hệ quả + Chứng minh gọn** với thiết kế thuật toán.
6. **Mục 4 — Đánh giá thực nghiệm theo Câu hỏi nghiên cứu `RQ1–RQ4` (4–4,5 trang):**
   - **4.1:** Thiết lập, định nghĩa tường minh các thước đo toán học và quy ước đánh giá (Biên nội suy / Điểm lưới + $p_{90}$ / Cấu hình khóa `val-frozen`).
   - **4.2–4.5 (`RQ1` $\to$ `RQ4`):** Mỗi RQ tương ứng đúng 1 tầng của kiến trúc; kết thúc mỗi RQ bằng **1 Hộp Thông điệp chốt (`Takeaway Box`)**.
   - Bắt buộc có: đối chứng tách bạch công bằng (*apples-to-apples ablation*), quét đa mức tải + nhiều hạt giống (`mean ± std`), phân tích độ nhạy siêu tham số, đo độ trễ suy luận/hệ thống (`p50/p95/p99`) và thực nghiệm phần cứng thật (nếu có).
7. **Mục 5 — Thảo luận, Giới hạn minh bạch & Kết luận (1 trang):**
   - Hướng dẫn cấu hình khung thống nhất theo từng loại hạ tầng.
   - **Giới hạn minh bạch (*Threats to Validity*):** Nêu thẳng giới hạn mô phỏng, giả định đánh đổi và hướng phát triển — phản biện đánh giá rất cao sự trung thực khoa học.
   - Công trình liên quan (so sánh ngắn, sắc) + Kết luận khép vòng câu chuyện.

---

## 2. Cách viết văn phong học thuật chuẩn Best-Paper

### 2.1. Quy tắc "Kết luận lên đầu đoạn" (*Headline-First*)
Người phản biện thường đọc lướt câu đầu của mỗi đoạn. Đừng mở đoạn kiểu bị động; hãy đưa ngay kết luận định lượng lên câu đầu:
- **Tránh:** *"Bảng 1 trình bày kết quả đánh giá các bộ dự báo thời lượng trên tập Helios."*
- **Nên:** *"Tương quan xếp hạng cao không đủ cho lập lịch theo chi phí: `CatBoost-Log` đạt $\rho_{\text{cost}}=0{,}777$ cao nhất nhóm thực tế nhưng tụt xuống $40{,}52\%$, kém cả `Resource-Wait` ($48{,}69\%$, Bảng 1)."*

### 2.2. Quy tắc ngôn ngữ chính xác (Tránh 5 bẫy bị phản biện trừ điểm)

| Không nên viết (Dễ bị bắt lỗi phóng đại) | Nên viết (Chặt chẽ, chuẩn Q1) |
|---|---|
| *"Mọi mô hình học máy đều bị co đuôi..."* | *"Các mô hình hồi quy log-MSE thông thường trên dữ liệu lệch phải..."* |
| *"Vượt trội ở mọi mốc / mọi chế độ..."* | *"Dẫn đầu trên $12/12$ ô khóa đa tải (ngoại trừ mốc $+5\%$ Helios lý tưởng)..."* |
| *"Chứng minh định lý cho mọi trần JCT..."* | *"Chứng minh tỷ trọng ngân sách hạn chờ $\Phi_\tau(\eta)$ giảm ngặt; tác động lên chi phí kiểm chứng thực nghiệm ở Mục 4.2."* |
| *"Triệt tiêu hoàn toàn rủi ro đẩy tràn..."* | *"Giảm thiểu nguy cơ đẩy tràn việc không tạm dừng..."* |
| *"Thực nghiệm cụm GPU sống..."* (khi lịch vẫn mô phỏng) | *"Mô phỏng lịch kèm đo handoff CUDA thật ($1{:}1$) trên GPU vật lý `RTX 2050`..."* |

### 2.3. Quy tắc khớp 100% Công thức – Mã nguồn – Số liệu
- Mọi ký hiệu trong công thức ($c_j, \rho_t, b_{\text{q},t}, b_{\text{now}}, \tau_q, \Delta_{\text{ovh}}$) phải được định nghĩa ngay tại lần xuất hiện đầu tiên và khớp đúng tên/nhánh điều kiện trong mã Python sinh ra bảng số liệu.
- Không bao giờ lấy công thức của bản prototype để mô tả kết quả của bản simulator chính, hoặc quy nhầm bộ điều khiển tự cài đặt cho bài báo gốc.

---

## 3. Cách trình bày Hình ảnh, Bảng biểu và Công thức

### 3.1. Sơ đồ kiến trúc & quy trình (Phong cách thẻ pastel sạch)
- **Nền:** trắng kem dịu (`#FAF9F6`) thay vì trắng gắt hoặc khung xám rối.
- **Thẻ (Card):** bo góc mềm, nền pastel nhạt kết hợp viền mảnh `1.4pt` đồng tông (xanh lam `#4A86B8`, xanh lá `#4B9768`, cam đất `#C86A58`, vàng hổ phách `#C88A2E`, tím nhạt `#8A5BA8`).
- **Huy hiệu bước:** vòng tròn chuẩn tỷ lệ (bù tỷ lệ khung hình để không bị dẹt thành hình bầu dục) đánh số `1, 2, 3, 4A, 4B...` đặt lệch trái bên trong thẻ.
- **Nhánh & quyết định:** dùng hình thoi vàng nhạt cho điểm rẽ nhánh (`Có / Chưa đủ`), nhãn nhánh dạng viên thuốc (`pill`), mũi tên mảnh màu xám đậm (`#4B5563`).
- **Toán học trong hình:** luôn dùng ký hiệu chuẩn ($\hat{t}^\gamma$, $t_{\text{finish}} < t_{\text{sub}}$, $\tau_q$), tuyệt đối không để ký tự thô như `t_hat^gamma` hay `t_finish`. Xuất ở độ phân giải **300 DPI**.

### 3.2. Đồ thị thực nghiệm
- **Nhất quán bảng màu xuyên suốt toàn bài:**
  - Mô hình đề xuất tốt nhất: **đen đậm (`#111827`, nét dày `2.4–2.6pt`)** để nổi bật ngay lập tức.
  - Cận trên lý tưởng (Oracle): **đỏ đứt (`#DC2626`)**.
  - Các đối chứng (Baseline): cam chấm (`#D97706`), xanh dương (`#2563EB`), xanh ngọc (`#0D9488`).
- **Không cắt nửa marker ở viền trục:** đặt `xlim` gọn tại các mốc chia chẵn (ví dụ `[0%, 10%]`), tắt viền trên & phải (`spines['top'/'right'].set_visible(False)`), lưới ngang/dọc nét đứt mờ `alpha=0.30`.
- **Chú thích trực quan:** thêm hộp tóm tắt gọn các con số tại mốc chính (`+2% / +5% JCT`) và thanh sai số (`mean ± std`) cho thí nghiệm đa hạt giống.

### 3.3. Bảng biểu (Chuẩn `booktabs`)
- Chỉ dùng 3 đường kẻ ngang `\toprule`, `\midrule`, `\bottomrule` — **tuyệt đối không kẻ đường dọc**.
- Cột chữ căn trái (`l`), cột số căn phải (`r`), in đậm (`\textbf{...}`) giá trị tốt nhất từng nhóm.
- Chú thích bảng (`\caption`) đặt **phía trên bảng**, nêu rõ đơn vị, tập dữ liệu và quy ước thước đo (nội suy / điểm lưới / khóa kiểm định) để bảng tự đứng độc lập.

### 3.4. Công thức trong bố cục 2 cột
- Với công thức dài, luôn tách nhiều dòng gọn bằng `\begin{aligned} ... \end{aligned}` để **không bao giờ tràn sang cột bên phải** hoặc đè lên số phương trình `(1), (2)...`.
- Đưa điều kiện văn bản dài (*"khi $e_t<0$ hoặc $b_{\text{now}}<0{,}85$"*) xuống dòng văn xuôi ngay sau phương trình thay vì nhồi trên cùng dòng công thức.

---

## 4. Format LaTeX chuẩn & Checklist nghiệm thu trước khi nộp

### 4.1. Cấu hình LaTeX khuyên dùng
- **Bản thảo tiếng Việt (2 cột, chuẩn hội nghị/báo cáo):** biên dịch bằng **`XeLaTeX` (2 lượt)**, `\documentclass[10pt,twocolumn]{article}`, `geometry` (`margin=0.72in, columnsep=0.26in`), font `Times New Roman` (`fontspec`), monospace `Consolas`.
- **Khi nộp tạp chí/hội nghị cụ thể (tiếng Anh):** thay `\documentclass` sang đúng template nhà xuất bản:
  - IEEE (*IEEE TCC / TPDS*): `\documentclass[journal]{IEEEtran}`
  - Elsevier (*FGCS / JPDC / Computer Networks*): `\documentclass[5p,times]{elsarticle}`
  - USENIX (*ATC / OSDI / NSDI*): `\documentclass[letterpaper,twocolumn,10pt]{article}` + `usenix2019_v3.sty`
- **Hộp thông điệp chốt (`\takeaway`):**
  ```latex
  \definecolor{takeawaybg}{HTML}{F4F7FB}
  \definecolor{takeawaybd}{HTML}{2B5B84}
  \newcommand{\takeaway}[2]{%
    \par\vspace{3pt}\noindent\fcolorbox{takeawaybd}{takeawaybg}{%
      \parbox{\dimexpr\linewidth-2\fboxsep-2\fboxrule\relax}{%
        \small\textbf{#1:} #2}}\par\vspace{3pt}%
  }
  ```

### 4.2. Checklist 10 điểm bắt buộc trước khi gửi nộp
1. Biên dịch 2 lượt `xelatex`/`pdflatex` $\to$ **0 lỗi `??`**, 0 `Overfull \hbox` làm tràn chữ/công thức sang cột 2.
2. Mọi hình ảnh mở kiểm tra trực quan ở 100%: không cắt chữ, không đè nhãn, không cắt nửa marker, đúng màu thống nhất.
3. Đối chiếu **100% con số trong Abstract, bảng và văn bản** khớp đúng với tệp `.csv` / `.json` gốc.
4. Mọi công thức khớp từng dòng với mã nguồn thực nghiệm (không nhầm giữa simulator chính và prototype).
5. Phân biệt rõ 3 thước đo: biên nội suy, điểm lưới (+ $p_{90}$), và cấu hình khóa `val-frozen` (báo cả ca vượt trần).
6. Tách bạch rõ phần đo trên phần cứng thật và phần chạy trên bộ mô phỏng trace.
7. Đồng bộ 100% giữa bản tiếng Việt và bản tiếng Anh (nếu duy trì song ngữ).
8. Toàn bộ kiểm thử tự động (chống rò rỉ tương lai, bất biến hạch toán, rollback) đạt **100% PASS**.
9. Lưu đủ script tái chạy + dữ liệu kết quả + hạt giống ngẫu nhiên để phản biện có thể tái lập.
10. Cho **Codex chạy phản biện độc lập ở chế độ chỉ đọc (`read-only`)** kèm toàn bộ mã nguồn và CSV để bắt nốt lỗi logic/số liệu trước khi bấm nút nộp bài.
