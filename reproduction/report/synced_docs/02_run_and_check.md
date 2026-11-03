Nguồn đồng bộ: https://docs.google.com/document/d/1rjhOPMoRO0BcVyg7dYwuV8q6wrOW15Fqd60DylP-9yA/edit?tab=t.8n28022ctkyf

# 02 — CÁCH CHẠY VÀ KIỂM TRA KẾT QUẢ

Mục đích của hướng dẫn là giúp người đọc tạo lại số liệu từ simulator rồi kiểm tra số liệu đó trước khi đưa vào báo cáo.

Có hai thao tác khác nhau:

chạy mô phỏng tạo checkpoint mới và

dựng lại hình từ checkpoint đã có.

 Nếu chỉ muốn xem lại kết quả đã chạy, chuyển đến mục 5; không cần chạy lại toàn bộ thí nghiệm.

## 1. Chuẩn bị môi trường và dữ liệu

Các lệnh dưới đây dùng Windows PowerShell tại C:\Starburst, nhánh phuc. Mỗi dòng lệnh được thực hiện riêng. Tạo môi trường một lần; trong các phiên sau dùng lại .venv. Python 3.13 là phiên bản đã dùng để kiểm tra các lệnh dry-run trong lần cập nhật này.

Set-Location C:\Starburst

python3.13 -m venv .venv

.\.venv\Scripts\python.exe -m pip install -r reproduction/requirements.txt

Chuẩn bị hai nguồn trace:

Helios Venus phải có cluster_log.csv;

Philly phải có cluster_job_log.

 Trên máy đã chạy thí nghiệm, chúng nằm trong hai thư mục sau. Nếu dùng máy khác, thay đường dẫn bằng nơi lưu trace thực tế.

Test-Path C:\Users\hongp\HeliosData\data\Venus\cluster_log.csv

Test-Path C:\Users\hongp\philly-traces\trace-data\cluster_job_log

Cả hai lệnh cần trả True. Ralph và các chương trình vẽ Hình 9–16 đọc trace từ HeliosData/data/Venus và philly-traces/trace-data dưới thư mục người dùng. Các chương trình chạy Hình 7–9 có tùy chọn --trace-dir; khi đổi đường dẫn, cần đồng bộ vị trí mà chương trình vẽ dùng để kiểm tra hash.

## 2. Kiểm tra cấu hình trước khi chạy

Trước khi chạy, kiểm tra danh sách tham số và số cấu hình của từng thí nghiệm bằng tùy chọn --dry-run.

.\.venv\Scripts\python.exe reproduction/fig07/run_helios.py --dry-run

.\.venv\Scripts\python.exe reproduction/fig07/run_philly.py --dry-run

.\.venv\Scripts\python.exe reproduction/fig08/run_fig8.py --dataset helios --dry-run

.\.venv\Scripts\python.exe reproduction/fig08/run_fig8.py --dataset philly --dry-run

.\.venv\Scripts\python.exe reproduction/ralph_figures.py --dry-run

Số cấu hình kỳ vọng:

 Hình 7 là 160 Helios và 160 Philly;

 Hình 8 là 73 Helios và 80 Philly;

 Hình 9 là 156;

 Hình 10 là 88 + 74;

 Hình 11 là 224; Hình 12 là 96;

Hình 13 là 56 Helios + 53 Philly; Hình 14 là 192;

 Hình 15 là 208;

 Hình 16 là 51 scheduling + 34 binpacking. C

ác số này là tổng lượt cần chạy

Hình 7 dùng 32 kích thước cụm × 5 chính sách, giữ nguyên danh sách node của tác giả với node 128 được bỏ trống. Hình 7 phát lại trace thực; Hình 8–10 và một số thí nghiệm thành phần dùng workload sinh từ phân bố trace. Seed, tốc độ đến và cơ chế bật/tắt của mỗi thí nghiệm được ghi tại tab tương ứng.

thử 32 quy mô cụm máy khác nhau, và ở mỗi quy mô thử đủ 5 chính sách.

