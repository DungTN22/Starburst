# Hướng dẫn triển khai thử nghiệm cụm GPU thật (Mức 3 — Ray / Kubernetes)

Thư mục `src/deployment/` chứa bộ điều khiển lai chạy trực tiếp ([`starburst_hybrid_controller.py`](starburst_hybrid_controller.py)) tích hợp trọn vẹn 3 đóng góp cốt lõi của bài báo:
1. **Hạn chờ lũy thừa `CatBoost-Tweedie` ($\gamma = 1{,}6$) + `Selective Cost Gate`**.
2. **`Guardrail PI` nhân quả** (phanh tiền tiếp theo tuổi hàng đợi và tải đến ước tính $\hat{s}(t)$ + chống bão hòa tích phân bất đối xứng).
3. **`Pull-on-Free Migration`** (kéo việc về khi cụm nội bộ có GPU trống, có cơ chế **rollback nguyên tử** giữ nguyên job trên đám mây nếu bước khôi phục thất bại).

---

## 1. Chạy thử ngay trên 1 máy (Dry-Run với I/O checkpoint thật)

Lệnh dưới đây chạy toàn bộ vòng lặp điều khiển, ghi/đọc/xóa tệp checkpoint thật trên đĩa và xuất telemetry JSONL:

```powershell
cd starburst_runtime_te
python src/deployment/starburst_hybrid_controller.py --mode dry-run --out results/testbed_dry_run.jsonl
```

---

## 2. Triển khai lên cụm GPU sống (cho thực nghiệm Mức 3 — Top-tier)

### Phương án A: Cụm Ray lai (Khuyến nghị — triển khai nhanh nhất)
1. Khởi tạo Ray head trên cụm nội bộ và gắn nhãn tài nguyên tùy chỉnh `onprem_GPU`:
   ```bash
   ray start --head --num-gpus=8 --resources='{"onprem_GPU": 8}'
   ```
2. Gắn thêm các nút đám mây (AWS/GCP Spot hoặc On-Demand) với nhãn `cloud_GPU`:
   ```bash
   ray start --address='<HEAD_IP>:6379' --num-gpus=8 --resources='{"cloud_GPU": 8}'
   ```
3. Cấu hình kho checkpoint dùng chung (S3 / GCS / NFS) và cài đặt callback `save_checkpoint()` / `load_checkpoint()` trong worker PyTorch (PyTorch Lightning / HuggingFace Trainer).
4. Chạy bộ điều khiển với `--mode ray` và thu thập tệp telemetry JSONL (`boot_s`, `ckpt_save_s`, `transfer_s`, `resume_s`, `ckpt_bytes`, `cloud_elapsed_s`, `jct_s`).

### Phương án B: Cụm Kubernetes lai (`nodeSelector`)
1. Gắn nhãn nút `pool=onprem` cho cụm nội bộ và `pool=cloud` cho node group trên EKS/GKE.
2. Cấu hình PVC/S3 chung cho checkpoint và chạy bộ điều khiển với `--mode k8s`.

---

## 3. Các chỉ số cần đo trên cụm thật để bổ sung vào bài báo Top-tier
- **Đường di chuyển thực tế:** kích thước checkpoint (GB), thời gian lưu `ckpt_save_s`, thời gian truyền qua WAN `transfer_s` (kể cả khi 2 việc đa GPU kéo về đồng thời), thời gian khôi phục `resume_s` và tỷ lệ lỗi bàn giao.
- **Tác động lên cụm nội bộ & hóa đơn:** thời gian giữ chỗ GPU nội bộ khi bàn giao, hóa đơn đám mây thật theo billing API, và độ trễ đuôi `p90`/`p99` JCT theo từng nhóm việc.
