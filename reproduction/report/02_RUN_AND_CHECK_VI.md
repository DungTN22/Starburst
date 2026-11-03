# 02 — CÁCH CHẠY VÀ KIỂM TRA KẾT QUẢ

Mục đích của hướng dẫn là giúp người đọc tạo lại số liệu từ simulator rồi kiểm tra số liệu đó trước khi đưa vào báo cáo. Có hai thao tác khác nhau: chạy mô phỏng tạo checkpoint mới và dựng lại hình từ checkpoint đã có. Nếu chỉ muốn xem lại kết quả đã chạy, chuyển đến mục 5; không cần chạy lại toàn bộ thí nghiệm.

## 1. Chuẩn bị môi trường và dữ liệu

Các lệnh dưới đây dùng Windows PowerShell tại C:\Starburst, nhánh phuc. Mỗi dòng lệnh được thực hiện riêng. Tạo môi trường một lần; trong các phiên sau dùng lại .venv. Python 3.13 là phiên bản đã dùng để kiểm tra các lệnh dry-run trong lần cập nhật này.

```powershell
Set-Location C:\Starburst
python3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r reproduction/requirements.txt
```

Chuẩn bị hai nguồn trace: Helios Venus phải có cluster_log.csv; Philly phải có cluster_job_log. Trên máy đã chạy thí nghiệm, chúng nằm trong hai thư mục sau. Nếu dùng máy khác, thay đường dẫn bằng nơi lưu trace thực tế.

```powershell
Test-Path C:\Users\hongp\HeliosData\data\Venus\cluster_log.csv
Test-Path C:\Users\hongp\philly-traces\trace-data\cluster_job_log
```

Cả hai lệnh phải trả True. Với Ralph và các renderer 9–16, mã hiện tại đọc trace từ các vị trí dưới thư mục người dùng: HeliosData/data/Venus và philly-traces/trace-data. Các runner 7–9 cho phép truyền --trace-dir. Không chỉ sửa đường dẫn chạy rồi quên đường dẫn mà renderer dùng để kiểm tra hash.

## 2. Kiểm tra cấu hình trước khi chạy

Dry-run chỉ liệt kê cấu hình, không chạy simulator và không tạo kết quả khoa học. Dùng bước này để kiểm tra đúng bộ thí nghiệm trước khi dành thời gian chạy đầy đủ.

```powershell
.\.venv\Scripts\python.exe reproduction/fig07/run_helios.py --dry-run
.\.venv\Scripts\python.exe reproduction/fig07/run_philly.py --dry-run
.\.venv\Scripts\python.exe reproduction/fig08/run_fig8.py --dataset helios --dry-run
.\.venv\Scripts\python.exe reproduction/fig08/run_fig8.py --dataset philly --dry-run
.\.venv\Scripts\python.exe reproduction/ralph_figures.py --dry-run
```

Số cấu hình kỳ vọng: Hình 7 là 160 Helios và 160 Philly; Hình 8 là 73 Helios và 80 Philly; Hình 9 là 156; Hình 10 là 88 + 74; Hình 11 là 224; Hình 12 là 96; Hình 13 là 56 Helios + 53 Philly; Hình 14 là 192; Hình 15 là 208; Hình 16 là 51 scheduling + 34 binpacking. Các số này là tổng lượt cần chạy, không phải số lượt đã hoàn tất.

Riêng Hình 7 dùng 32 kích thước cluster × 5 policy. Giữ nguyên danh sách node của tác giả, kể cả việc không có node 128. Hình 7 phát lại trace thực; Hình 8–10 và một số ablation dùng workload tổng hợp từ phân bố trace. Không dùng cùng một bộ tham số cho mọi hình; seed, arrival rate và cơ chế cần bật được ghi trong tab của từng hình.

## 3. Chạy thử rồi chạy đầy đủ

3.1. Chạy thử Hình 7 để kiểm tra khả năng đọc trace và chạy simulator. Lượt này chỉ có 2.000 job và một kích thước cluster; ảnh tạo ra không dùng làm kết quả tái lập bài báo.

```powershell
.\.venv\Scripts\python.exe reproduction/fig07/run_helios.py --trace-dir C:\Users\hongp\HeliosData\data\Venus --nodes 64 --limit 2000 --warmup 100 --workers 1 --out reproduction_results/smoke_fig07
```

