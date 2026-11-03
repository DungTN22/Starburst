Nguồn đồng bộ: https://docs.google.com/document/d/1rjhOPMoRO0BcVyg7dYwuV8q6wrOW15Fqd60DylP-9yA/edit?tab=t.xhhpd3qb27ea

# 03. Phương pháp mô phỏng và thực hiện tái lập

Phương pháp thực hiện, công cụ, kết quả và giới hạn

Cập nhật ngày 03/11/2026. Các số liệu tổng hợp trong mục 9 được đối chiếu với checks và trạng thái đã lưu; kết quả chi tiết trình bày tại từng tab hình.

## 1. Mục tiêu và phạm vi

Phần thực nghiệm kiểm tra khả năng tái lập kết quả Starburst từ mã nguồn và dữ liệu công khai.

Chương trình mô phỏng, cách tạo workload, chính sách lập lịch và cách xử lý số liệu của tác giả được dùng để tính lại các chỉ số, rồi đánh giá mức độ phù hợp với bài báo.

Phần này báo cáo kết quả mô phỏng trên máy local. Chi phí và tài nguyên được tính theo mô hình trong chương trình.

Phần mã bổ sung phục vụ việc chạy tiếp sau gián đoạn, lưu nguồn dữ liệu và tham số, kiểm tra kết quả và dựng biểu đồ.

Quy trình tổng quát:

Các hình trong báo cáo có ba vai trò:

• Ảnh tham chiếu: ảnh/PDF có sẵn trong repository hoặc bài báo của tác giả.

• Ảnh local: vẽ từ kết quả của một lượt simulator mới.

• Ảnh đối chiếu: chồng số liệu local với đường tham chiếu trên cùng hệ trục.

Phần phân tích sử dụng biểu đồ vẽ từ kết quả mô phỏng mới. Ảnh tham chiếu và ảnh đối chiếu hỗ trợ đánh giá sự phù hợp với bài báo; số liệu và cấu hình của từng lượt chạy là cơ sở để kết luận.

## 2. Nguồn mã và tổ chức dự án

Baseline upstream: 39a380a451619dd99bb03bbab14b8012f3f2bd4b.

Repository sử dụng: https://github.com/DungTN22/Starburst/tree/phuc

Mã bổ sung: thư mục reproduction/; báo cáo và ảnh: reproduction/report/.

Các thành phần chính của tác giả:

• skyburst/job_generator.py: xử lý trace và sinh workload.

• skyburst/simulator.py: vòng mô phỏng, điều phối sự kiện và tính metric.

• skyburst/cluster.py: mô hình cluster, tài nguyên node và phép thử xếp job.

• skyburst/waiting_policy.py: công thức ngân sách chờ.

• skyburst/filter_config.py: lọc các tổ hợp cấu hình đúng thí nghiệm.

• simulator_scripts/: tham số sweep cho từng hình.

• skyburst/notebooks/: xử lý log, chuẩn hóa và vẽ đồ thị.

Các chương trình chạy thí nghiệm nằm ngoài simulator, phụ trách chọn dữ liệu, quản lý output, lưu checkpoint và kiểm tra kết quả. Manifest ghi cấu hình cùng hash dữ liệu và mã nguồn, giúp xác định phiên bản đã tạo ra mỗi bộ kết quả.

## 3. Tác giả mô phỏng hệ thống như thế nào?

Chương trình dùng mô phỏng sự kiện rời rạc: trạng thái job và tài nguyên được cập nhật tại các thời điểm có sự kiện, như job đến hoặc hoàn tất. Thời gian chạy của job được lấy từ dữ liệu đầu vào để tính lịch thực thi và kết quả.

Mỗi job được mô tả bằng thời điểm đến, thời gian chạy, yêu cầu GPU/CPU, chi phí theo mô hình, trạng thái và thời điểm bắt đầu. Cụm máy gồm nhiều node có tài nguyên giới hạn. Job được xếp khi thỏa điều kiện tài nguyên ở cấp node; tài nguyên trống rải rác trên nhiều node có thể chưa đủ để chạy một job cụ thể.

Tại mỗi thời điểm mô phỏng, chương trình thực hiện:

(1) Thu hồi tài nguyên của job đã hoàn tất trên cluster.

(2) Xử lý job trong queue đã hết ngân sách chờ, chuyển sang cloud theo policy.

(3) Nhận job mới đến và tính deadline từ waiting policy.

(4) Sắp xếp queue theo FIFO hoặc thuật toán được cấu hình.

