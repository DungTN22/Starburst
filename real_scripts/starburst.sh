#!/bin/bash
set -e

# Đi về thư mục gốc của project
cd "$(dirname "$0")/.."

echo "============================================================"
echo ">>> [1/4] Dọn dẹp các Job cũ còn sót lại trên Kubernetes..."
echo "============================================================"
kubectl delete jobs --all --ignore-not-found=true

echo "============================================================"
echo ">>> [2/4] Khởi động lại Chakra scheduler plugin..."
echo "============================================================"
kubectl delete deployment chakra-scheduler --ignore-not-found=true
kubectl apply -f chakra/chakra_admin.yaml
kubectl apply -f chakra/chakra.yaml

echo "============================================================"
echo ">>> [3/4] Chuẩn bị khởi chạy Starburst (~25 jobs)..."
echo ">>> Cụm Kind sẽ chạy ~21-22 jobs (mỗi job 40-65s, chiếm 4 CPU)"
echo ">>> Sẽ có 1-2 jobs tràn sang AWS Sydney tạo máy ảo EC2 t3.micro thật!"
echo "============================================================"

# Đi vào thư mục sweep và khởi chạy hệ thống
cd starburst/sweep
python submit_sweep.py --config ../sweep_examples/artifact_eval/starburst.yaml

echo "============================================================"
echo ">>> [4/4] Đợt Sweep đã hoàn tất thành công!"
echo ">>> Bạn có thể vào plot_real.ipynb để vẽ biểu đồ Spacetime Gantt."
echo "============================================================"