3.2. Chạy Hình 7 đầy đủ. Hai lệnh dưới đây dùng thư mục output mới để người đọc tự tái lập, tách khỏi các kết quả đã dùng trong báo cáo. Chạy từng lệnh và đợi hoàn tất. Mặc định giữ toàn bộ trace, seed 1994, warmup 5.000 job ở mỗi đầu và 32 kích thước cluster.

```powershell
.\.venv\Scripts\python.exe -u reproduction/fig07/run_helios.py --trace-dir C:\Users\hongp\HeliosData\data\Venus --workers 2 --out reproduction_results/reproduce_fig07_helios
.\.venv\Scripts\python.exe -u reproduction/fig07/run_philly.py --trace-dir C:\Users\hongp\philly-traces\trace-data --workers 2 --out reproduction_results/reproduce_fig07_philly
```

3.3. Chạy Hình 8 đầy đủ. Mỗi cấu hình dùng 300.000 job, seed 1337, cluster 64 node; runner tự tạo thư mục helios_300000 hoặc philly_300000 bên trong --out. Hình 8 tự lưu checkpoint sau mỗi cấu hình và vẽ tiến độ.

```powershell
.\.venv\Scripts\python.exe -u reproduction/fig08/run_fig8.py --dataset helios --trace-dir C:\Users\hongp\HeliosData\data\Venus --out reproduction_results/reproduce_fig08
.\.venv\Scripts\python.exe -u reproduction/fig08/run_fig8.py --dataset philly --trace-dir C:\Users\hongp\philly-traces\trace-data --out reproduction_results/reproduce_fig08
```

3.4. Chạy Hình 9 và hàng đợi Hình 10–16. Các lệnh này dùng output cố định mà renderer tương ứng đang đọc. Nếu đã có kết quả, phải kiểm tra manifest và tiến trình trước khi chạy lại.

```powershell
.\.venv\Scripts\python.exe -u reproduction/fig09/run_fig9.py --trace-dir C:\Users\hongp\HeliosData\data\Venus --out reproduction_results/fig09
.\.venv\Scripts\python.exe -u reproduction/ralph_figures.py
```

Ralph chạy lần lượt các sweep 10–16, ghi status.json, journal.jsonl và checkpoint. Ralph hiện chưa tự hoàn thành toàn bộ bước dựng hình, đối chiếu và cập nhật Docs; sau mỗi sweep vẫn phải làm mục 5–8. Thông báo simulation_complete chỉ xác nhận bước mô phỏng.

## 4. Theo dõi tiến độ và chạy tiếp sau gián đoạn

```powershell
Get-CimInstance Win32_Process | Where-Object { $_.Name -match 'python' -and $_.CommandLine -match 'ralph_figures|run_fig8|run_fig9|run_helios|run_philly' } | Select-Object ProcessId,CommandLine
Get-Content reproduction_results/ralph/status.json
Get-Content reproduction_results/ralph/journal.jsonl -Tail 5
```

Dùng PID và command line để xác nhận đúng tiến trình; chỉ đọc status cũ không chứng minh chương trình còn chạy. Với Hình 8, đếm checkpoint run_*.pkl đã ghi xong trong đúng thư mục dataset. Dòng START là chỉ số cấu hình trong grid; do runner ưu tiên một số cấu hình, START 70/80 không có nghĩa đã xong 70 lượt.

Nếu chương trình dừng: đọc stdout/stderr và log của cấu hình đang chạy, xác định nguyên nhân, rồi kiểm tra manifest trước khi resume. Hình 7 cần thêm --resume vào đúng lệnh trước đó, giữ nguyên --out và tham số. Hình 8, Hình 9 và Ralph tiếp tục bằng cách chạy lại đúng lệnh; chúng kiểm tra manifest và dùng checkpoint đã hoàn tất. Với Ralph, nếu còn lock.json nhưng PID đã chết, xác minh không còn controller nào trước khi xử lý lock cũ. Không xóa lock khi tiến trình còn hoạt động.

