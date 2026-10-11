# HƯỚNG DẪN VẬN HÀNH STARBURST & CHAKRA TRÊN WINDOWS
*(Step-by-Step Execution Guide for Windows)*

Tài liệu này hướng dẫn chi tiết cách thiết lập, vận hành và phân tích kết quả mô phỏng điều phối tài nguyên lai ghép (**Hybrid Cloud Scheduling**) giữa Starburst (Meta-Scheduler) và Chakra (Kubernetes Scheduler Plugin) trên hệ điều hành Windows.

---

## 1. Kiến Trúc Hệ Thống (System Architecture)

```
                            [User Workload Generator]
                                       │
                                       ▼
                     ┌────────────────────────────────────┐
                     │    STARBURST (Meta-Scheduler)      │
                     │  - Quản lý hàng đợi (Queue)        │
                     │  - Đo thời gian chờ đợi (Timeout)  │
                     └───────────────┬────────────────────┘
                                     │
                 ┌───────────────────┴───────────────────┐
                 │                                       │
          (Còn chỗ ở Local)                       (Chờ quá Timeout)
                 │                                       │
                 ▼                                       ▼
  ┌─────────────────────────────┐        ┌─────────────────────────────┐
  │      ON-PREM (KIND K8S)     │        │        CLOUD BURSTING       │
  │                             │        │                             │
  │  ┌───────────────────────┐  │        │  - Cơ chế xả lũ an toàn    │
  │  │   Chakra Scheduler    │  │        │  - Cấu hình: `log` mock     │
  │  │   (Bin-pack vào node) │  │        │  - File: `events/0.log`     │
  │  └───────────┬───────────┘  │        └─────────────────────────────┘
  │              │              │
  │       ┌──────┴──────┐       │
  │       ▼             ▼       │
  │ [kind-worker] [kind-worker2]│
  │ (Control-plane được cách ly)│
  └─────────────────────────────┘
```

---

## 2. Yêu Cầu Môi Trường (Prerequisites)

- **Hệ điều hành:** Windows 10/11 (hỗ trợ PowerShell 5.1 trở lên).
- **Docker Desktop:** Đang bật với WSL2 backend.
- **Kubernetes Client:** `kubectl` và `kind` đã được thêm vào PATH hệ thống.
- **Python:** 3.10 hoặc 3.11 (đã cài đặt các gói phụ thuộc từ `requirements.txt`).

---

## 3. Thiết Lập Cụm Ban Đầu (One-time Setup)

*(Nếu cụm Kind đã có sẵn và đang chạy, bạn có thể bỏ qua bước này).*

1. **Khởi tạo cụm Kind 3 node(có thể tùy chỉnh cho nhiều hơn):**
   ```powershell
   kind create cluster --name kind --config chakra/tests/kind-config.yaml
   kubectl config rename-context kind-kind local
   ```

2. **Cách ly Control-Plane (Chỉ cho phép chạy Job trên các Worker node):**
   ```powershell
   kubectl taint nodes kind-control-plane node-role.kubernetes.io/control-plane:NoSchedule --overwrite
   ```

3. **Gán tài nguyên GPU ảo (4 GPU cho mỗi node):**
   ```powershell
   # Mở một cửa sổ proxy tạm thời nếu gán GPU
   kubectl proxy
   # Chạy script gán tài nguyên dummy GPU
   python chakra/tests/add_gpus_kind.py
   ```

---

## 4. Hướng Dẫn Chạy Thực Nghiệm Từng Bước

Mở các cửa sổ **PowerShell** tại thư mục gốc của dự án:

### Bước 1: Terminal 1 – Dọn dẹp Job cũ & Theo dõi Node (Watch Pods)

```powershell
# 1. Xóa sạch các Job/Pod cũ trước khi chạy mới
kubectl delete jobs,pods --all

# 2. Theo dõi Pod được gán vào node nào (kind-worker hay kind-worker2)
kubectl get pods -o wide --watch
```

---

### Bước 2: Terminal 2 – Khởi chạy Starburst & Chakra Pipeline

