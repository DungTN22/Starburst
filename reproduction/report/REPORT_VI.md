# Báo cáo tái lập Figure 7 và Figure 8 — Starburst

Ảnh chụp trạng thái ngày 27/10/2026. Code chạy thí nghiệm và kiểm chứng nằm ở [reproduction](../README.md). Báo cáo này phân biệt kết quả mô phỏng mới, hình tham chiếu của bài báo và việc khôi phục ảnh có sẵn trong notebook. Không coi khôi phục ảnh output là chạy lại thí nghiệm.

## Figure 7 — kết quả Helios

Đã chạy raw trace Helios Venus với **170,384 job, 32 kích thước cluster và 160 cấu hình** (5 policy mỗi kích thước). Seed 1994, warmup 5.000 job mỗi đầu. Trace SHA256: `41153105b5a1beedfc9f3d5151126d8a2b446ba5699a60a41522a6795e726cac`. Các tổng GPU-hour và thời gian arrival khớp hằng số notebook tác giả; đủ tất cả cặp policy/node và metric chính hữu hạn.

![Figure 7: kết quả mô phỏng local trên Helios](figures/figure7_helios_local.png)

Ảnh trên được vẽ lại từ summary của lượt chạy local đầy đủ, không phải ảnh tham chiếu của bài báo. Chưa có đối chiếu số từng điểm với log gốc tác giả cho Figure 7. Không sử dụng ảnh chụp local trước đây làm ảnh “paper” trong phép chồng. Figure 7 Philly mới được kiểm tra pipeline rút gọn; chưa có kết quả full trong báo cáo này.

Ví dụ tại 64 node, tính so với No-Wait local:

| policy                |   avg_jct |   cost_reduction_pct |   jct_increase_pct |
|:----------------------|----------:|---------------------:|-------------------:|
| No-Wait               |    1.5049 |               0.0000 |             0.0000 |
| Constant-Wait         |    1.5239 |               4.8517 |             1.2655 |
| Constant-Wait + No-SJ |    1.5087 |              -2.3329 |             0.2577 |
| Starburst             |    1.5341 |              67.4473 |             1.9460 |
| Starburst (No-TE)     |    1.5347 |              59.5798 |             1.9806 |

Chi phí USD trong hình dùng hệ số 2,5 của notebook gốc; không phải bảng giá cloud hiện tại. Bảng số đầy đủ: [figure7_helios_summary.csv](evidence/figure7_helios_summary.csv); [manifest](evidence/figure7_helios_manifest.json); [checks](evidence/figure7_helios_checks.json).

## Figure 8 — đối chiếu trực tiếp với bài báo

Ảnh/bảng trong snapshot này gồm **Philly 40/80** và **Helios 58/73**, tổng 98/153 cấu hình. Mỗi cấu hình dùng 300.000 job sinh từ trace, seed 1337, CV=1, FIFO/first-fit, 64 node × 8 GPU và 48 CPU/node. Arrival: Philly 32, Helios 36 job/giờ. Giữ nguyên quy tắc warmup của simulator tác giả. **Sweep chưa hoàn tất.**

![Figure 8: nét liền/chấm local, nét đứt từ bài báo](figures/figure8_local_vs_paper.png)

Nét liền/chấm là số đo simulator mới; nét đứt là path vector trích trực tiếp từ **Figure 8 của PDF bài báo, trang PDF 11/trang in 46**. Cùng màu biểu thị cùng policy. Đã kiểm tra hệ trục, đọc đủ 8 đường và xác minh hash nguồn. Bảy đường giống PDF figure trong repo, riêng Helios No-TE khác; bản so sánh này dùng đường từ bài báo.

Có **90/92 điểm local nằm trong khung trục trùng một đỉnh cùng policy của bài báo trong phạm vi 1e-7 trên cả hai tọa độ**. 6 điểm ngoài khung vẫn giữ trong CSV và có cột đánh dấu.

