#!/bin/bash
set -e

# Đi về thư mục gốc của project
cd "$(dirname "$0")/.."

POLICIES=("no-wait" "constant-wait" "starburst" "starburst-note")
declare -A LOG_IDS

echo "=================================================================="
echo ">>> BẮT ĐẦU CHẠY TỰ ĐỘNG CẢ 4 CHÍNH SÁCH (SWEEPS)"
echo ">>> Mỗi đợt ~108 jobs, kéo dài ~55-60 phút (tổng ~3.5-4 giờ)."
echo "=================================================================="

for POLICY in "${POLICIES[@]}"; do
    echo ""
    echo "=================================================================="
    echo ">>> [BẮT ĐẦU] Đang chạy chính sách: $POLICY..."
    echo "=================================================================="
    
    # 1. Dọn dẹp Kubernetes
    kubectl delete jobs,pods --all --ignore-not-found=true
    
    # 2. Khởi động lại Chakra scheduler và chờ pod Ready hẳn
    kubectl delete deployment chakra-scheduler --ignore-not-found=true
    kubectl apply -f chakra/chakra_admin.yaml
    kubectl apply -f chakra/chakra.yaml
    kubectl wait --for=condition=ready pod -l app=chakra --timeout=60s
    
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
echo ">>> BẢNG TỔNG HỢP KẾT QUẢ (warmup_jobs=5):"
echo "=================================================================="

# 5. Tổng hợp JCT, Cloud Cost và Utilization ngay tại terminal
cd starburst/plots
python - <<PYEOF
import contextlib
import io
import os
import sys
from tabulate import tabulate

sys.path.insert(0, os.path.abspath("../.."))
import plot_utils

sweep_ids = {
    "no-wait": "${LOG_IDS[no-wait]}",
    "constant-wait": "${LOG_IDS[constant-wait]}",
    "starburst": "${LOG_IDS[starburst]}",
    "starburst-note": "${LOG_IDS[starburst-note]}",
}

rows = []
for policy, eid in sweep_ids.items():
    with contextlib.redirect_stdout(io.StringIO()):
        df = plot_utils.parse_sweep(event_number=eid)
        df = plot_utils.index_mapping(df)
        stats = plot_utils.compute_stats(df, warmup_jobs=5)
    total_jobs = len(df.get("idx", []))
    cloud_jobs = sum(1 for s in df.get("state", []) if s == "TIMEOUT-CLOUD")
    rows.append([
        policy,
        eid,
        f"{cloud_jobs}/{total_jobs}",
        round(stats.get("total_cloud_cost", 0), 4),
        round(stats.get("avg_cloud_cost", 0), 4),
        round(stats.get("avg_waiting", 0), 5),
        round(stats.get("avg_jct", 0), 5),
        round(stats.get("90_jct", 0), 5),
        round(stats.get("99_jct", 0), 5),
        round(stats.get("cluster_utilization", 0), 4),
        round(stats.get("system_utilization", 0), 4),
    ])

headers = [
    "Policy", "Log ID", "Cloud/Total",
    "Total Cost", "Avg Cost",
    "Avg Wait(hr)", "Avg JCT(hr)", "90th JCT", "99th JCT",
    "Cluster Util", "System Util"
]
print(tabulate(rows, headers=headers, tablefmt="github"))
PYEOF
echo "=================================================================="