(5) Thử cấp tài nguyên cho job bằng thuật toán bin-packing.

(6) Áp dụng cơ chế OO, backfill hoặc giới hạn queue nếu cấu hình yêu cầu.

(7) Nhảy đến sự kiện tiếp theo.

Sự kiện tiếp theo là sự kiện xảy ra sớm nhất trong ba loại: có job mới đến, có job trên cụm hoàn tất hoặc có job trong hàng đợi hết hạn chờ. Cách xử lý này cho phép bỏ qua khoảng thời gian không có thay đổi trạng thái.

Đối với job chuyển lên cloud, chương trình xác định thời điểm bắt đầu, thời gian chạy và chi phí theo quy tắc của mô hình. Kết quả phản ánh các giả định đã được lập trình; các yếu tố hạ tầng thực tế chỉ được xét khi có thành phần mô hình tương ứng.

## 4. Các policy và cơ chế Out-of-order

No-Wait: ngân sách chờ bằng 0. Tại sự kiện job đến, simulator vẫn thử xếp vào cluster theo thứ tự xử lý; job không được xếp sẽ chuyển cloud theo cơ chế hết hạn.

Constant-Wait: tất cả job có cùng ngân sách chờ cố định.

Runtime-Wait: ngân sách chờ tỷ lệ với runtime.

Resource-Wait: ngân sách chờ tỷ lệ với số GPU yêu cầu.

Compute-Wait: ngân sách chờ tỷ lệ với chi phí tính toán của job theo mô hình.

Trong code, deadline = arrival + runtime + waiting_budget; thời điểm hết chờ là deadline − runtime. Arrival là thời điểm đến, runtime là thời gian chạy và waiting_budget là thời gian chờ cho phép. Hệ số của từng chính sách được lấy từ script hoặc notebook tương ứng.

Out-of-order (OO) cho phép xét các job phía sau khi job đầu hàng đợi chưa xếp được. Job nhỏ hơn có thể tận dụng phần tài nguyên còn trống, qua đó ảnh hưởng mức sử dụng cụm và thời gian chờ của các job. Khi tắt OO, quá trình xét hàng đợi dừng tại job bị chặn.

Một số cấu hình còn có cơ chế chuyển job, bộ lọc CPU hoặc đưa job dài từ cloud về cụm nội bộ. Các tên Starburst, Star-Wait, Compute-Wait và No-TE được giải thích theo bộ tham số thực tế ở từng hình, vì các cơ chế đi kèm có thể khác nhau.

Ví dụ minh họa: cụm nội bộ kín lúc 10:00 và có đủ tài nguyên lúc 10:20. Job A cần chạy 2 giờ. No-Wait có thể chuyển A lên cloud ngay, còn Constant-Wait 30 phút cho phép A chờ rồi chạy trên cụm lúc 10:20. Trong trường hợp này, lựa chọn thứ hai giảm sử dụng cloud và tăng JCT 20 phút. Các biểu đồ đánh giá sự đánh đổi này trên nhiều job và cấu hình.

## 5. Dữ liệu đầu vào và khả năng lặp lại

Hai nguồn trace chính là Helios Venus và Philly. Helios cần cluster_log.csv; Philly cần cluster_job_log. Loader và bước xử lý của tác giả được giữ để bảo toàn tiêu chí chọn job.

Hình 7 phát lại trace sau xử lý. Với helios_gen và philly_gen, chương trình lấy mẫu đặc điểm job từ trace rồi sinh lại thời điểm đến theo tốc độ đến, CV và seed. Hai cách tạo đầu vào này được tách rõ khi so sánh các thí nghiệm.

Một cấu hình là một tổ hợp workload, kích thước cụm, chính sách, hệ số chờ, thuật toán hàng đợi, cờ loop, threshold và các lựa chọn bổ sung. Mỗi cấu hình xử lý cả tập job. Ví dụ, 156 cấu hình nghĩa là 156 lượt mô phỏng với điều kiện khác nhau.

Seed khởi tạo bộ sinh số ngẫu nhiên và được cố định theo script. Hình 9 dùng seed 1994; các sweep Pareto Hình 10 dùng seed 1337. Để tái tạo kết quả, các lượt chạy còn cần dùng cùng dữ liệu, mã nguồn, tham số và môi trường phần mềm.

Warmup thường đặt 5.000 job ở mỗi đầu. Cửa sổ đo được chọn theo đúng điều kiện chỉ số của tác giả, gồm cả cận trên. Số job được đo được đếm từ mask áp dụng trong code.

