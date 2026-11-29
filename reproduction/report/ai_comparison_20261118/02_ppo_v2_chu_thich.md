### Hình AI-2. So sánh ba cấu hình PPO v2 với các baseline

Biểu đồ dùng kết quả trung bình của ba kịch bản kiểm thử, mỗi kịch bản có 250 job. Cột xám là các baseline No-Wait, Constant-15 và Queue-aware. Cột xanh là ba cấu hình PPO. JCT là thời gian từ khi job đến tới khi hoàn thành, tính bằng phút/job. Tổng chờ là tổng số phút chờ của tất cả job. Chờ rồi vẫn chuyển cloud là phần thời gian chờ của các job cuối cùng phải chạy trên cloud. Chi phí cloud tính theo giờ tài nguyên có trọng số.

So với Queue-aware, PPO dùng 16 đặc trưng và 96 lượt huấn luyện giảm chi phí 2,60% và JCT trung bình 0,83%. Tổng chờ giảm từ 459,64 xuống 42,56 job-phút. Thời gian chờ rồi vẫn chuyển cloud tăng từ 17,35 lên 42,33 job-phút. So với No-Wait, cấu hình này tiết kiệm 1,33% chi phí cloud và tăng JCT trung bình khoảng 10 giây/job.