Ngưỡng trên chỉ nhận biết trùng tọa độ sau làm tròn PDF, không phải tiêu chuẩn thống kê. Nhiều cấu hình bão hòa có thể tạo cùng tọa độ. PDF không ghi waiting factor tại từng đỉnh và không chứa chi phí tuyệt đối. Các độ lệch tới hình chiếu trên đường cong không phải sai số giữa hai cấu hình được ghép cặp. Mẫu số chuẩn hóa local dùng max của các cấu hình hoàn tất và có thể thay đổi khi đủ sweep.

Các điểm trong khung chưa trùng đỉnh, được giữ nguyên:

| dataset   | label                 |   waiting_factor |    avg_jct |   normalized_cloud_cost |
|:----------|:----------------------|-----------------:|-----------:|------------------------:|
| helios    | Constant-Wait + No-SJ |      20.00000000 | 1.88610489 |              0.28979146 |
| helios    | Starburst (No-TE)     |       0.75000000 | 1.60562192 |              0.04901876 |

Factor 20 có trong shell script, nhưng chưa tìm thấy đỉnh tương ứng trong bài báo. Factor 0,75 xuất hiện sau khi sửa lỗi gõ `inear_capacity...`; không trùng đỉnh không có nghĩa mô phỏng sai. Factor 0,2 No-TE khớp bài báo. Lượt phụ 0,25 theo điều kiện marker notebook khớp PDF figure của repo nhưng không trùng đỉnh trong bài báo, và được giữ riêng khỏi 153 cấu hình. Không xóa/đổi điểm để ép hình khớp.

Kiểm tra độc lập mảng output: **76 checkpoint**, mỗi checkpoint đủ 300.000 job; tính lại JCT từ `start - arrival + runtime` cho sai lệch lớn nhất **1.879e-12 giờ** so với metric đã lưu. Quy tắc warmup inclusive trong simulator chọn 290.001 job để tính JCT; giữ nguyên để đối chiếu mã gốc. Phạm vi audit có thể nhỏ hơn snapshot vì các tiến trình vẫn đang tạo checkpoint mới.

## Dữ liệu bằng chứng và giới hạn

- [Bảng đối chiếu từng điểm Figure 8](evidence/figure8_point_comparison.csv) và [bảng tổng hợp](evidence/figure8_comparison_summary.csv).
- [Tọa độ Figure 8 trích từ bài báo](evidence/paper_figure8_curve_vertices.csv), [xác minh PDF](evidence/paper_figure_verification.json) và [provenance](evidence/author_pdf_provenance.json).
- [Kiểm tra mảng output](evidence/raw_result_audit.json) và [trạng thái snapshot](evidence/snapshot.json).

Các ảnh trong báo cáo là snapshot cố định, không tự cập nhật khi mô phỏng nền chạy tiếp. Log số gốc của tác giả chưa truy cập được (HTTP 403). Chưa kết luận tái lập toàn bộ hai hình. Không đưa raw trace, full PDF bài báo hay checkpoint pickle vào commit này.

## Kiểm tra code trước khi công bố

Đã chạy pipeline rút gọn cho cả Figure 7 Helios/Philly (2.000 job, warmup 100, 64 node, đủ 5 policy) và Figure 8 Helios/Philly (20.000 job, warmup 5.000, một cấu hình mỗi trace). Đây là kiểm tra tính chạy được của code, không phải bằng chứng full bổ sung. Đã kiểm tra số lượng grid, đường dẫn tương đối, phép trích vector và xuất hình chồng bằng code chuẩn bị công bố.

## Figure 9 — sweep local hoàn tất ngày 01/11/2026

Đã hoàn tất **156/156 cấu hình** (26 arrival rate × 6 policy), mỗi cấu hình 300.000 job, Helios synthetic, seed 1994, 64 node × 8 GPU, 48 CPU/node, warmup 5.000. Kiểm tra lại grid bằng filter gốc, index/policy/arrival/job count, metric hữu hạn, hash trace và năm file nguồn so với manifest đều đạt. Không chạy lại sweep đã hoàn tất.

![Figure 9 — kết quả simulator local, vẽ bằng notebook tác giả](fig09_local/figure9_local.png)