## 6. Đã điều chỉnh những gì so với mã ban đầu?

Phần mô phỏng được giữ theo mã tác giả, gồm logic cấp tài nguyên, chính sách chờ, bộ lọc cấu hình và công thức metric trong skyburst/. Các chương trình chạy bổ sung gọi trực tiếp simulator để tạo số liệu, sau đó dùng số liệu đó để vẽ hình.

Phần bổ sung:

• Adapter Python chọn trace và output path, thay cho phụ thuộc môi trường shell ban đầu.

• Manifest lưu grid, seed, hash source và hash trace.

• Checkpoint theo từng cấu hình; ghi file tạm rồi đổi tên khi hoàn tất.

• Resume bỏ qua cấu hình đã hoàn thành khi trạng thái tương thích.

• CSV, log và status để kiểm tra tiến độ và metric.

• Vòng Ralph điều phối lần lượt các sweep, thử lại tối đa 3 lần và giữ lại checkpoint khi lỗi.

• Công cụ dựng hình local, trích đường PDF và so sánh dữ liệu.

Các lỗi tham số đã sửa gồm contant-0.25 → constant-0.25, inear_capacity... → linear_capacity... và dấu nối dòng shell thừa. Cấu hình trùng hoàn toàn được chạy một lần. Danh sách sửa và số cấu hình sau xử lý được lưu để giải thích khác biệt với script phát hành.

Các lượt smoke dùng ít job hoặc ít node để kiểm tra chương trình và được lưu riêng. Kết quả đầy đủ được lấy từ sweep đúng cấu hình. Với checkpoint cũ thiếu hash mã nguồn, khả năng truy nguyên nguồn còn hạn chế; bộ chạy lại có manifest đầy đủ được dùng để bổ sung bằng chứng này.

## 7. Từ metric đến biểu đồ

JCT_i = start_i − arrival_i + runtime_i. Mean JCT lấy trung bình trên tập job đo sau quy tắc warmup.

Tiết kiệm tương đối (%) = 100 × (1 − cost_policy/cost_No-Wait), với baseline cùng điều kiện chạy. Một số notebook áp dụng ngưỡng hoặc cắt giá trị; khi vẽ phải giữ và mô tả đúng quy tắc của hình đó.

Hình 7 dùng hệ số 2,5 trong notebook để đổi chênh lệch chi phí sang USD theo mô hình tác giả.

Hình 9 chia chênh lệch tiết kiệm cho giá trị lớn nhất của tập kết quả. Mốc 1,0 trên trục là mức chuẩn hóa lớn nhất; mẫu số được xác định trên toàn bộ sweep để giữ thang đo nhất quán.

Hình 10 biểu diễn JCT và chi phí cloud khi thay đổi hệ số chờ. Chi phí được chuẩn hóa về thang 0–1, dù nhãn notebook ghi Cloud Cost (%). Các điểm thể hiện sự đánh đổi giữa hai chỉ tiêu theo từng cấu hình.

Mỗi cấu hình tạo một điểm dữ liệu. Chương trình nhóm các điểm theo chính sách và sắp xếp theo biến khảo sát rồi nối thành đường cong. Màu, ký hiệu điểm và kiểu nét giúp phân biệt các nhóm kết quả.

## 8. Quy trình chạy và kiểm chứng

Bước 1: xác nhận source, trace, phiên bản phần mềm và grid từ script gốc.

Bước 2: chạy dry-run để kiểm tra số cấu hình sau filter.

Bước 3: chạy smoke riêng để phát hiện lỗi đường dẫn, loader và output.

Bước 4: chạy full, giữ nguyên tham số và ghi checkpoint.

Bước 5: kiểm tra đủ cặp cấu hình, job count, giá trị hữu hạn và metadata.

Bước 6: khi có mảng job, tính lại JCT để đối chiếu metric đã lưu.

Bước 7: dựng hình từ CSV/checkpoint theo notebook tương ứng.

Bước 8: kiểm tra đơn vị, chuẩn hóa và nguồn đường tham chiếu trước khi đo độ lệch.

Việc kiểm tra có hai mức: kiểm tra nội bộ xác nhận cấu hình và phép tính metric nhất quán; đối chiếu bài báo đánh giá mức phù hợp về xu hướng hoặc số liệu. Kết luận khớp từng điểm cần có điều kiện chạy tương ứng và dữ liệu tham chiếu đủ rõ.

