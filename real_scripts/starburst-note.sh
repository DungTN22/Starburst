#!/bin/bash
set -e

# Đi về thư mục gốc của project
cd "$(dirname "$0")/.."

echo "============================================================"
echo ">>> [1/3] Dọn dẹp các Job cũ còn sót lại trên Kubernetes..."
echo "============================================================"
kubectl delete jobs,pods --all --ignore-not-found=true

echo "============================================================"
echo ">>> [2/3] Khởi động lại Chakra scheduler plugin..."
echo "============================================================"
kubectl delete deployment chakra-scheduler --ignore-not-found=true
kubectl apply -f chakra/chakra_admin.yaml
kubectl apply -f chakra/chakra.yaml
sleep 3

echo "============================================================"
echo ">>> [3/3] Khởi chạy Sweep: Starburst-Note (Star) Policy (~25 jobs)..."
echo "============================================================"
cd starburst/sweep
python submit_sweep.py --config ../sweep_examples/artifact_eval/starburst-note.yaml