Ảnh dùng đúng cells 3–4 của `fig9_ablate_waiting_policy.ipynb`. Trục X dùng arrival × trung bình GPU-runtime / 512. Trục Y trái là 2,5 × (cost No-Wait − cost policy), rồi chia cho giá trị lớn nhất của toàn bộ sweep. Vì đã đủ 156 cấu hình, mẫu số snapshot này không còn là mẫu số của sweep dở dang. Nhãn “Cost Savings ($)” được giữ theo notebook, nhưng các giá trị 0–1 thực tế đã chuẩn hóa, không phải USD tuyệt đối. [Metrics](fig09_local/metrics.csv), [checks](fig09_local/checks.json). Chạy lại bước kiểm tra/vẽ: `python reproduction/render_fig09.py`.

Đã đối chiếu trực quan với Figure 9 ở trang PDF 12/trang in 47 của bài báo (SHA-256 `12cfc750c192201ac604302e6c899b746e5f5957ba1b0933946ae634ae06dbc9`): đường tiết kiệm có đỉnh gần tải 1, Compute-Wait cao nhất rồi Star-Wait; Constant-Wait có mức tiết kiệm thấp và JCT gần No-Wait. Đây là đối chiếu xu hướng, **chưa có kiểm chứng sai số từng điểm từ PDF**. Chẳng hạn tại arrival 48 (s = 0,995837), Compute-Wait local có JCT 1,668177 giờ, tăng 4,8879% so với No-Wait 1,590438 giờ; văn bản bài báo nêu khoảng 6% tại s = 1. Giữ nguyên sai khác này, không điều chỉnh số để ép khớp.

Giới hạn kiểm tra: runner Figure 9 chỉ lưu metric scalar, không lưu mảng từng job, nên chưa thể tính lại độc lập JCT từ các checkpoint này. Việc kiểm tra hash và đủ cấu hình không thay thế kiểm tra đó. Ralph vẫn tiếp tục sweep OO/No-OO và các hình kế tiếp; Figure 7 Philly và Figure 8 đầy đủ vẫn còn thiếu.

## Figure 11 — local hoàn tất 224/224

Đã chạy và kiểm tra đủ **224/224 cấu hình**, mỗi cấu hình có 83.154 job từ trace Philly thực. Hash nguồn/trace, cấu hình và scalar đối chiếu full output đều đạt. Tính lại JCT từ mảng job cho sai lệch lớn nhất **1,430 × 10⁻¹³ giờ**. Ảnh dùng đúng cells 3–4 notebook Figure 11.

![Figure 11 — local OO/No-OO](fig11_local/figure11_local.png)

Nét liền là OO, nét chấm là No-OO; cả hai đều local. Trục tiết kiệm đã chuẩn hóa theo trị tuyệt đối max toàn sweep dù giữ nhãn dollar của notebook. So trực quan Figure 11 trang PDF 12/trang in 47 cho xu hướng tương tự, chưa xác minh sai số từng điểm. Không phải mọi policy đều được cải thiện: tại 64 node, Constant-Wait OO có cost 249197,217778 cao hơn No-OO 243469,308611, trong khi JCT giảm từ 4,111219 xuống 4,028625 giờ. Compute-Wait OO có cost 171574,055556 thấp hơn No-OO 213498,089167, JCT tăng nhẹ từ 3,968578 lên 3,969213 giờ.

[Checks](fig11_local/checks.json), [audit](fig11_local/audit.csv), [metrics](fig11_local/metrics.csv). Vẽ lại: python reproduction/render_fig11.py. Đã cập nhật tab 11 Google Docs, chèn ảnh local. Ralph tiếp tục Figure 12. Kế hoạch chạy và cập nhật tài liệu: [RALPH_PLAN_VI.md](../RALPH_PLAN_VI.md).

## Figure 10 — ablation waiting policy và out-of-order

### Cập nhật mô phỏng local ngày 01/11/2026

Sweep waiting-policy Pareto đã hoàn thành **88/88 cấu hình riêng biệt**, mỗi cấu hình 300.000 job. Hai cấu hình trùng hoàn toàn trong script được chạy một lần; lỗi gõ `contant-0.25` được sửa và ghi vào manifest. Panel dưới được vẽ từ checkpoint local bằng đúng cells 3 và 4 của notebook Figure 10, không phải ảnh PDF tham chiếu.