## 9. Kết quả và phạm vi đã xác nhận

Hình 7 Helios đã chạy toàn bộ 170.384 job với 32 kích thước cụm × 5 chính sách, đủ 160 cấu hình. Số cặp chính sách/node và tổng GPU-hours, khoảng thời gian trace đã được kiểm tra với notebook. Tại 64 node, Starburst có JCT trung bình khoảng 1,5341 giờ, giảm chi phí khoảng 67,45% và tăng JCT khoảng 1,95% so với No-Wait local. Philly cũng đủ 160/160 cấu hình trên 83.154 job; tổng GPU-hours khớp nhưng khoảng thời gian trace khác hằng số notebook. Hai nhánh chưa có log số tác giả để đối chiếu từng điểm.

Hình 8 đang được chạy lại trong bộ output có manifest đầy đủ. Tại lần rà soát ngày 03/11/2026, bộ Philly mới có 55/80 checkpoint; bộ Helios cần 73 cấu hình. Bộ kết quả lịch sử đã từng đối chiếu 92 điểm trong khung, trong đó 90 điểm trùng tọa độ một đỉnh cùng chính sách trích từ PDF trong ngưỡng 1e-7. Phép đối chiếu này đánh giá tọa độ đường vẽ; waiting factor của từng đỉnh trong PDF chưa được xác định. Số liệu lịch sử được giữ riêng với bộ chạy lại mới.

Hình 9 đã đủ 156/156 cấu hình, gồm 26 tốc độ đến × 6 chính sách với 300.000 job mỗi cấu hình. Bộ cấu hình, hash dữ liệu và mã nguồn đã được kiểm tra; hình được dựng từ cell 3–4 của notebook gốc. Checkpoint chỉ giữ chỉ số tổng hợp, nên chưa thể tính lại JCT từ từng job. Đối chiếu số từng điểm với bài báo còn cần bổ sung.

Hình 10a so sánh các chính sách chờ trên đường Pareto đã đủ 88/88 cấu hình, mỗi cấu hình 300.000 job. Biểu đồ được dựng từ cell 3–4 của notebook gốc. Sai lệch lớn nhất giữa JCT tính lại và metric lưu khoảng 1,823 × 10^−12 giờ, cho thấy phép tổng hợp JCT nhất quán với output từng job.

Hình 10b so sánh bật/tắt OO đã đủ 74/74 cấu hình; hash, cấu hình và metric đã được kiểm tra. Sai lệch JCT tính lại lớn nhất là 5,912 × 10^−12 giờ. Hình 11–16 cũng đã hoàn tất các lượt chạy theo kế hoạch và có biểu đồ local. Ralph ghi hoàn tất hàng đợi lúc 13:48:16 ngày 03/11/2026 (Asia/Saigon); các phần đối chiếu với bài báo được ghi riêng trong từng tab.

Ánh xạ hình: Hình 9 gồm tiết kiệm chi phí và JCT theo tải hệ thống. Hình 10 dùng notebook fig10_ablate_pareto.ipynb để khảo sát đánh đổi chi phí–JCT giữa các chính sách và giữa hai cấu hình bật/tắt OO.

## 10. Hướng dẫn chạy lại

Các lệnh dưới đây minh họa việc chuẩn bị và chạy lại thí nghiệm. Hướng dẫn đầy đủ, bao gồm kiểm tra tiến độ, tiếp tục sau gián đoạn và dựng Hình 7–16, nằm trong tab 02. Với môi trường mới, clone nhánh phuc và cài thư viện:

git clone -b phuc https://github.com/DungTN22/Starburst.git

cd Starburst

python -m venv .venv

.venv\Scripts\Activate.ps1

python -m pip install -r reproduction/requirements.txt

Trên Linux/Colab, bước kích hoạt môi trường dùng source .venv/bin/activate. Dữ liệu trace cần được đưa vào môi trường trước khi chạy; notebook đọc log có sẵn được dùng ở bước xử lý và vẽ kết quả.

Figure 7 Helios:

python reproduction/fig07/run_helios.py --trace-dir PATH_TO_VENUS --workers 2 --out reproduction_results/fig07_helios

Thêm --resume khi tiếp tục cùng output; dùng --dry-run để kiểm tra grid mà chưa cần trace.

Figure 8 Philly:

python reproduction/fig08/run_fig8.py --dataset philly --trace-dir PATH_TO_PHILLY --out reproduction_results/fig08