```powershell
# Chạy script tự động triển khai Chakra và nộp sweep
.\real_scripts\starburst.ps1
```

Script này sẽ tự động:
1. Triển khai lại `chakra-scheduler` deployment vào Kubernetes.
2. Khởi chạy tiến trình `submit_sweep.py` với cấu hình trong `starburst/sweep_examples/artifact_eval/starburst.yaml`.
3. Sinh các Job theo phân phối đồng đều, đưa vào Starburst scheduler và tiến hành điều phối.

---

### Bước 3 (Tùy chọn): Terminal 3 – Xem Log của Chakra Scheduler

Để kiểm tra xem Chakra tính toán tài nguyên và bind node như thế nào:

```powershell
kubectl logs -f deployment/chakra-scheduler
```
*Chakra sẽ chỉ quét và báo cáo trạng thái của các Worker node:*
```text
Cluster state: {'kind-worker': {'cpu': 12.0, ...}, 'kind-worker2': {'cpu': 12.0, ...}}
```

---

## 5. Kiểm Tra & Đánh Giá Kết Quả (Verify Results)

Sau khi sweep hoàn tất (khoảng 1–2 phút), toàn bộ dữ liệu thực nghiệm được lưu tại:  
`starburst/sweep_logs/<RUN_ID>/` *(trong đó `<RUN_ID>` là timestamp của lượt chạy)*.

### 1. Xem các Job đã chạy thành công ở Local:
```powershell
kubectl get jobs
```
*(Các Job được giữ lại ở on-premise sẽ đạt trạng thái `Complete 1/1`).*

### 2. Xem các Job đã tràn lên Cloud:
Mở file `starburst/sweep_logs/<RUN_ID>/events/0.log`:
Mỗi dòng đại diện cho một Job bị timeout và tràn lên Cloud:
```text
Job: job-2-xxx | Arrival: 1791710175.80 | Start: 1791710178.83 | Runtime: 15.1s | cpu: 6 | gpu: 0 | Preempted: False | Timeout: 3.0
```
*(Khoảng cách giữa Arrival và Start chính xác bằng `min_waiting_time = 3s`).*

### 3. Ý nghĩa các thư mục đầu ra trong `sweep_logs/<RUN_ID>/`:
- **`sweep.yaml`**: Cấu hình chi tiết của đợt chạy.
- **`jobs/0.yaml`**: Danh sách tất cả các Job được sinh ra và thời điểm nộp thực tế (`scheduler_submit_time`).
- **`events/0.yaml`**: Toàn bộ sự kiện Kubernetes (thời điểm Pod tạo, Node gán, thời điểm bắt đầu/kết thúc).
- **`events/0.log`**: Danh sách các Job tràn lên Cloud.
- **`debug/`**: Log nội bộ của các tiến trình con (`job_submission_thread.log`, `event_logger.log`).

---

## 6. Các Thông Số Cấu Hình Quan Trọng (`starburst.yaml`)

File cấu hình tại `starburst/sweep_examples/artifact_eval/starburst.yaml`:

| Tham số | Giá trị | Ý nghĩa |
| :--- | :--- | :--- |
| `submit_time` | `5` | Thời gian sinh job dồn dập (5 giây) |
| `arrival_param` | `0.1` | Cứ 0.1 giây sinh ra 1 Job (10 jobs/giây) |
| `min_waiting_time` | `1` | **Ngưỡng sàn tối thiểu:** Hạ xuống 1s để thời gian chờ thay đổi linh hoạt |
| `waiting_budget` | `0.25` | Ngân sách chờ đợi linh hoạt (job to chờ lâu hơn, job nhỏ chờ ngắn hơn) |
| `gpu_dist` | `[0.5, 0.5, 0, 0]` | 50% Job 1 GPU (3 CPU) và 50% Job 2 GPU (6 CPU) giúp nhanh kín node |
| `cloud.cluster_type` | `log` | Giả lập Cloud thông qua ghi log file (tiết kiệm chi phí thực tế) |