# Hướng Dẫn Thiết Lập & Chạy Starburst + Chakra Trên Linux (Ubuntu / Debian / CentOS / WSL2)

Tài liệu này hướng dẫn chi tiết từng bước thiết lập cụm Kubernetes (Kind), triển khai bộ lập lịch **Chakra**, và thực hiện chạy thực nghiệm **Starburst Sweep** trên môi trường Linux.

---

## 1. Yêu Cầu Hệ Thống & Công Cụ Cần Thiết

Cài đặt các gói công cụ sau trên máy Linux:
- **Docker**: Engine chạy container.
- **Kind (Kubernetes in Docker)**: Dùng để tạo cụm k8s đa node local.
- **kubectl**: Công cụ dòng lệnh giao tiếp với Kubernetes.
- **Python 3.8+** (khuyên dùng Python 3.9 - 3.10) kèm `python3-pip`, `python3-venv`.

---

## 2. Chuẩn Bị Môi Trường Python

1. Mở Terminal tại thư mục gốc của dự án:
   ```bash
   cd /path/to/starburst
   ```

2. Tạo và kích hoạt môi trường ảo:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```

3. Cài đặt các thư viện phụ thuộc:
   ```bash
   pip install --upgrade pip
   pip install -e .
   ```

---

## 3. Khởi Tạo & Cấu Hình Cụm Kubernetes (Kind)

### Bước 1: Tạo cụm Kind với 1 Control-Plane và 2 Worker Nodes

1. Tạo file cấu hình Kind `kind-cluster.yaml`:
   ```yaml
   kind: Cluster
   apiVersion: kind.x-k8s.io/v1alpha4
   name: kind
   nodes:
     - role: control-plane
     - role: worker
     - role: worker
   ```

2. Khởi tạo cụm:
   ```bash
   kind create cluster --config kind-cluster.yaml
   ```

3. Đổi tên context thành `local` để Starburst nhận diện đúng context:
   ```bash
   kubectl config rename-context kind-kind local
   ```

### Bước 2: Taint node `kind-control-plane` (Cách ly Master)
Để đảm bảo các Job người dùng chỉ chạy trên các Worker node (`kind-worker`, `kind-worker2`):
```bash
kubectl taint nodes kind-control-plane node-role.kubernetes.io/control-plane:NoSchedule --overwrite
```

### Bước 3: Build & Load Image Chakra Vào Cụm Kind
```bash
docker build -t chakra:latest ./chakra
kind load docker-image chakra:latest
```

### Bước 4: Pull sẵn Image `busybox:latest` vào các Worker Nodes
Để tránh hiện tượng `ImagePullBackOff` hoặc kéo ảnh chậm:
```bash
docker pull busybox:latest
kind load docker-image busybox:latest
```

---

## 4. Chạy Thử Nghiệm Tự Động (Starburst Sweep)

Chỉ cần chạy script:
```bash
chmod +x real_scripts/starburst.sh
./real_scripts/starburst.sh
```

### Chi tiết các bước mà script thực hiện:
1. Re-deploy Chakra Scheduler trên cụm k8s (`kubectl apply -f chakra/chakra_admin.yaml`, `kubectl apply -f chakra/chakra.yaml`).
2. Di chuyển vào thư mục `starburst/sweep`.
3. Chạy lệnh:
   ```bash
   python3 submit_sweep.py --config ../sweep_examples/artifact_eval/starburst.yaml
   ```

---

## 5. Theo Dõi & Kiểm Tra Kết Quả

### 1. Theo dõi Pod và Node được phân bổ thời gian thực:
Mở một terminal khác:
```bash
kubectl get pods -o wide --watch
```
*Tất cả các Pod sẽ được gán luân phiên vào `kind-worker` và `kind-worker2`, không chạy trên `kind-control-plane`.*

### 2. Xem Log của Chakra Scheduler:
```bash
kubectl logs -f deployment/chakra-scheduler
```

### 3. Xem kết quả sau đợt chạy:
Kết quả đợt chạy được lưu tại: `starburst/sweep_logs/<RUN_ID>/`
- **`events/0.yaml`**: Lưu vết chi tiết các Job chạy trên On-prem (Kubernetes): thời gian khởi tạo, Pod được xếp vào Worker nào (`pod_node`), thời gian kết thúc (`job_completed`).
- **`events/0.log`**: Lưu danh sách các Job bị tràn sang Cloud (kèm thời điểm Arrival, Start, Runtime, Timeout).
- **`jobs/0.yaml`**: Danh sách toàn bộ các Job được sinh ra và thời gian submit.
- **`debug/job_submission_thread.log`**: Trạng thái chi tiết quá trình nộp và chờ đợi hoàn thành các Job.

---

## 6. Dọn Dẹp Sau Khi Chạy Xong

Khi muốn xóa các Job và Pod cũ để bắt đầu lượt chạy mới:
```bash
kubectl delete jobs,pods --all
```