Chạy lại cùng lệnh để tiếp tục. Với Helios, thay --dataset helios và đường dẫn trace.

Figure 9:

python reproduction/fig09/run_fig9.py --trace-dir PATH_TO_VENUS

Mặc định full 300.000 job/cấu hình. Các configuration hoàn thành được giữ trong reproduction_results/fig09/.

Ralph cho các sweep sau:

python reproduction/ralph_figures.py --dry-run

python reproduction/ralph_figures.py --smoke

python reproduction/ralph_figures.py

Runner Ralph hiện dùng loader với trace tại ~/HeliosData/data/Venus và ~/philly-traces/trace-data. Cần chuẩn bị đúng vị trí trên máy chạy. Chỉ chạy một controller vào cùng output; không xóa lock khi PID còn hoạt động.

Dựng Figure 10a sau khi đủ checkpoint:

python reproduction/render_fig10_waiting.py

Đối chiếu Figure 8: dùng cùng output directory qua biến STARBURST_FIG8_RESULTS, chạy plot_fig8.py, extract_reference_curves.py, verify_paper_figure.py --paper PATH_TO_PAPER.pdf, audit_raw_results.py và compare_fig8.py trong reproduction/fig08/.

## 11. Bằng chứng, ảnh và cách truy vết

Báo cáo và ảnh công bố:

https://github.com/DungTN22/Starburst/blob/phuc/reproduction/report/REPORT_VI.md

Figure 7 local: reproduction/report/figures/figure7_helios_local.png.

Figure 10a local: reproduction/report/fig10_local/figure10a_waiting_policy_local.png.

Metric và audit Figure 10a: waiting_policy_metrics.csv, waiting_policy_audit.csv, checks.json trong cùng thư mục.

Figure 8: CSV từng điểm, vector tham chiếu, provenance và snapshot nằm trong reproduction/report/evidence/.

Log đang chạy: reproduction_results/fig09_full_stdout.log; reproduction_results/ralph/status.json; journal.jsonl và các thư mục sweep.

Ảnh, bảng số liệu và báo cáo được lưu trong reproduction/report/ và đưa lên GitHub. Dữ liệu thô, checkpoint và log lớn được giữ ở máy chạy. Chú thích ảnh ghi nguồn local hoặc tham chiếu và ý nghĩa nét liền/nét đứt để người đọc theo dõi đúng phép so sánh.

## 12. Đóng góp thực tế và giới hạn

Bản tái lập cung cấp quy trình có thể kiểm tra từ script đến cấu hình, simulator và biểu đồ. Các công cụ bổ sung giúp tiếp tục sau gián đoạn, lưu dữ liệu nguồn và tham số đã dùng, kiểm tra metric và xem lại kết quả từng cấu hình. Phần thực hiện này đóng góp về khả năng lặp lại và đánh giá thực nghiệm.

Các giới hạn hiện tại gồm Hình 8 còn thiếu sweep đầy đủ của bộ chạy lại mới, một số hình chưa đối chiếu số từng điểm với bài báo, và kết quả của một seed chưa cho biết độ biến động giữa nhiều lần sinh workload. Chi phí mô phỏng được diễn giải theo mô hình tác giả; kết quả cloud thực cần có phép đo riêng.

Một hướng phát triển tiếp theo là khảo sát ảnh hưởng của sai số dự đoán thời gian chạy và đánh giá chính sách ít phụ thuộc thông tin này. Tác giả đã có tham số time_estimator_error, nên cần đối chiếu thí nghiệm đã công bố để xác định phần còn có thể mở rộng. Hướng này mới ở mức đề xuất.

## 13. Gợi ý trình bày khi báo cáo

Có thể trình bày trong 5 ý: vấn đề chi phí–JCT; cách simulator vận hành theo sự kiện; dữ liệu và grid; kết quả đã chạy kèm bằng chứng; giới hạn và bước tiếp theo.

Đoạn thuyết trình mẫu:

“Em chạy lại các thí nghiệm Starburst bằng chương trình mô phỏng công khai của tác giả. Chương trình theo dõi job đến, chờ, được cấp tài nguyên hoặc chuyển lên cloud. Em giữ mô hình của tác giả và bổ sung công cụ quản lý các lượt chạy, lưu checkpoint, ghi nguồn dữ liệu và tham số. Từ kết quả chạy, em tính lại chỉ số, dựng biểu đồ và đối chiếu với bài báo. Phần báo cáo trình bày kết quả đã hoàn thành cùng các sai khác và bước kiểm tra còn lại.”


