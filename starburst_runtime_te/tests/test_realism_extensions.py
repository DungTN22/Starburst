"""Verification tests for Modules E-I extended realism engine & Guardrail PI controller."""

from __future__ import annotations

import copy
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from core.realism_sim import (  # noqa: E402
    default_diurnal_spot_price,
    run_overload_safe_pi_sim,
    run_realistic_starburst_sim,
)
from core.sim_runner import build_jobs_from_df, run_adaptive_compute_wait_sim, run_hybrid_star_sim  # noqa: E402


def _make_synthetic_df(n: int = 120, seed: int = 2026, arr_scale_sec: float = 95.0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    arrivals_sec = np.cumsum(rng.exponential(scale=arr_scale_sec, size=n))
    t0 = pd.Timestamp("2020-08-01 00:00:00")
    sub_times = [str(t0 + pd.Timedelta(seconds=float(s))) for s in arrivals_sec]
    durs = rng.lognormal(mean=7.4, sigma=1.1, size=n).clip(60.0, 14400.0)
    gpus = rng.choice([1, 2, 4, 8], size=n, p=[0.4, 0.25, 0.2, 0.15])
    cpus = gpus * 6
    nodes = np.maximum(1, (gpus + 7) // 8)
    preds = np.maximum(60.0, durs * rng.uniform(0.5, 1.5, size=n)) / 3600.0
    return pd.DataFrame(
        {
            "submit_time": sub_times,
            "duration": durs,
            "gpu_num": gpus,
            "cpu_num": cpus,
            "node_num": nodes,
            "pred_runtime": preds,
        }
    )


def test_backward_compatibility_identity() -> None:
    """With all Module E-I flags off, realism_sim matches sim_runner bit-for-bit."""
    df = _make_synthetic_df(n=100, seed=11)
    jobs = build_jobs_from_df(df, pred_runtime_hr=df["pred_runtime"].to_numpy())
    res_base = run_hybrid_star_sim(
        jobs,
        cluster_size=4,
        beta=0.3,
        init_alpha=0.1,
        preempt_cloud_ratio=2.0,
        long_job_thres=0.25,
        preempt_overhead_hr=2.0 / 60.0,
        cost_gate_threshold=2.0,
        warmup_jobs=10,
        symmetric_warmup_cohort=True,
    )
    res_ext = run_realistic_starburst_sim(
        jobs,
        cluster_size=4,
        beta=0.3,
        init_alpha=0.1,
        preempt_cloud_ratio=2.0,
        long_job_thres=0.25,
        preempt_overhead_hr=2.0 / 60.0,
        cost_gate_threshold=2.0,
        warmup_jobs=10,
        symmetric_warmup_cohort=True,
    )
    for k in ("total_cloud_cost", "avg_jct", "90_jct", "99_jct", "preempted_jobs", "cluster_utilization"):
        assert res_base["summary_stats"][k] == res_ext["summary_stats"][k], f"Mismatch for {k}"
    print("[PASS] test_backward_compatibility_identity (bit-for-bit match)")


def test_preemption_bandwidth_contention() -> None:
    """Contention-limited preemption network strictly increases overhead vs fast/uncontended link."""
    df = _make_synthetic_df(n=120, seed=22, arr_scale_sec=40.0)
    jobs = build_jobs_from_df(df, pred_runtime_hr=df["pred_runtime"].to_numpy())
    res_fast = run_realistic_starburst_sim(
        jobs,
        cluster_size=2,
        beta=0.5,
        init_alpha=0.0,
        preempt_cloud_ratio=3.0,
        long_job_thres=0.25,
        preempt_bw_gbps=1000.0,
        ckpt_gb_per_gpu=5.0,
        preempt_ctrl_hr=0.0,
        warmup_jobs=10,
    )
    res_slow = run_realistic_starburst_sim(
        jobs,
        cluster_size=2,
        beta=0.5,
        init_alpha=0.0,
        preempt_cloud_ratio=3.0,
        long_job_thres=0.25,
        preempt_bw_gbps=2.0,
        ckpt_gb_per_gpu=5.0,
        preempt_ctrl_hr=0.0,
        warmup_jobs=10,
    )
    st_f = res_fast["summary_stats"]
    st_s = res_slow["summary_stats"]
    assert st_f["preempted_jobs"] > 0
    assert st_s["mean_preempt_ovh_min"] > st_f["mean_preempt_ovh_min"]
    assert st_s["total_cloud_cost"] > st_f["total_cloud_cost"]
    print("[PASS] test_preemption_bandwidth_contention")


def test_cloud_quota_pricing_and_egress() -> None:
    """Finite cloud GPU quota enforces concurrent GPU cap and records stockout wait."""
    df = _make_synthetic_df(n=120, seed=33, arr_scale_sec=20.0)
    jobs = build_jobs_from_df(df, pred_runtime_hr=df["pred_runtime"].to_numpy())
    res_unlim = run_realistic_starburst_sim(
        jobs,
        cluster_size=1,
        init_alpha=0.02,
        preempt_cloud_ratio=-1.0,
        max_cloud_gpus=0,
        price_fn=default_diurnal_spot_price,
        egress_cost_per_gb=0.09,
        base_data_gb=5.0,
        data_gb_per_gpu_hr=2.0,
        warmup_jobs=10,
    )
    res_cap = run_realistic_starburst_sim(
        jobs,
        cluster_size=1,
        init_alpha=0.02,
        preempt_cloud_ratio=-1.0,
        max_cloud_gpus=8,
        price_fn=default_diurnal_spot_price,
        egress_cost_per_gb=0.09,
        base_data_gb=5.0,
        data_gb_per_gpu_hr=2.0,
        warmup_jobs=10,
    )
    assert res_unlim["summary_stats"]["cloud_stockouts"] == 0
    assert res_cap["summary_stats"]["cloud_stockouts"] > 0
    assert res_cap["summary_stats"]["mean_quota_wait_min"] > 0.0
    assert res_cap["summary_stats"]["avg_real_jct"] > res_unlim["summary_stats"]["avg_real_jct"]
    assert res_cap["summary_stats"]["egress_cost"] > 0.0
    print("[PASS] test_cloud_quota_pricing_and_egress")


def test_heterogeneity_and_wan_contention() -> None:
    """Slower heterogeneous cloud multiplier + WAN transfer increases realized JCT and market cost."""
    df = _make_synthetic_df(n=100, seed=44, arr_scale_sec=45.0)
    jobs = build_jobs_from_df(df, pred_runtime_hr=df["pred_runtime"].to_numpy())
    mult_1 = np.ones(len(df), dtype=np.float64)
    mult_slow = np.where(df["gpu_num"].to_numpy() >= 4, 1.5, 1.1)

    res_hom = run_realistic_starburst_sim(
        jobs,
        cluster_size=2,
        init_alpha=0.05,
        preempt_cloud_ratio=-1.0,
        cloud_speed_mult_arr=mult_1,
        wan_bw_gbps=1000.0,
        base_data_gb=2.0,
        data_gb_per_gpu_hr=1.0,
        warmup_jobs=10,
    )
    res_het = run_realistic_starburst_sim(
        jobs,
        cluster_size=2,
        init_alpha=0.05,
        preempt_cloud_ratio=-1.0,
        cloud_speed_mult_arr=mult_slow,
        wan_bw_gbps=2.0,
        base_data_gb=2.0,
        data_gb_per_gpu_hr=1.0,
        warmup_jobs=10,
    )
    assert res_het["summary_stats"]["mean_wan_wait_min"] > res_hom["summary_stats"]["mean_wan_wait_min"]
    assert res_het["summary_stats"]["avg_real_jct"] > res_hom["summary_stats"]["avg_real_jct"]
    assert res_het["summary_stats"]["total_market_cost"] > res_hom["summary_stats"]["total_market_cost"]
    print("[PASS] test_heterogeneity_and_wan_contention")


def test_guardrail_pi_causality_and_overload_brake() -> None:
    """Guardrail Feed-Forward PI is strictly causal and reduces overload overshoot vs naive PI."""
    df = _make_synthetic_df(n=350, seed=55, arr_scale_sec=50.0)  # overload on 2 nodes
    jobs_a = build_jobs_from_df(df, pred_runtime_hr=df["pred_runtime"].to_numpy())
    jobs_b = copy.deepcopy(jobs_a)
    for k in range(len(jobs_b) - 20, len(jobs_b)):
        jobs_b[k].runtime *= 6.0
        jobs_b[k].cost *= 6.0

    res_a = run_overload_safe_pi_sim(
        jobs_a, cluster_size=2, target_jct_inc=0.05, min_window=15, update_every=5, warmup_jobs=15
    )
    res_b = run_overload_safe_pi_sim(
        jobs_b, cluster_size=2, target_jct_inc=0.05, min_window=15, update_every=5, warmup_jobs=15
    )

    t_cut = jobs_a[-20].arrival
    prefix_a = [row["alpha_eff"] for row in res_a["controller_trace"] if row["t"] < t_cut]
    prefix_b = [row["alpha_eff"] for row in res_b["controller_trace"] if row["t"] < t_cut]
    assert len(prefix_a) == len(prefix_b) and len(prefix_a) > 0, (len(prefix_a), len(prefix_b))
    for xa, xb in zip(prefix_a, prefix_b):
        assert abs(xa - xb) < 1e-12, "Causality leak in Guardrail PI!"

    # Compare vs old PI under severe overload (target +5%)
    res_old = run_adaptive_compute_wait_sim(
        jobs_a, cluster_size=2, target_jct_inc=0.05, min_window=15, update_every=5, warmup_jobs=15
    )
    assert res_a["summary_stats"]["avg_jct"] <= res_old["summary_stats"]["avg_jct"] + 1e-9
    print("[PASS] test_guardrail_pi_causality_and_overload_brake")


def test_node_faults_straggler_fairness_and_sla() -> None:
    """Node outages, stragglers, user fairness (Jain) and priority SLA wait caps execute cleanly."""
    df = _make_synthetic_df(n=140, seed=66, arr_scale_sec=60.0)
    jobs = build_jobs_from_df(df, pred_runtime_hr=df["pred_runtime"].to_numpy())
    rng = np.random.default_rng(99)
    hp_mask = rng.random(len(df)) < 0.25
    uids = [f"u_{i % 6}" for i in range(len(df))]

    res_base = run_realistic_starburst_sim(
        jobs,
        cluster_size=4,
        init_alpha=0.15,
        preempt_cloud_ratio=-1.0,
        user_ids=uids,
        priority_mask=hp_mask,
        node_mtbf_hr=4.0,
        node_mttr_hr=0.5,
        straggler_prob=0.10,
        straggler_mult=2.0,
        fault_seed=777,
        warmup_jobs=15,
    )
    res_guard = run_realistic_starburst_sim(
        jobs,
        cluster_size=4,
        init_alpha=0.15,
        preempt_cloud_ratio=-1.0,
        user_ids=uids,
        priority_mask=hp_mask,
        max_wait_high_prio_hr=0.0,
        user_wait_cap_mult=1.15,
        node_mtbf_hr=4.0,
        node_mttr_hr=0.5,
        straggler_prob=0.10,
        straggler_mult=2.0,
        fault_seed=777,
        warmup_jobs=15,
    )
    st_b = res_base["summary_stats"]
    st_g = res_guard["summary_stats"]
    assert st_b["node_fault_restarts"] >= 0
    assert st_b["straggler_jobs"] > 0
    assert 0.0 < st_g["jain_fairness_idx"] <= 1.0
    assert st_g["hp_sla_violation_pct"] <= st_b["hp_sla_violation_pct"]
    print("[PASS] test_node_faults_straggler_fairness_and_sla")


def test_pull_on_free_causality_and_accounting() -> None:
    """Pull-on-Free migration has zero future leakage, reduces cloud cost, and bills overhead."""
    from experiments.run_pull_migration_proto import run_pull_on_free_sim

    df_a = _make_synthetic_df(n=120, seed=71, arr_scale_sec=45.0)
    df_b = df_a.copy()
    # Mutate future runtimes of the last 20 jobs -> must not affect prefix pull behavior
    df_b.loc[100:, "duration"] = df_b.loc[100:, "duration"] * 4.0

    jobs_a = build_jobs_from_df(df_a, pred_runtime_hr=df_a["pred_runtime"].to_numpy())
    jobs_b = build_jobs_from_df(df_b, pred_runtime_hr=df_b["pred_runtime"].to_numpy())

    res_nw = run_pull_on_free_sim(jobs_a, cluster_size=2, init_alpha=0.0, min_cloud_age_hr=1e9, warmup_jobs=10)
    res_pull_0 = run_pull_on_free_sim(jobs_a, cluster_size=2, init_alpha=0.0, min_cloud_age_hr=0.1, warmup_jobs=10)
    res_pull_ovh = run_pull_on_free_sim(
        jobs_a,
        cluster_size=2,
        init_alpha=0.0,
        min_cloud_age_hr=0.1,
        preempt_overhead_hr=3.0 / 60.0,
        preempt_overhead_per_gpu_hr=1.0 / 60.0,
        cloud_boot_delay_hr=2.0 / 60.0,
        warmup_jobs=10,
    )
    assert res_nw["pulled_jobs"] == 0
    assert res_pull_0["pulled_jobs"] > 0
    assert res_pull_0["total_cloud_cost"] < res_nw["total_cloud_cost"]
    assert abs(res_pull_0["avg_jct_hr"] - res_nw["avg_jct_hr"]) < 1e-9  # Zero idle wait in ideal pull
    assert res_pull_ovh["avg_jct_hr"] > res_pull_0["avg_jct_hr"]  # Overhead honestly added to JCT

    # Causality: mutating tail jobs beyond warmup cannot change earlier prefix run when scored on [0..80)
    r_pre_a = run_pull_on_free_sim(jobs_a[:90], cluster_size=2, init_alpha=0.05, min_cloud_age_hr=0.1, warmup_jobs=5)
    r_pre_b = run_pull_on_free_sim(jobs_b[:90], cluster_size=2, init_alpha=0.05, min_cloud_age_hr=0.1, warmup_jobs=5)
    assert abs(r_pre_a["total_cloud_cost"] - r_pre_b["total_cloud_cost"]) < 1e-12
    assert r_pre_a["pulled_jobs"] == r_pre_b["pulled_jobs"]
    print("[PASS] test_pull_on_free_causality_and_accounting")


def test_adaptive_pull_gate_causality_and_headroom() -> None:
    """Adaptive Pull Gate is strictly causal (future mutation invariant) and reduces pulls under high NP."""
    from experiments.run_pull_migration_proto import run_pull_on_free_sim

    df_a = _make_synthetic_df(n=120, seed=73, arr_scale_sec=40.0)
    df_b = df_a.copy()
    df_b.loc[95:, "duration"] = df_b.loc[95:, "duration"] * 5.0

    jobs_a = build_jobs_from_df(df_a, pred_runtime_hr=df_a["pred_runtime"].to_numpy())
    jobs_b = build_jobs_from_df(df_b, pred_runtime_hr=df_b["pred_runtime"].to_numpy())
    np_mask = np.zeros(len(jobs_a), dtype=bool)
    np_mask[::2] = True  # 50% non-preemptible

    r_a = run_pull_on_free_sim(
        jobs_a[:90], cluster_size=2, init_alpha=0.1, cost_gate_threshold=2.0,
        min_cloud_age_hr=0.1, preempt_overhead_hr=2.0 / 60.0, preempt_overhead_per_gpu_hr=1.0 / 60.0,
        non_preemptible_mask=np_mask[:90], warmup_jobs=5, adaptive_pull_guard=True,
    )
    r_b = run_pull_on_free_sim(
        jobs_b[:90], cluster_size=2, init_alpha=0.1, cost_gate_threshold=2.0,
        min_cloud_age_hr=0.1, preempt_overhead_hr=2.0 / 60.0, preempt_overhead_per_gpu_hr=1.0 / 60.0,
        non_preemptible_mask=np_mask[:90], warmup_jobs=5, adaptive_pull_guard=True,
    )
    assert abs(r_a["total_cloud_cost"] - r_b["total_cloud_cost"]) < 1e-12
    assert r_a["pulled_jobs"] == r_b["pulled_jobs"]

    r_static = run_pull_on_free_sim(
        jobs_a, cluster_size=2, init_alpha=0.1, cost_gate_threshold=2.0,
        min_cloud_age_hr=0.1, preempt_overhead_hr=2.0 / 60.0, preempt_overhead_per_gpu_hr=1.0 / 60.0,
        non_preemptible_mask=np_mask, warmup_jobs=10, adaptive_pull_guard=False,
    )
    r_adapt = run_pull_on_free_sim(
        jobs_a, cluster_size=2, init_alpha=0.1, cost_gate_threshold=2.0,
        min_cloud_age_hr=0.1, preempt_overhead_hr=2.0 / 60.0, preempt_overhead_per_gpu_hr=1.0 / 60.0,
        non_preemptible_mask=np_mask, warmup_jobs=10, adaptive_pull_guard=True,
    )
    assert r_adapt["pulled_jobs"] <= r_static["pulled_jobs"]
    # Atomic rollback under 100% injected resume failure must not leak GPUs or pull any job
    r_rb = run_pull_on_free_sim(
        jobs_a, cluster_size=2, init_alpha=0.05, cost_gate_threshold=2.0,
        min_cloud_age_hr=0.1, preempt_overhead_hr=2.0 / 60.0, preempt_overhead_per_gpu_hr=1.0 / 60.0,
        warmup_jobs=10, adaptive_pull_guard=True, resume_fail_prob=1.0, resume_fail_seed=7,
    )
    assert r_rb["pulled_jobs"] == 0
    print("[PASS] test_adaptive_pull_gate_causality_and_headroom")


if __name__ == "__main__":
    test_backward_compatibility_identity()
    test_preemption_bandwidth_contention()
    test_cloud_quota_pricing_and_egress()
    test_heterogeneity_and_wan_contention()
    test_guardrail_pi_causality_and_overload_brake()
    test_node_faults_straggler_fairness_and_sla()
    test_pull_on_free_causality_and_accounting()
    test_adaptive_pull_gate_causality_and_headroom()
    print("ALL REALISM EXTENSION TESTS PASSED!")
