#!/usr/bin/env bash
set -euo pipefail

# Chay toan bo pipeline starburst_runtime_te trong 1 lenh:
#   bash run_all.sh          # Chay full (tests -> train -> tat ca experiments -> ve 32 hinh)
#   bash run_all.sh --fast   # Ban nhanh quay demo (tests -> train -> 1 experiment mau -> ve hinh)

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if [[ -z "${VIRTUAL_ENV:-}" && -f "$SCRIPT_DIR/../venv/bin/activate" ]]; then
    # shellcheck disable=SC1091
    source "$SCRIPT_DIR/../venv/bin/activate"
fi

MODE="${1:-full}"

run_step() {
    local target="$1"
    echo ""
    echo "=================================================================="
    echo ">>> [$(date '+%H:%M:%S')] RUNNING: $target"
    echo "=================================================================="
    python3 "$target"
}

echo ">>> Kiem tra moi truong: $(which python3)"

# 1. Kiem thu tu dong
run_step "tests/test_pipeline.py"
run_step "tests/test_deep_gaps.py"
run_step "tests/test_extended_6h.py"
run_step "tests/test_realism_extensions.py"

# 2. Trich xuat dac trung min-heap & huan luyen CatBoost
run_step "src/core/train_predictors.py"

# 3. Chay thuc nghiem mo phong sinh CSV vao results/
if [[ "$MODE" == "--fast" ]]; then
    run_step "src/experiments/run_adaptive_controller.py"
else
    EXPERIMENTS=(
        "src/experiments/run_experiments.py"
        "src/experiments/run_addons.py"
        "src/experiments/run_gap1_deep.py"
        "src/experiments/run_gap2_deep.py"
        "src/experiments/run_philly_replication.py"
        "src/experiments/run_rigor_audit_pack.py"
        "src/experiments/run_micro_profiling.py"
        "src/experiments/run_adaptive_controller.py"
        "src/experiments/run_cloud_vm_realism.py"
        "src/experiments/run_module_e_gaps_upgrade.py"
        "src/experiments/run_module_f_cloud_market.py"
        "src/experiments/run_module_g_heterogeneity.py"
        "src/experiments/run_module_h_fairness_sla.py"
        "src/experiments/run_module_i_controller_drift_faults.py"
        "src/experiments/run_module_j_ablation.py"
        "src/experiments/run_module_j_adaptive_q1.py"
        "src/experiments/run_module_j_pull_migration.py"
        "src/experiments/run_q1_full_valfrozen_sensitivity.py"
    )
    for exp in "${EXPERIMENTS[@]}"; do
        run_step "$exp"
    done
fi

# 4. Ve lai toan bo bieu do PNG (300 DPI) vao deliverables/assets_a4/
run_step "src/visualization/replot_report_a4.py"
run_step "src/reporting/plot_q1_adaptive_multiload.py"
run_step "src/reporting/plot_q1_sensitivity_and_gpu_testbed.py"

echo ""
echo "=================================================================="
echo ">>> HOAN TAT TOAN BO PIPELINE! Ket qua tai:"
echo "    - CSV/JSON: $SCRIPT_DIR/results/"
echo "    - Bieu do : $SCRIPT_DIR/deliverables/assets_a4/"
echo "=================================================================="