Trong hình, quy mô cluster được thiết lập bằng số node trong cụm, còn cấu hình mỗi node được giữ cố định:

8 GPU V48 trên mỗi node.

Có 32 mức số node để thử.

Giới hạn không quá 128 node.

cluster là cả phòng máy, node là từng máy trong phòng,

## 3. Chạy thử rồi chạy đầy đủ

3.1. Chạy thử Hình 7 với 2.000 job và một kích thước cụm để kiểm tra việc đọc trace và thực thi chương trình. Kết quả thử được lưu riêng; thí nghiệm đầy đủ thực hiện ở bước 3.2.

.\.venv\Scripts\python.exe reproduction/fig07/run_helios.py --trace-dir C:\Users\hongp\HeliosData\data\Venus --nodes 64 --limit 2000 --warmup 100 --workers 1 --out reproduction_results/smoke_fig07

3.2. Chạy Hình 7 đầy đủ. Hai lệnh dưới đây dùng thư mục output mới để người đọc tự tái lập, tách khỏi các kết quả đã dùng trong báo cáo. Chạy từng lệnh và đợi hoàn tất. Mặc định giữ toàn bộ trace, seed 1994, warmup 5.000 job ở mỗi đầu và 32 kích thước cluster.

.\.venv\Scripts\python.exe -u reproduction/fig07/run_helios.py --trace-dir C:\Users\hongp\HeliosData\data\Venus --workers 2 --out reproduction_results/reproduce_fig07_helios

.\.venv\Scripts\python.exe -u reproduction/fig07/run_philly.py --trace-dir C:\Users\hongp\philly-traces\trace-data --workers 2 --out reproduction_results/reproduce_fig07_philly

### 3.3. Chạy Hình 8 đầy đủ.

Mỗi cấu hình dùng 300.000 job, seed 1337, cluster 64 node; runner tự tạo thư mục helios_300000 hoặc philly_300000 bên trong --out.

Hình 8 tự lưu checkpoint sau mỗi cấu hình và vẽ tiến độ.

.\.venv\Scripts\python.exe -u reproduction/fig08/run_fig8.py --dataset helios --trace-dir C:\Users\hongp\HeliosData\data\Venus --out reproduction_results/reproduce_fig08

.\.venv\Scripts\python.exe -u reproduction/fig08/run_fig8.py --dataset philly --trace-dir C:\Users\hongp\philly-traces\trace-data --out reproduction_results/reproduce_fig08

3.4. Chạy Hình 9 và hàng đợi Hình 10–16. Các lệnh này dùng output cố định mà renderer tương ứng đang đọc. Nếu đã có kết quả, phải kiểm tra manifest và tiến trình trước khi chạy lại.

.\.venv\Scripts\python.exe -u reproduction/fig09/run_fig9.py --trace-dir C:\Users\hongp\HeliosData\data\Venus --out reproduction_results/fig09

.\.venv\Scripts\python.exe -u reproduction/ralph_figures.py

Ralph thực hiện lần lượt các tập cấu hình Hình 10–16, ghi status.json, journal.jsonl và checkpoint. Sau khi có thông báo simulation_complete, tiếp tục dựng hình, kiểm tra và cập nhật báo cáo theo mục 5–8.

## 4. Theo dõi tiến độ và chạy tiếp sau gián đoạn

Get-CimInstance Win32_Process | Where-Object { $_.Name -match 'python' -and $_.CommandLine -match 'ralph_figures|run_fig8|run_fig9|run_helios|run_philly' } | Select-Object ProcessId,CommandLine

Get-Content reproduction_results/ralph/status.json

Get-Content reproduction_results/ralph/journal.jsonl -Tail 5

Kiểm tra PID cùng command line để xác định tiến trình đang thực thi, rồi đối chiếu với status và log. Với Hình 8, tiến độ hoàn tất được đếm bằng số checkpoint run_*.pkl đã lưu trong thư mục dataset. Dòng START cho biết chỉ số cấu hình trong grid; thứ tự thực hiện được runner sắp lại theo mức ưu tiên.

