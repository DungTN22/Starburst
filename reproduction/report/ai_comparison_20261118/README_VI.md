# Đồ thị so sánh AI và baseline

Các đồ thị được dựng từ CSV đã lưu, không huấn luyện hoặc chạy mô phỏng mới. Mỗi hình chỉ so sánh các phương án trong cùng bộ test. Các cột dùng trục bắt đầu từ 0, có ghi số cụ thể. Chi phí tính bằng GPU-hours + CPU-hours/53, không phải USD. JCT là thời gian từ lúc job đến đến khi hoàn thành. Tổng chờ và chờ lãng phí tính bằng job-phút; mười job chờ một phút đóng góp mười job-phút.

Không có khoảng tin cậy trên các bảng tổng hợp này; các chênh lệch nhỏ chưa được khẳng định có ý nghĩa thống kê. Không cộng hoặc lấy trung bình kết quả giữa các hình.

## 1. Học ngân sách chờ: PPO và REINFORCE

![Học ngân sách chờ: PPO và REINFORCE](01_event_reward.png)

Hình AI-1. PPO và REINFORCE được so với ba baseline trên cùng bộ test. REINFORCE giảm chi phí và JCT so Queue-aware, nhưng tăng chờ lãng phí. Hai ứng viên khác hệ số phạt cloud nên hình không cô lập tác động của riêng thuật toán.

CSV nguồn: C:/Starburst_ppo_trial/results/summary.csv

## 2. PPO v2: thay đổi thời lượng học và đầu vào

![PPO v2: thay đổi thời lượng học và đầu vào](02_ppo_v2.png)

Hình AI-2. So sánh ba cấu hình PPO v2 với No-Wait, Constant-15 và Queue-aware.

CSV nguồn: C:/Starburst_ppo_v2/results/summary.csv

## 3. PPO v2: đánh giá trên 10.000 job liên tục

![PPO v2: đánh giá trên 10.000 job liên tục](03_ppo_10k.png)

Hình AI-3. Trên 10.000 job, Rich-96 giảm cả tổng chờ và chờ lãng phí so Queue-aware. So No-Wait, chi phí gần như bằng nhau và JCT tăng khoảng 0,495 giây/job. Đây là một lượt đánh giá, chưa phải bằng chứng ổn định qua nhiều seed.

CSV nguồn: C:/Starburst_ppo_v2/results_10k/summary.csv

## 4. PCN-inspired: đánh đổi chi phí và thời gian

![PCN-inspired: đánh đổi chi phí và thời gian](04_pcn.png)

Hình AI-4. Biến thể PCN-inspired tiết kiệm chi phí so No-Wait và Constant-15 nhưng chưa vượt Compute-Wait. So Compute-Wait, chi phí, JCT và P95 đều tăng. Tổng chờ được đổi từ job-giờ sang job-phút; không có chỉ số chờ lãng phí trong CSV tổng hợp này.

CSV nguồn: C:/Starburst_placement_ai/pcn_wait_pilot/results/test_summary.csv

## 5. PPO chọn cách đặt job lên node — kết quả lịch sử

![PPO chọn cách đặt job lên node — kết quả lịch sử](05_placement.png)

Hình AI-5. PPO học dài cải thiện JCT và thời gian chờ so PPO cũ, nhưng chưa vượt Best-fit. Các số liệu này được tạo trên simulator lịch sử có vấn đề đã ghi nhận về sự kiện và tài nguyên đa node; chỉ dùng làm kết quả khảo sát, chưa làm bằng chứng cải thiện chính.

CSV nguồn: C:/Starburst_placement_ai/placement_100k/comparison_longer/summary.csv

## Các nhánh chưa có đủ chỉ số để vẽ cùng mẫu

Random Forest mới được đánh giá accuracy và MAE dự báo; chưa có rollout lập lịch để đo chi phí, JCT và thời gian chờ. Lookahead là đối chứng thay một quyết định, chưa phải scheduler hoàn chỉnh. Vì vậy hai nhánh này không được đưa vào bảng xếp hạng chi phí–JCT–thời gian chờ.

## Trạng thái đồng bộ Docs

Chưa chèn: kết nối Google Drive báo USER_NOT_LOGGED_IN; trình duyệt không khả dụng. Ảnh và chú thích đã lưu để đồng bộ khi kết nối hoạt động.