![Figure 10a — mô phỏng local đầy đủ waiting-policy Pareto](fig10_local/figure10a_waiting_policy_local.png)

Đã tính lại mean JCT từ mảng job của cả 88 checkpoint; sai lệch lớn nhất so với metric simulator là **1,823 × 10⁻¹² giờ**. [Checks](fig10_local/checks.json), [metrics](fig10_local/waiting_policy_metrics.csv), [audit](fig10_local/waiting_policy_audit.csv). Đây là kiểm tra nội bộ output, chưa phải kiểm chứng sai số với bài báo. Nhãn Cloud Cost (%) được giữ theo notebook tác giả, dù số trên trục là tỷ lệ 0–1.

### Panel OO/No-OO đã hoàn tất

Đã viết lại tab “10 Pareto và OO” trong Google Docs ngày 01/11/2026, gồm mục tiêu, khái niệm Pareto/OO/JCT, cách đọc, bảng tham số, cách chạy, kết quả, giới hạn kiểm chứng và cả hai ảnh local. Đã xác nhận ảnh hiển thị và Saved to Drive. Bản nội dung dự phòng: [figure10_docs.html](figure10_docs.html).

Sweep thứ hai đã hoàn tất **74/74 cấu hình**, mỗi cấu hình 300.000 job Philly synthetic, seed 1337. Đã kiểm tra hash trace và toàn bộ nguồn trong manifest, cấu hình từng checkpoint, số job và metric hữu hạn. Tính lại JCT từ mảng output của cả 74 cấu hình cho sai lệch lớn nhất **5,912 × 10⁻¹² giờ**.

![Figure 10b — kết quả local OO/No-OO](fig10_local/figure10b_oo_local.png)

Ảnh vẽ bằng đúng cells 7–8 notebook Figure 10. Nét liền là OO, nét đứt là No-OO; **cả hai đều là mô phỏng local**, không phải một nét từ bài báo. Chi phí chia cho max của 74 cấu hình, mẫu số 257219,459722 simulator units. Các điểm marker giữ đúng factor notebook: Compute-Wait 0,08 và Star-Wait 0,8. Ở marker Compute-Wait, OO giảm cost từ 114709,201667 xuống 35739,578889 và JCT từ 4,141421 xuống 4,105550 giờ; Star-Wait tương ứng 175342,326944 xuống 39740,501111 và 4,306546 xuống 4,129397 giờ.

Đối chiếu trực quan Figure 10b ở trang PDF 12/trang in 47 cho cùng xu hướng OO kéo đường chi phí–JCT xuống và sang trái. Chưa trích tọa độ từng điểm bài báo để xác minh sai số; **đủ sweep và kiểm tra nội bộ không đồng nghĩa tái lập số liệu bài báo chính xác**. [Checks](fig10_local/oo_checks.json), [metrics](fig10_local/oo_metrics.csv), [audit](fig10_local/oo_audit.csv). Vẽ lại bằng `python reproduction/render_fig10_oo.py`. Ralph đã chuyển tiếp sang sweep Figure 11 (224 cấu hình).

Ảnh hai panel dưới đây được ghép từ các PDF Figure 10 đã có trong checkout upstream: `waiting_policies_ablation.pdf` và `loop_pareto.pdf`. Panel trái là ablation waiting policy; panel phải so sánh OO và No-OO trên đường Pareto. Đây là ảnh tham chiếu/khôi phục output của notebook tác giả, chưa được gắn nhãn là một lượt simulator mới nếu chưa có đủ log 300.000 job tương ứng.

![Figure 10: ba subplot liên tiếp — waiting-policy ablation và out-of-order ablation](figures/figure10_three_panels.png)

Nguồn code: `simulator_scripts/fig10.sh` và `skyburst/notebooks/fig10_ablate_pareto.ipynb`. Để chạy lại từ đầu, cần trace Helios/Philly, tạo log bằng `run_simulator_sweep.py`, sau đó nạp log vào notebook và gọi `simulator_plotting_fn` như trong notebook. Các policy và tham số phải giữ nguyên script; không dùng ảnh PDF để tạo lại số liệu.

## Figure 12 — hoàn tất 96/96 và cập nhật Docs

