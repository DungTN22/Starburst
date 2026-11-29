"""Verification tests for deep scientific gap extensions in sim_runner."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from core.sim_runner import build_jobs_from_df, run_hybrid_star_sim, run_native_sim  # noqa: E402


def _make_synthetic_df(n: int = 80, seed: int = 2026) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    arrivals = np.cumsum(rng.exponential(scale=120.0, size=n))
    durs = rng.lognormal(mean=7.2, sigma=1.1, size=n).clip(60.0, 14400.0)
    gpus = rng.choice([1, 2, 4, 8], size=n, p=[0.4, 0.25, 0.2, 0.15])
    cpus = gpus * 6
    nodes = np.maximum(1, (gpus + 7) // 8)
    preds = np.maximum(60.0, durs * rng.uniform(0.4, 1.8, size=n)) / 3600.0
    return pd.DataFrame(
        {
            "submit_time": arrivals,
            "duration": durs,
            "gpu_num": gpus,
            "cpu_num": cpus,
            "node_num": nodes,
            "pred_runtime": preds,
        }
    )


def test_cost_gate_identity_with_star_wait() -> None:
    """Test A: unreachable cost_gate_threshold makes Hybrid Star-Wait identical to native Star-Wait."""
    df = _make_synthetic_df(n=80, seed=101)
    jobs = build_jobs_from_df(df, pred_runtime_hr=df["pred_runtime"].to_numpy())

    res_native = run_native_sim(
        jobs,
        cluster_size=2,
        waiting_policy_name="linear_capacity",
        waiting_factor=0.2,
        preempt_cloud_ratio=3.0,
        long_job_thres=0.25,
        warmup_jobs=5,
    )
    res_gated = run_hybrid_star_sim(
        jobs,
        cluster_size=2,
        beta=0.2,
        init_alpha=0.1,
        preempt_cloud_ratio=3.0,
        long_job_thres=0.25,
        cost_gate_threshold=1e9,
        warmup_jobs=5,
    )

    st_nat = res_native["summary_stats"]
    st_gat = res_gated["summary_stats"]
    for key in ["total_cloud_cost", "avg_jct", "preempted_jobs", "cloud_jobs", "cluster_utilization"]:
        assert abs(st_nat[key] - st_gat[key]) < 1e-9, f"{key} mismatch: {st_nat[key]} vs {st_gat[key]}"


def test_non_preemptible_mask_identity_and_accounting() -> None:
    """Test B: 100% non-preemptible + alpha=0 == No-Wait; 50% mask never preempts masked jobs."""
    df = _make_synthetic_df(n=90, seed=202)
    jobs = build_jobs_from_df(df, pred_runtime_hr=df["pred_runtime"].to_numpy())

    res_nowait = run_native_sim(
        jobs,
        cluster_size=2,
        waiting_policy_name="zero",
        waiting_factor=0.0,
        preempt_cloud_ratio=-1.0,
        long_job_thres=-1.0,
        warmup_jobs=5,
    )
    all_np = np.ones(len(jobs), dtype=bool)
    res_np100 = run_hybrid_star_sim(
        jobs,
        cluster_size=2,
        beta=0.2,
        init_alpha=0.0,
        preempt_cloud_ratio=3.0,
        long_job_thres=0.25,
        non_preemptible_mask=all_np,
        warmup_jobs=5,
    )
    for key in ["total_cloud_cost", "avg_jct", "cloud_jobs", "cluster_utilization"]:
        assert abs(res_nowait["summary_stats"][key] - res_np100["summary_stats"][key]) < 1e-9, (
            f"100% non-preemptible mismatch on {key}"
        )
    assert res_np100["summary_stats"]["preempted_jobs"] == 0

    rng = np.random.default_rng(303)
    half_np = rng.random(len(jobs)) < 0.5
    res_np50 = run_hybrid_star_sim(
        jobs,
        cluster_size=2,
        beta=0.2,
        init_alpha=0.0,
        preempt_cloud_ratio=3.0,
        long_job_thres=0.25,
        non_preemptible_mask=half_np,
        warmup_jobs=5,
    )
    fin = res_np50["finished_jobs"]
    n_fin = len(fin)
    manual_cost = 0.0
    manual_jcts = []
    for j in fin:
        if half_np[j.idx]:
            assert not j.preempt_cloud, f"Non-preemptible job {j.idx} was preempted!"
        if j.idx < 5 or j.idx > n_fin - 5:
            continue
        if j.state == "TIMEOUT-CLOUD":
            manual_cost += j.cost
        elif j.state == "LOCAL" and j.preempt_cloud:
            manual_cost += j.cost / (j.runtime / 0.25)
        manual_jcts.append(j.runtime + j.start - j.arrival)

    assert abs(manual_cost - res_np50["summary_stats"]["total_cloud_cost"]) < 1e-9
    assert abs(float(np.mean(manual_jcts)) - res_np50["summary_stats"]["avg_jct"]) < 1e-9


def test_gpu_scaled_preemption_overhead_accounting() -> None:
    """Test C: preempt_overhead_hr + preempt_overhead_per_gpu_hr * GPUs accounting < 1e-9."""
    df = _make_synthetic_df(n=90, seed=404)
    jobs = build_jobs_from_df(df, pred_runtime_hr=df["pred_runtime"].to_numpy())

    base_ovh_hr = 2.0 / 60.0
    per_gpu_ovh_hr = 1.0 / 60.0
    long_thres = 0.25

    res = run_hybrid_star_sim(
        jobs,
        cluster_size=2,
        beta=0.2,
        init_alpha=0.04,
        preempt_cloud_ratio=3.0,
        long_job_thres=long_thres,
        preempt_overhead_hr=base_ovh_hr,
        preempt_overhead_per_gpu_hr=per_gpu_ovh_hr,
        warmup_jobs=5,
    )

    fin = res["finished_jobs"]
    n_fin = len(fin)
    manual_cost = 0.0
    manual_jcts = []
    assert any(j.preempt_cloud for j in fin), "Expected some preempted jobs in synthetic workload"
    for j in fin:
        exp_ovh = base_ovh_hr + per_gpu_ovh_hr * j.resources["GPUs"]
        init_wait = (
            0.04 * (j.resources["GPUs"] + j.resources["CPUs"] / 53.0) * j.pred_runtime
            if j.pred_runtime > long_thres
            else 0.0
        )
        if j.preempt_cloud:
            assert abs(j.preempt_overhead_hr - exp_ovh) < 1e-12
            assert abs((j.new_arrival - j.arrival) - (init_wait + long_thres + exp_ovh)) < 1e-9
        if j.idx < 5 or j.idx > n_fin - 5:
            continue
        if j.state == "TIMEOUT-CLOUD":
            if j.preempt_cloud:
                manual_cost += j.cost * (1.0 + exp_ovh / j.runtime)
            else:
                manual_cost += j.cost
        elif j.state == "LOCAL" and j.preempt_cloud:
            manual_cost += j.cost * ((long_thres + exp_ovh) / j.runtime)
        manual_jcts.append(j.runtime + j.start - j.arrival)

    assert abs(manual_cost - res["summary_stats"]["total_cloud_cost"]) < 1e-9
    assert abs(float(np.mean(manual_jcts)) - res["summary_stats"]["avg_jct"]) < 1e-9


def main() -> None:
    test_cost_gate_identity_with_star_wait()
    print("[PASS] test_cost_gate_identity_with_star_wait")
    test_non_preemptible_mask_identity_and_accounting()
    print("[PASS] test_non_preemptible_mask_identity_and_accounting")
    test_gpu_scaled_preemption_overhead_accounting()
    print("[PASS] test_gpu_scaled_preemption_overhead_accounting")
    print("ALL DEEP GAP TESTS PASSED")


if __name__ == "__main__":
    main()