Nếu chương trình dừng: đọc stdout/stderr và log của cấu hình đang chạy, xác định nguyên nhân, rồi kiểm tra manifest trước khi resume. Hình 7 cần thêm --resume vào đúng lệnh trước đó, giữ nguyên --out và tham số. Hình 8, Hình 9 và Ralph tiếp tục bằng cách chạy lại đúng lệnh; chúng kiểm tra manifest và dùng checkpoint đã hoàn tất. Với Ralph, nếu còn lock.json nhưng PID đã chết, xác minh không còn controller nào trước khi xử lý lock cũ. Không xóa lock khi tiến trình còn hoạt động.

Hash mismatch cho biết dữ liệu hoặc mã nguồn khác với nguồn đã tạo checkpoint. Cách xử lý là khôi phục đúng nguồn của bộ cũ hoặc tạo bộ output mới cho nguồn mới. Manifest và log gốc được giữ lại để truy nguyên từng kết quả.

## 5. Dựng hình từ kết quả local

Hình 7 được runner dựng tự động sau khi hoàn tất, gồm summary.csv, checks.json và figure7_helios hoặc figure7_philly ở định dạng PNG/PDF/SVG.

Hình 8 có thể dựng lại bằng lệnh dưới; biến môi trường phải chỉ đến đúng thư mục cha đã dùng trong --out.

Các lệnh mục này đọc kết quả có sẵn, không chạy lại lịch thực thi của job.

$env:STARBURST_FIG8_RESULTS = 'C:\Starburst\reproduction_results\reproduce_fig08'

.\.venv\Scripts\python.exe reproduction/fig08/plot_fig8.py

.\.venv\Scripts\python.exe reproduction/fig08/audit_raw_results.py

Lệnh audit Hình 8 kiểm tra các checkpoint 300.000 job đang có. Trạng thái all_passed cho biết các checkpoint đã đọc đạt kiểm tra. Số lượng cần đạt cho sweep đầy đủ là 73 Helios và 80 Philly.

Với Hình 9–16, chọn lệnh của hình cần xem. Renderer đọc checkpoint từ reproduction_results/fig09 hoặc các thư mục sweep trong reproduction_results/ralph, kiểm tra rồi thực thi cell vẽ của notebook tương ứng.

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

Ảnh và bảng tổng hợp được lưu dưới reproduction/report/fig09_local, fig10_local, …, fig16_local; Hình 13 và 16 có thư mục con cho từng phần. Hình 11–16 có tùy chọn --audit-only để kiểm tra checkpoint hiện có trong lúc sweep chưa đủ. Tệp diagnostic_local.png của Ralph được dùng để theo dõi tiến độ.

## 6. Kiểm tra nguồn, số liệu và biểu đồ

Bước 1 — Kiểm tra nguồn: manifest phải ghi đúng dataset, hash trace, hash mã nguồn và grid cấu hình. Đối chiếu số job, seed, warmup, tài nguyên mỗi node và các cơ chế bật/tắt với tab thí nghiệm. Đủ số file chưa đủ; phải đúng và không trùng cấu hình.

Bước 2 — Kiểm tra metric: đọc checks.json, metrics.csv hoặc summary.csv. JCT là thời gian từ khi job đến đến khi hoàn tất: JCTᵢ = startᵢ − arrivalᵢ + runtimeᵢ. Với output có mảng từng job, tính lại mean hoặc phân vị trên đúng cửa sổ warmup của tác giả, rồi so với metric lưu. Các renderer có kiểm tra độc lập sẽ ghi sai lệch vào checks/audit. Hình 9 chỉ giữ scalar nên chưa thể kiểm tra lại JCT từng job.

Bước 3 — Kiểm tra công thức vẽ: phân biệt chi phí cloud thô, tiết kiệm USD, tỷ lệ tiết kiệm và giá trị đã chuẩn hóa. Hình 7 dùng tiết kiệm (%) = 100 × (1 − cost_policy/cost_No-Wait), đồng thời giữ quy tắc ngưỡng chi phí nhỏ trong notebook; phép đổi tiết kiệm sang USD dùng hệ số 2,5 của code phát hành. Hình 9 lấy chênh lệch chi phí so No-Wait rồi chuẩn hóa theo cực đại chung của sweep. Không dùng công thức của Hình 7 cho mọi hình. Một trục 0–1 sau chuẩn hóa không phải số USD tuyệt đối.

