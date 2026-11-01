#!/bin/bash
set -e
# Đi về thư mục gốc của project
cd "$(dirname "$0")/.."
# Triển khai lại Chakra scheduler plugin
kubectl delete deployment chakra-scheduler --ignore-not-found=true
kubectl apply -f chakra/chakra_admin.yaml
kubectl apply -f chakra/chakra.yaml
# Đi vào thư mục sweep và khởi chạy hệ thống
cd starburst/sweep
python submit_sweep.py --config ../sweep_examples/artifact_eval/starburst.yaml