Đã chạy đủ 96 cấu hình (32 node × 3 policy), 170.384 job Helios thực mỗi cấu hình, seed 1994, warmup 5.000. Hash nguồn/trace và cấu hình khớp manifest. Tính lại mean JCT/mean wait, P90/P99 chờ và JCT theo nearest và cap 99_wait=24 giờ cho sai lệch tối đa **9,004 × 10⁻¹³ giờ**.

![Figure 12 — bốn panel local](fig12_local/figure12_local.png)

Ảnh dùng cells 3–6, 8–11 notebook tác giả, ghép theo thứ tự chờ90/chờ99/JCT90/JCT99. **Nhãn nét liền 50% trong notebook không khớp metric:** code vẽ mean, không phải median/P50. Giữ nguyên hình để truy nguyên, diễn giải đúng là trung bình. Không thay đổi simulator. P99 waiting có cap 24 giờ trong code gốc.

So trực quan Figure 12 trang PDF 12/trang in 47 cho xu hướng tương tự: P90 wait của Compute/Star gần 0 ở nhiều tải, P99 wait tăng ở nhóm đuôi. Chưa xác minh sai số từng điểm bài báo. Tại 64 node, mean wait Constant/Compute/Star lần lượt 0,019044/0,036718/0,026470 giờ; P90 wait 0,024444/0/0; P99 wait 0,446944/0,416919/0,25. Vì vậy không suy diễn cả phân bố đều cải thiện chỉ từ P90.

[Checks](fig12_local/checks.json), [audit](fig12_local/audit.csv), [metrics](fig12_local/metrics.csv). Vẽ lại: `python reproduction/render_fig12.py`. Đã viết lại tab 12 Docs và chèn ảnh local. Ralph tiếp tục sweep waiting budget Figure 13.

## Figure 13 — Philly đủ 53/53, Helios chưa hoàn tất

Đã dựng panel Philly bằng cells 7–8 notebook tác giả và kiểm tra đủ 53 cấu hình × 300.000 job. Hash nguồn/trace và cấu hình khớp; JCT tính lại lệch tối đa 1,563 × 10⁻¹³ giờ. Chưa xác minh sai số từng điểm bài báo; panel Helios đang mô phỏng nên chưa coi toàn bộ Figure 13 hoàn tất.

![Figure 13 — Philly local](fig13_local/philly/figure13_local.png)

Thời gian Philly theo journal: 23:17:49 ngày 01/11 đến 03:17:47 ngày 02/11/2026 (Asia/Saigon), khoảng lịch 3:59:58. Tổng seconds của các cấu hình thành công 10565,462646 giây (2:56:05), không gồm setup, vẽ, lượt dở dang/retry hoặc khoảng dừng. Không quy chênh lệch toàn bộ thành downtime. Chưa đo riêng thời gian audit/vẽ. Đã bổ sung mục thời gian và ảnh vào tab 13 Google Docs.

[Checks](fig13_local/philly/checks.json), [metrics](fig13_local/philly/metrics.csv), [audit](fig13_local/philly/audit.csv). Chạy lại `python reproduction/render_fig13.py --dataset philly`.

## Figure 13 — hai sweep local đã hoàn tất

Philly 53/53 và Helios 56/56, tổng 109 cấu hình. Helios kiểm tra hash/trace/cấu hình và JCT tính lại sai lệch tối đa 1,823 × 10⁻¹² giờ. Dùng cells 3–4 notebook gốc cho panel Helios. Đã đối chiếu trực quan Figure 13 trang PDF 13/trang in 48: xu hướng đường và marker tương tự; chưa xác minh sai số từng điểm. Các trạng thái thiếu Helios ở phần snapshot phía trên đã được cập nhật bởi mục này.

![Figure 13 — Helios local](fig13_local/helios/figure13_local.png)

Helios bắt đầu 03:17:58 và kết thúc 04:59:21 ngày 02/11/2026 (Asia/Saigon), khoảng lịch 1:41:23; tổng thời lượng cấu hình thành công 6058,511258 giây (1:40:59), không gồm setup/vẽ và thời gian ngoài các cấu hình thành công. Chưa đo riêng audit/vẽ. Đã bổ sung kết quả, ảnh và bảng thời gian cả hai panel trong tab 13 Docs. [Checks Helios](fig13_local/helios/checks.json). Ralph tiếp tục data gravity.

