# Hình 7 Philly — 160/160 cấu hình local

Ngày 03/11/2026 đã chạy full 83154 job, 32 node-grid × 5 policies, seed 1994 và warmup 5000 mỗi đầu. Hash source/trace khớp; JCT tính lại từ 160 output lệch tối đa 1,2878587085651816e-13 giờ. Ảnh đã xem local, output gọn tại `fig07_philly_local/`.

Ở node64: Starburst tiết kiệm 33,255710% raw cloud cost so No-Wait; JCT 3,969213 so 3,743231 giờ, utilization 0,925478 so 0,800330. Giữ cả kết quả và giới hạn, không gọi chạy đủ là khớp bài báo.

**Sai khác chưa giải quyết:** GPU-hours 1155998,7727777779 khớp hằng notebook, arrival span 2613,525 giờ khác 2559,3205555555555 giờ trong notebook. Ảnh giữ load normalization của notebook, chưa chứng minh nguyên nhân span khác. Đối chiếu PDF bài báo còn chờ vì J: không khả dụng.

Tổng duration cấu hình thành công 5785,7329864 giây. Hai worker song song, không gọi tổng này là elapsed thực. Chưa có timestamp start/end đủ chặt để công bố thời gian lịch; không dùng mtime thay phép đo. Chưa đo riêng kiểm tra/vẽ hoặc retry/gián đoạn.

Đã bổ sung nội dung, runtime và ảnh vào đúng Docs tab Hình 7 qua API; inline object `kix.e95ue5e9mubs`. Chưa xác nhận trực quan layout/Saved to Drive trong UI.

Tiếp Figure8 Philly trên output mới `reproduction_results/fig08_full_1103` (PID 952 lúc khởi chạy). Không tái sử dụng checkpoint cũ thiếu source provenance. Runner đã đổi để từ chối trường manifest bắt buộc bị thiếu, giữ nguyên việc từ chối hash mismatch. Source simulator không thay đổi. Figure8 Helios vẫn cần xử lý sau Philly.
