# Thời gian chạy Hình 9–12

Cập nhật 02/11/2026. Múi giờ: Asia/Saigon. Các mục tương ứng đã được chèn vào đúng tab Google Docs và kiểm tra trực quan trạng thái Saved to Drive.

| Hình | Hoàn tất | Bắt đầu | Hoàn tất sweep | Khoảng thời gian lịch | Tổng seconds checkpoint thành công |
|---|---:|---|---|---|---:|
| 9 | 156/156 | Chưa có log đủ tin cậy | Chưa có log đủ tin cậy | Chưa xác định | 23996.19991993904 |
| 10a | 88/88 | 01/11/2026 10:15:59 | 01/11/2026 13:03:26 | 2 giờ 47 phút 27 giây | 10004.45540881157 |
| 10b | 74/74 | 01/11/2026 13:03:32 | 01/11/2026 19:17:14 | 6 giờ 13 phút 42 giây | 22397.905524730682 |
| 11 | 224/224 | 01/11/2026 19:17:19 | 01/11/2026 21:22:30 | 2 giờ 5 phút 11 giây | 7456.231784820557 |
| 12 | 96/96 | 01/11/2026 21:22:43 | 01/11/2026 23:17:42 | 1 giờ 54 phút 59 giây | 6873.774854898453 |

Nguồn: trường `seconds` trong checkpoint local; mốc thời gian Hình 10–12 từ `reproduction_results/ralph/journal.jsonl`. Hình 9 dùng runner riêng, không suy ra mốc thời gian từ journal Ralph.

Tổng thời lượng checkpoint không phải thời gian lịch. Chưa có số đo riêng cho gián đoạn/retry hay kiểm tra/vẽ. Phần chênh giữa thời gian lịch và tổng cấu hình còn bao gồm ghi kết quả, chẩn đoán, chuyển cấu hình; không gán toàn bộ phần chênh cho retry. Không dùng tổng duration của các cấu hình song song làm elapsed thực.

Bằng chứng đồng bộ: `figure9_runtime_docs_proof.png`, `figure10_runtime_docs_proof.png`, `figure11_runtime_docs_proof.png`, `figure12_runtime_docs_proof.png` (lưu local). Các hình 7/8 vẫn cần kiểm tra log thời gian cùng phần thí nghiệm còn thiếu; không coi cập nhật 9–12 là hoàn tất toàn bộ kế hoạch.