## Figure 14 — data gravity hoàn tất 192/192

83.154 job Philly thực/cấu hình, 32 mức node × 3 policy × DG {-1;0,25 giờ}. Đã kiểm tra hash nguồn/trace, cấu hình, metric và JCT. Mảng runtime lưu trước bước DG nên kiểm tra phải cộng 0,25 giờ đúng cho TIMEOUT-CLOUD; sai lệch lớn nhất 1,288 × 10⁻¹³ giờ. Dựng bằng appendix notebook cells 15–16, đúng Figure 14 trong PDF.

![Figure 14 — data gravity local](fig14_local/figure14_local.png)

Nét liền No-DG, nét chấm DG, đều local. Tiết kiệm so No-Wait không DG cùng node, nhân 2,5 và chia max trị tuyệt đối. Giá trị âm thể hiện cost cao hơn baseline. Mô hình DG cộng 15 phút cố định, không đo truyền mạng thực. So trực quan Figure 14 trang PDF 13/trang in 48 cho xu hướng tương tự; chưa xác minh sai số từng điểm.

Thời gian: 04:59:26 → 06:17:30 ngày 02/11/2026, Asia/Saigon; khoảng lịch 1:18:04; tổng cấu hình thành công 4650,941977 giây (1:17:31). Không gồm setup/vẽ/retry/khoảng dừng; chưa đo riêng audit/vẽ. Đã viết lại tab 14 Docs và chèn ảnh. [Checks](fig14_local/checks.json), [metrics](fig14_local/metrics.csv), [audit](fig14_local/audit.csv). Chạy lại `python reproduction/render_fig14.py`.
# Hình 15 — kết quả full ngày 02/11/2026

Sweep burstiness đã hoàn tất **208/208** lúc 22:12:00 Asia/Saigon. Đã kiểm tra source/trace hash, cấu hình, 300.000 job mỗi lượt và tính lại JCT; sai số lớn nhất 1,580957587066223e-13 giờ. Renderer `reproduction/render_fig15.py` chạy đúng cells 3–4 của `fig14_ablate_robustness.ipynb`. Ảnh local: [figure15_local.png](fig15_local/figure15_local.png); metric/audit/checks cùng thư mục.

Đối chiếu trực quan đúng Hình 15, PDF trang 13/trang in 48: tái hiện đường CV=8 có đỉnh tiết kiệm chuẩn hóa cao hơn và JCT ở vùng tải trung bình/cao thấp hơn CV=1. Chưa trích tọa độ PDF, trạng thái so sánh số học từng điểm vẫn pending. JCT cực đại theo CV 1/2/4/8 lần lượt 4,535257 / 4,523345 / 4,477870 / 4,377489 giờ. Không suy rộng thành JCT giảm tại mọi tải: tại arrival rate 32, CV=8 có JCT 4,161736 so với 4,118196 giờ ở CV=1.

Chi phí tiết kiệm theo notebook là `2.5*(NoWaitCost-StarburstCost)` ghép cùng CV/rate, rồi chia giá trị tiết kiệm lớn nhất của sweep. Nhãn $ giữ từ notebook nhưng số đã chuẩn hóa. Tất cả đường trong ảnh là kết quả local.

Thời gian bắt đầu 02/11/2026 06:17:36, kết thúc 22:12:00; thời gian lịch 15:54:24. Tổng seconds checkpoint thành công 47984.69179272652 (13:19:44.69). Có lượt bị ngắt/resume; chưa đo riêng thời gian gián đoạn/retry/kiểm tra/vẽ, không coi chênh lệch với thời gian lịch là downtime thuần.

Đã viết lại tab **15 Burstiness** (`t.6j8n3z1o3b7w`), chèn ảnh local và xác nhận Saved to Drive, ảnh hiển thị. Bản nội dung: `figure15_docs.html`; bằng chứng local: `figure15_docs_proof.png`. Ralph tiếp tục scheduling Hình 16; toàn kế hoạch chưa hoàn tất.