Hash mismatch nghĩa là dữ liệu hoặc mã nguồn không còn trùng với nguồn đã tạo checkpoint. Không bỏ qua lỗi hoặc sửa manifest để ép khớp. Muốn chạy với nguồn mới thì dùng bộ output mới; muốn tiếp tục bộ cũ thì khôi phục đúng nguồn tương ứng. Giữ nguyên output và log để có thể truy nguyên.

## 5. Dựng hình từ kết quả local

Hình 7 được runner dựng tự động sau khi hoàn tất, gồm summary.csv, checks.json và figure7_helios hoặc figure7_philly ở định dạng PNG/PDF/SVG. Hình 8 có thể dựng lại bằng lệnh dưới; biến môi trường phải chỉ đến đúng thư mục cha đã dùng trong --out. Các lệnh mục này đọc kết quả có sẵn, không chạy lại lịch thực thi của job.

```powershell
$env:STARBURST_FIG8_RESULTS = 'C:\Starburst\reproduction_results\reproduce_fig08'
.\.venv\Scripts\python.exe reproduction/fig08/plot_fig8.py
.\.venv\Scripts\python.exe reproduction/fig08/audit_raw_results.py
```

Lệnh audit Hình 8 kiểm tra các checkpoint full 300.000 job đang có. Báo all_passed chỉ nói những checkpoint đã đọc đạt kiểm tra; vẫn phải đếm đủ 73/80 để kết luận hoàn tất hai sweep.

Với Hình 9–16, chọn lệnh của hình cần xem. Renderer đọc checkpoint từ reproduction_results/fig09 hoặc các thư mục sweep trong reproduction_results/ralph, kiểm tra rồi thực thi cell vẽ của notebook tương ứng.

```powershell
.\.venv\Scripts\python.exe reproduction/render_fig09.py
.\.venv\Scripts\python.exe reproduction/render_fig10_waiting.py
.\.venv\Scripts\python.exe reproduction/render_fig10_oo.py
.\.venv\Scripts\python.exe reproduction/render_fig11.py
.\.venv\Scripts\python.exe reproduction/render_fig12.py
.\.venv\Scripts\python.exe reproduction/render_fig13.py --dataset helios
.\.venv\Scripts\python.exe reproduction/render_fig13.py --dataset philly
.\.venv\Scripts\python.exe reproduction/render_fig14.py
.\.venv\Scripts\python.exe reproduction/render_fig15.py
.\.venv\Scripts\python.exe reproduction/render_fig16.py --panel scheduling
.\.venv\Scripts\python.exe reproduction/render_fig16.py --panel binpacking
```

Đầu ra trình bày của các renderer nằm dưới reproduction/report/fig09_local, fig10_local, …, fig16_local; các nhánh Hình 13 và 16 có thư mục con riêng. Hình 11–16 hỗ trợ --audit-only để kiểm tra phần đã có; kết quả audit một phần không thay thế hình full. diagnostic_local.png của Ralph là ảnh theo dõi, không phải hình tương ứng trong bài báo.

## 6. Kiểm tra kết quả có đáng tin hay không

Bước 1 — Kiểm tra nguồn: manifest phải ghi đúng dataset, hash trace, hash mã nguồn và grid cấu hình. Đối chiếu số job, seed, warmup, tài nguyên mỗi node và các cơ chế bật/tắt với tab thí nghiệm. Đủ số file chưa đủ; phải đúng và không trùng cấu hình.

Bước 2 — Kiểm tra metric: đọc checks.json, metrics.csv hoặc summary.csv. JCT là thời gian từ khi job đến đến khi hoàn tất: JCTᵢ = startᵢ − arrivalᵢ + runtimeᵢ. Với output có mảng từng job, tính lại mean hoặc phân vị trên đúng cửa sổ warmup của tác giả, rồi so với metric lưu. Các renderer có kiểm tra độc lập sẽ ghi sai lệch vào checks/audit. Hình 9 chỉ giữ scalar nên chưa thể kiểm tra lại JCT từng job.

Bước 3 — Kiểm tra công thức vẽ: phân biệt chi phí cloud thô, tiết kiệm USD, tỷ lệ tiết kiệm và giá trị đã chuẩn hóa. Hình 7 dùng tiết kiệm (%) = 100 × (1 − cost_policy/cost_No-Wait), đồng thời giữ quy tắc ngưỡng chi phí nhỏ trong notebook; phép đổi tiết kiệm sang USD dùng hệ số 2,5 của code phát hành. Hình 9 lấy chênh lệch chi phí so No-Wait rồi chuẩn hóa theo cực đại chung của sweep. Không dùng công thức của Hình 7 cho mọi hình. Một trục 0–1 sau chuẩn hóa không phải số USD tuyệt đối.