Bước 4 — Kiểm tra ảnh: đúng số panel, đúng policy, hệ trục, đơn vị, legend và chiều tốt/xấu của metric. Trên Pareto, JCT thấp hơn và chi phí thấp hơn là tốt hơn. Với hình biểu diễn tiết kiệm, tiết kiệm cao hơn mới tốt hơn. Nét liền/đứt phải được giải thích theo từng hình; ở so sánh OO, cả hai kiểu nét có thể đều là kết quả local.

Hai sai khác cần lưu ý: Hình 7 Philly có tổng GPU-hours khớp nhưng khoảng thời gian trace khác hằng số notebook, nên phần diễn giải tải hệ thống cần nêu sai khác này. Hình 12 có nhãn 50% trong notebook nhưng phép tính là mean; báo cáo dùng tên “trung bình” cho đại lượng đó. Sai lệch nhỏ khi tính lại metric cho thấy kết quả nhất quán về số học; mức phù hợp với bài báo được đánh giá ở bước đối chiếu riêng.

## 7. Đối chiếu trực tiếp với bài báo

Đặt PDF bài báo tại một đường dẫn còn truy cập được. Với Hình 8, sau khi có checkpoint local và thiết lập STARBURST_FIG8_RESULTS ở mục 5, thực hiện:

.\.venv\Scripts\python.exe reproduction/fig08/extract_reference_curves.py

.\.venv\Scripts\python.exe reproduction/fig08/verify_paper_figure.py --paper 'C:\Starburst\atc24-luo.pdf'

.\.venv\Scripts\python.exe reproduction/fig08/compare_fig8.py

Đặt PDF bài báo vào đường dẫn được truyền sau --paper. Chương trình verify_paper_figure trích trực tiếp Hình 8 trong bài báo; bản PDF hình riêng trong repo được giữ làm tham khảo vì có đường No-TE khác bài báo. Kết quả đối chiếu được đọc từ figure8_overlay.png và figure8_point_comparison.csv.

Kết quả đối chiếu được báo cáo theo bằng chứng đã có: xu hướng đường cong, tọa độ trích từ PDF hoặc metric của cùng một cấu hình. Việc ghép cùng cấu hình cần xác định waiting factor của từng điểm. Với hình đang thiếu dữ liệu tham chiếu từng điểm, báo cáo ghi rõ phần đối chiếu này còn cần bổ sung.

## 8. Lưu bằng chứng và ghi thời gian chạy

Mỗi tab hình cần lưu: ảnh local, CSV metric, checks/audit, câu lệnh, commit nguồn, manifest và phạm vi kiểm chứng. Chỉ đưa code, ảnh, bảng và báo cáo gọn lên nhánh phuc; trace, jobs.pkl, checkpoint .pkl/.pkl.gz và log lớn giữ ở máy chạy.

Ghi thời điểm bắt đầu/kết thúc theo Asia/Saigon khi có log; số cấu hình thành công/tổng; tổng seconds của cấu hình thành công; thời gian kiểm tra và dựng hình nếu đã đo. Tách thời gian lịch từ bắt đầu đến kết thúc với thời gian bị ngắt/retry. Tổng thời lượng các cấu hình chạy song song không phải elapsed thực. Nếu thiếu timestamp hoặc không đo thời gian vẽ, ghi rõ thiếu dữ liệu, không suy ra từ thời gian sửa file.

Kết quả của từng hình được trình bày theo các bước đã hoàn thành: đủ cấu hình, kiểm tra nội bộ, dựng đúng notebook, đối chiếu bài báo và lưu báo cáo. Số liệu, thời gian đo và giới hạn cụ thể nằm tại tab của từng hình.


