#!/bin/bash
set -e

# Đi về thư mục gốc của project
cd "$(dirname "$0")/.."

POLICIES=("no-wait" "constant-wait" "starburst" "starburst-note")
declare -A LOG_IDS

echo "=================================================================="
echo ">>> BẮT ĐẦU CHẠY TỰ ĐỘNG CẢ 4 CHÍNH SÁCH (SWEEPS)"
echo ">>> Mỗi đợt chạy ~25 jobs, kéo dài ~3-4 phút."
echo "=================================================================="

for POLICY in "${POLICIES[@]}"; do
    echo ""
    echo "=================================================================="
    echo ">>> [BẮT ĐẦU] Đang chạy chính sách: $POLICY..."
    echo "=================================================================="
    
    # 1. Dọn dẹp Kubernetes
    kubectl delete jobs,pods --all --ignore-not-found=true
    
    # 2. Khởi động lại Chakra scheduler
    kubectl delete deployment chakra-scheduler --ignore-not-found=true
    kubectl apply -f chakra/chakra_admin.yaml
    kubectl apply -f chakra/chakra.yaml
    sleep 3
    
    # 3. Chạy sweep
    cd starburst/sweep
    python submit_sweep.py --config "../sweep_examples/artifact_eval/${POLICY}.yaml"
    
    # 4. Lấy ID sweep vừa tạo mới nhất
    LATEST_ID=$(ls -td ../sweep_logs/*/ | head -1 | xargs -n 1 basename)
    LOG_IDS["$POLICY"]=$LATEST_ID
    echo ">>> [HOÀN TẤT] $POLICY -> Log ID: $LATEST_ID"
    
    # Quay lại thư mục gốc của project
    cd ../..
    sleep 5
done

echo ""
echo "=================================================================="
echo ">>> TẤT CẢ 4 CHÍNH SÁCH ĐÃ HOÀN TẤT!"
echo ">>> Hãy copy đoạn mã dưới đây vào cell đầu tiên của plot_real.ipynb:"
echo "=================================================================="
echo ""
echo "SWEEP_LOG_IDS = {"
for POLICY in "${POLICIES[@]}"; do
    echo "    '${POLICY}': '${LOG_IDS[$POLICY]}',"
done
echo "}"
echo ""
echo "=================================================================="