Bước 4 — Kiểm tra ảnh: đúng số panel, đúng policy, hệ trục, đơn vị, legend và chiều tốt/xấu của metric. Trên Pareto, JCT thấp hơn và chi phí thấp hơn là tốt hơn. Với hình biểu diễn tiết kiệm, tiết kiệm cao hơn mới tốt hơn. Nét liền/đứt phải được giải thích theo từng hình; ở so sánh OO, cả hai kiểu nét có thể đều là kết quả local.

Hai lưu ý đã phát hiện: Philly Hình 7 có tổng GPU-hours khớp nhưng khoảng thời gian trace chưa khớp hằng số notebook; phải giữ cảnh báo khi diễn giải tải hệ thống. Hình 12 có nhãn 50% trong notebook nhưng phép tính là mean; không gọi đó là median. Mức sai số kiểm tra số học nhỏ chỉ chứng minh phép tính nhất quán, không chứng minh đúng mô hình thực tế hoặc khớp bài báo.

## 7. Đối chiếu trực tiếp với bài báo

Đặt PDF bài báo tại một đường dẫn còn truy cập được. Với Hình 8, sau khi có checkpoint local và thiết lập STARBURST_FIG8_RESULTS ở mục 5, thực hiện:

```powershell
.\.venv\Scripts\python.exe reproduction/fig08/extract_reference_curves.py
.\.venv\Scripts\python.exe reproduction/fig08/verify_paper_figure.py --paper 'C:\Starburst\atc24-luo.pdf'
.\.venv\Scripts\python.exe reproduction/fig08/compare_fig8.py
```

Đường dẫn PDF trên là vị trí cần người chạy đặt file, không khẳng định file đang có sẵn. verify_paper_figure trích trực tiếp Hình 8 trong bài báo; PDF hình riêng trong repo chỉ là nguồn tham khảo và có đường No-TE khác bài báo. Đọc figure8_overlay.png cùng figure8_point_comparison.csv; không kết luận bằng ảnh chồng đường cong đơn thuần.

Ghi rõ mức đối chiếu đã đạt: (a) giống xu hướng; (b) gần đường hoặc tọa độ trích từ PDF; (c) khớp metric của cùng một cấu hình, cùng nguồn và cùng chuẩn hóa. Tọa độ gần một đoạn Pareto không chứng minh hai điểm dùng cùng waiting factor. Với các hình chưa có so sánh số từng điểm từ bài báo, ghi “đã dựng từ local, chưa đối chiếu số từng điểm”, dù sweep và kiểm tra nội bộ đã đạt.

## 8. Lưu bằng chứng và ghi thời gian chạy

Mỗi tab hình cần lưu: ảnh local, CSV metric, checks/audit, câu lệnh, commit nguồn, manifest và phạm vi kiểm chứng. Chỉ đưa code, ảnh, bảng và báo cáo gọn lên nhánh phuc; trace, jobs.pkl, checkpoint .pkl/.pkl.gz và log lớn giữ ở máy chạy.

Ghi thời điểm bắt đầu/kết thúc theo Asia/Saigon khi có log; số cấu hình thành công/tổng; tổng seconds của cấu hình thành công; thời gian kiểm tra và dựng hình nếu đã đo. Tách thời gian lịch từ bắt đầu đến kết thúc với thời gian bị ngắt/retry. Tổng thời lượng các cấu hình chạy song song không phải elapsed thực. Nếu thiếu timestamp hoặc không đo thời gian vẽ, ghi rõ thiếu dữ liệu, không suy ra từ thời gian sửa file.

Chỉ công bố mức hoàn thành tương ứng bằng chứng: chạy đủ cấu hình → kiểm tra nội bộ đạt → dựng đúng notebook → đối chiếu bài báo → lưu ảnh và báo cáo. Các kết quả cụ thể, thời gian đã đo và giới hạn hiện tại xem tại tab của từng hình; hướng dẫn này mô tả cách thực hiện, không thay thế bảng trạng thái.
