"""Unit tests for all 6-hour extended simulator features, alignment contracts & causality."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from core.eval_utils import evaluate_envelope_under_cap, evaluate_val_frozen_policy  # noqa: E402
from core.sim_runner import (  # noqa: E402
    align_predictions_by_id,
    build_jobs_from_df,
    deadline_pred_linear_cost_fn,
    round_vm_gpus,
    run_adaptive_compute_wait_sim,
    run_hybrid_star_sim,
    run_native_sim,
)
from skyburst import Job  # noqa: E402


def _toy_df(n: int = 80, seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    t0 = pd.Timestamp("2020-08-01 00:00:00")
    rows = []
    cur = t0
    for i in range(n):
        cur = cur + pd.Timedelta(minutes=float(rng.exponential(3.5)))
        dur = float(rng.lognormal(mean=7.2, sigma=1.1))
        dur = max(30.0, min(dur, 18000.0))
        g = int(rng.choice([1, 2, 3, 4, 8]))
        c = int(g * rng.choice([0, 6]))
        rows.append(
            {
                "job_id": f"toy_{i}",
                "user": f"u_{i % 4}",
                "vc": "vc_0",
                "gpu_num": g,
                "cpu_num": c,
                "node_num": max(1, (g + 7) // 8),
                "submit_time": cur.isoformat(),
                "start_time": cur.isoformat(),
                "end_time": (cur + pd.Timedelta(seconds=dur)).isoformat(),
                "duration": dur,
            }
        )
    return pd.DataFrame(rows)


def test_weighted_resource_vs_gpu_resource_identity() -> None:
    df = _toy_df(60, seed=11)
    df_zero_cpu = df.copy()
    df_zero_cpu["cpu_num"] = 0
    jobs_z = build_jobs_from_df(df_zero_cpu)
    r1 = run_native_sim(jobs_z, cluster_size=2, waiting_policy_name="linear_capacity", waiting_factor=0.3, warmup_jobs=5)
    r2 = run_native_sim(jobs_z, cluster_size=2, waiting_policy_name="weighted_resource", waiting_factor=0.3, warmup_jobs=5)
    assert math.isclose(r1["summary_stats"]["total_cloud_cost"], r2["summary_stats"]["total_cloud_cost"], rel_tol=1e-12)
    assert math.isclose(r1["summary_stats"]["avg_jct"], r2["summary_stats"]["avg_jct"], rel_tol=1e-12)

    df_cpu = df.copy()
    df_cpu["cpu_num"] = df_cpu["gpu_num"] * 53
    jobs_c = build_jobs_from_df(df_cpu)
    rc_w2x = run_native_sim(jobs_c, cluster_size=2, waiting_policy_name="linear_capacity", waiting_factor=0.4, warmup_jobs=5)
    rc_wgt = run_native_sim(jobs_c, cluster_size=2, waiting_policy_name="weighted_resource", waiting_factor=0.2, warmup_jobs=5)
    assert math.isclose(rc_w2x["summary_stats"]["total_cloud_cost"], rc_wgt["summary_stats"]["total_cloud_cost"], rel_tol=1e-12)
    print("[PASS] test_weighted_resource_vs_gpu_resource_identity")


def test_second_timeout_accounting_and_symmetric_warmup() -> None:
    t0 = pd.Timestamp("2020-08-01 00:00:00")
    rows = [
        {"job_id": "w0", "user": "u", "vc": "v", "gpu_num": 8, "cpu_num": 0, "node_num": 1,
         "submit_time": t0.isoformat(), "start_time": t0.isoformat(),
         "end_time": (t0 + pd.Timedelta(hours=10)).isoformat(), "duration": 36000.0},
        {"job_id": "scored", "user": "u", "vc": "v", "gpu_num": 4, "cpu_num": 0, "node_num": 1,
         "submit_time": (t0 + pd.Timedelta(minutes=1)).isoformat(), "start_time": (t0 + pd.Timedelta(minutes=1)).isoformat(),
         "end_time": (t0 + pd.Timedelta(hours=3)).isoformat(), "duration": 7200.0},
        {"job_id": "w1", "user": "u", "vc": "v", "gpu_num": 8, "cpu_num": 0, "node_num": 1,
         "submit_time": (t0 + pd.Timedelta(hours=20)).isoformat(), "start_time": (t0 + pd.Timedelta(hours=20)).isoformat(),
         "end_time": (t0 + pd.Timedelta(hours=21)).isoformat(), "duration": 3600.0},
        {"job_id": "w2", "user": "u", "vc": "v", "gpu_num": 8, "cpu_num": 0, "node_num": 1,
         "submit_time": (t0 + pd.Timedelta(hours=22)).isoformat(), "start_time": (t0 + pd.Timedelta(hours=22)).isoformat(),
         "end_time": (t0 + pd.Timedelta(hours=23)).isoformat(), "duration": 3600.0},
    ]
    df = pd.DataFrame(rows)
    jobs = build_jobs_from_df(df)
    r_false = run_hybrid_star_sim(
        jobs, cluster_size=1, beta=0.2, init_alpha=0.0, preempt_cloud_ratio=3.0,
        long_job_thres=0.25, include_first_cloud_seg_on_retimeout=False, symmetric_warmup_cohort=True, warmup_jobs=1,
    )
    r_true = run_hybrid_star_sim(
        jobs, cluster_size=1, beta=0.2, init_alpha=0.0, preempt_cloud_ratio=3.0,
        long_job_thres=0.25, include_first_cloud_seg_on_retimeout=True, symmetric_warmup_cohort=True, warmup_jobs=1,
    )
    assert r_false["summary_stats"]["scored_jobs"] == 2  # symmetric: idx 1 and idx 2
    assert r_false["summary_stats"]["retimeout_cloud_jobs"] == 1
    delta = r_true["summary_stats"]["total_cloud_cost"] - r_false["summary_stats"]["total_cloud_cost"]
    assert math.isclose(delta, 1.0, abs_tol=1e-9), f"Expected 1.0 delta, got {delta}"
    print("[PASS] test_second_timeout_accounting_and_symmetric_warmup")


def test_discrete_vm_rounding_and_boot_delay_accounting() -> None:
    assert [round_vm_gpus(g) for g in (1, 2, 3, 4, 5, 8, 9, 16)] == [1, 2, 4, 4, 8, 8, 16, 16]
    t0 = pd.Timestamp("2020-08-01 00:00:00")
    rows = [
        {"job_id": "w0", "user": "u", "vc": "v", "gpu_num": 8, "cpu_num": 0, "node_num": 1,
         "submit_time": t0.isoformat(), "start_time": t0.isoformat(),
         "end_time": (t0 + pd.Timedelta(hours=5)).isoformat(), "duration": 18000.0},
        {"job_id": "j3g", "user": "u", "vc": "v", "gpu_num": 3, "cpu_num": 0, "node_num": 1,
         "submit_time": (t0 + pd.Timedelta(minutes=6)).isoformat(), "start_time": (t0 + pd.Timedelta(minutes=6)).isoformat(),
         "end_time": (t0 + pd.Timedelta(hours=1, minutes=6)).isoformat(), "duration": 3600.0},
        {"job_id": "w1", "user": "u", "vc": "v", "gpu_num": 8, "cpu_num": 0, "node_num": 1,
         "submit_time": (t0 + pd.Timedelta(hours=10)).isoformat(), "start_time": (t0 + pd.Timedelta(hours=10)).isoformat(),
         "end_time": (t0 + pd.Timedelta(hours=11)).isoformat(), "duration": 3600.0},
        {"job_id": "w2", "user": "u", "vc": "v", "gpu_num": 8, "cpu_num": 0, "node_num": 1,
         "submit_time": (t0 + pd.Timedelta(hours=12)).isoformat(), "start_time": (t0 + pd.Timedelta(hours=12)).isoformat(),
         "end_time": (t0 + pd.Timedelta(hours=13)).isoformat(), "duration": 3600.0},
    ]
    df = pd.DataFrame(rows)
    jobs = build_jobs_from_df(df)
    r_base = run_hybrid_star_sim(
        jobs, cluster_size=1, beta=0.0, init_alpha=0.0, preempt_cloud_ratio=-1.0,
        vm_discrete_rounding=False, cloud_boot_delay_hr=0.0, symmetric_warmup_cohort=True, warmup_jobs=1,
    )
    r_vm_boot = run_hybrid_star_sim(
        jobs, cluster_size=1, beta=0.0, init_alpha=0.0, preempt_cloud_ratio=-1.0,
        vm_discrete_rounding=True, cloud_boot_delay_hr=0.1, symmetric_warmup_cohort=True, warmup_jobs=1,
    )
    # Symmetric trimming scores 2 jobs (idx 1 bursts, idx 2 runs local), so +0.1h boot -> +0.05h avg_jct
    assert r_vm_boot["summary_stats"]["scored_jobs"] == 2
    assert math.isclose(r_base["summary_stats"]["total_cloud_cost"], 3.0, abs_tol=1e-9)
    assert math.isclose(r_vm_boot["summary_stats"]["total_cloud_cost"], 4.4, abs_tol=1e-9)
    assert math.isclose(r_vm_boot["summary_stats"]["avg_jct"] - r_base["summary_stats"]["avg_jct"], 0.05, abs_tol=1e-9)
    print("[PASS] test_discrete_vm_rounding_and_boot_delay_accounting")


def test_micro_profiling_causal_probe_and_zero_overhead_identity() -> None:
    df = _toy_df(50, seed=19)
    jobs = build_jobs_from_df(df)
    mask = np.zeros(len(df), dtype=bool)
    mask[10:25] = True
    r_base = run_hybrid_star_sim(jobs, cluster_size=2, beta=0.3, init_alpha=0.3, preempt_cloud_ratio=-1.0, symmetric_warmup_cohort=True, warmup_jobs=5)
    r_zero = run_hybrid_star_sim(
        jobs, cluster_size=2, beta=0.3, init_alpha=0.3, preempt_cloud_ratio=-1.0,
        profile_mask=mask, profile_overhead_hr=0.0, symmetric_warmup_cohort=True, warmup_jobs=5,
    )
    assert math.isclose(r_base["summary_stats"]["total_cloud_cost"], r_zero["summary_stats"]["total_cloud_cost"], rel_tol=1e-12)
    assert math.isclose(r_base["summary_stats"]["avg_jct"], r_zero["summary_stats"]["avg_jct"], rel_tol=1e-12)

    # Probe duration > short job runtime finishes inside probe without cloud
    t0 = pd.Timestamp("2020-08-01 00:00:00")
    short_rows = [
        {"job_id": "w0", "user": "u", "vc": "v", "gpu_num": 8, "cpu_num": 0, "node_num": 1,
         "submit_time": t0.isoformat(), "start_time": t0.isoformat(), "end_time": (t0 + pd.Timedelta(hours=5)).isoformat(), "duration": 18000.0},
        {"job_id": "short_prof", "user": "u", "vc": "v", "gpu_num": 4, "cpu_num": 0, "node_num": 1,
         "submit_time": (t0 + pd.Timedelta(minutes=1)).isoformat(), "start_time": (t0 + pd.Timedelta(minutes=1)).isoformat(),
         "end_time": (t0 + pd.Timedelta(minutes=2)).isoformat(), "duration": 60.0},
        {"job_id": "w1", "user": "u", "vc": "v", "gpu_num": 8, "cpu_num": 0, "node_num": 1,
         "submit_time": (t0 + pd.Timedelta(hours=6)).isoformat(), "start_time": (t0 + pd.Timedelta(hours=6)).isoformat(), "end_time": (t0 + pd.Timedelta(hours=7)).isoformat(), "duration": 3600.0},
        {"job_id": "w2", "user": "u", "vc": "v", "gpu_num": 8, "cpu_num": 0, "node_num": 1,
         "submit_time": (t0 + pd.Timedelta(hours=8)).isoformat(), "start_time": (t0 + pd.Timedelta(hours=8)).isoformat(), "end_time": (t0 + pd.Timedelta(hours=9)).isoformat(), "duration": 3600.0},
    ]
    s_jobs = build_jobs_from_df(pd.DataFrame(short_rows))
    r_short = run_hybrid_star_sim(
        s_jobs, cluster_size=1, beta=0.0, init_alpha=0.0, preempt_cloud_ratio=-1.0,
        profile_mask=np.array([False, True, False, False]), profile_overhead_hr=5.0 / 60.0,
        symmetric_warmup_cohort=True, warmup_jobs=1,
    )
    assert r_short["summary_stats"]["cloud_jobs"] == 0
    assert r_short["summary_stats"]["total_cloud_cost"] == 0.0
    assert math.isclose(r_short["summary_stats"]["profiling_cost"], 4.0 * (60.0 / 3600.0), abs_tol=1e-9)
    # Must NOT double-count probe duration inside avg_jct for PROFILED-DONE jobs
    assert r_short["summary_stats"]["scored_jobs"] == 2
    assert math.isclose(r_short["summary_stats"]["avg_jct"], ((60.0 / 3600.0) + 1.0) / 2.0, abs_tol=1e-12)
    print("[PASS] test_micro_profiling_causal_probe_and_zero_overhead_identity")


def test_adaptive_controller_inflight_causality() -> None:
    """Fix ALL predictions, perturb future runtimes (including jobs ALREADY submitted & in-flight at t_cut), verify controller <= t_cut is bit-for-bit identical."""
    df = _toy_df(200, seed=29)
    sub_dt = pd.to_datetime(df["submit_time"])
    rel_sub_hr = ((sub_dt - sub_dt.min()).dt.total_seconds() / 3600.0).to_numpy()
    fixed_preds = df["duration"].to_numpy(dtype=np.float64) / 3600.0

    jobs1 = build_jobs_from_df(df, pred_runtime_hr=fixed_preds)
    for mode in ("compute_wait", "selective_hybrid"):
        r1 = run_adaptive_compute_wait_sim(
            jobs1, cluster_size=2, target_jct_inc=0.05, init_alpha=0.08,
            kp=4.0, ki=0.5, window_jobs=40, update_every=10, min_window=15,
            mode=mode, init_ratio=0.25, cost_gate_threshold=1.0, preempt_cloud_ratio=3.0 if mode == "selective_hybrid" else -1.0,
            warmup_jobs=10,
        )
        t_cut = 5.0
        # Identify ALL jobs that had NOT finished by t_cut in r1 (includes both in-flight jobs submitted <= t_cut and future arrivals > t_cut)
        unfinished_ids = {
            j.idx for j in r1["finished_jobs"]
            if (j.start + j.runtime > t_cut + 1e-6)
        }
        assert len(unfinished_ids) > 20
        df2 = df.copy()
        for idx in unfinished_ids:
            df2.loc[idx, "duration"] = float(df2.loc[idx, "duration"]) * 4.5 + 120.0
        # Keep predictions 100% FIXED!
        jobs2 = build_jobs_from_df(df2, pred_runtime_hr=fixed_preds)
        r2 = run_adaptive_compute_wait_sim(
            jobs2, cluster_size=2, target_jct_inc=0.05, init_alpha=0.08,
            kp=4.0, ki=0.5, window_jobs=40, update_every=10, min_window=15,
            mode=mode, init_ratio=0.25, cost_gate_threshold=1.0, preempt_cloud_ratio=3.0 if mode == "selective_hybrid" else -1.0,
            warmup_jobs=10,
        )
        tr1 = [pt for pt in r1["controller_trace"] if pt["t"] <= t_cut - 1e-9]
        tr2 = [pt for pt in r2["controller_trace"] if pt["t"] <= t_cut - 1e-9]
        assert len(tr1) > 0 and len(tr1) == len(tr2), f"Trace length mismatch for {mode}: {len(tr1)} vs {len(tr2)}"
        for a, b in zip(tr1, tr2):
            assert math.isclose(a["t"], b["t"], abs_tol=1e-12)
            assert math.isclose(a["alpha_t"], b["alpha_t"], abs_tol=1e-12)
            assert math.isclose(a["rho_t"], b["rho_t"], abs_tol=1e-12)
            assert math.isclose(a["completed_count"], b["completed_count"], abs_tol=1e-12)
    print("[PASS] test_adaptive_controller_inflight_causality")


def test_contracts_alignment_and_val_frozen_eval() -> None:
    # 1. Explicit pred_runtime enforcement
    j_no_pred = Job(idx=0, arrival=0.0, runtime=1.0, resources={"GPUs": 1, "CPUs": 0}, cost=1.0, nodes=1)
    try:
        deadline_pred_linear_cost_fn(j_no_pred, waiting_factor=1.0)
        raise AssertionError("Expected AttributeError when pred_runtime missing")
    except AttributeError:
        pass

    # 2. Alignment by job_id rather than row order
    raw = pd.DataFrame({"job_id": ["a", "b", "c"]})
    shuffled = pd.DataFrame({"job_id": ["c", "a", "b"], "p": [3.0, 1.0, 2.0]})
    arr = align_predictions_by_id(raw, shuffled, "p")
    assert np.allclose(arr, [1.0, 2.0, 3.0])

    # 3. Envelope fallback & Val-frozen zero-hindsight check
    df_collapse = pd.DataFrame({"factor": [0.01, 0.1], "jct_increase_pct": [0.0, 0.0], "cost_savings_pct": [0.0, 0.0]})
    ev_c = evaluate_envelope_under_cap(df_collapse, 2.0)
    assert math.isnan(ev_c["pareto_interp_pct"]) and ev_c["env_best_sav_pct"] == 0.0 and ev_c["is_zero_fallback"]

    df_val = pd.DataFrame({"factor": [0.1, 0.5, 2.0], "jct_increase_pct": [0.8, 1.9, 4.5], "cost_savings_pct": [20.0, 40.0, 60.0]})
    df_test = pd.DataFrame({"factor": [0.1, 0.5, 2.0], "jct_increase_pct": [1.0, 2.3, 5.1], "cost_savings_pct": [22.0, 44.0, 62.0]})
    vf = evaluate_val_frozen_policy(df_val, df_test, 2.0)
    assert vf["val_selected_factor"] == 0.5
    assert vf["test_valfrozen_sav_pct"] == 44.0
    assert math.isclose(vf["test_cap_overshoot_pp"], 0.3, abs_tol=1e-12)
    print("[PASS] test_contracts_alignment_and_val_frozen_eval")


def main() -> None:
    test_weighted_resource_vs_gpu_resource_identity()
    test_second_timeout_accounting_and_symmetric_warmup()
    test_discrete_vm_rounding_and_boot_delay_accounting()
    test_micro_profiling_causal_probe_and_zero_overhead_identity()
    test_adaptive_controller_inflight_causality()
    test_contracts_alignment_and_val_frozen_eval()
    print("ALL EXTENDED 6H TESTS PASSED")


if __name__ == "__main__":
    main()
