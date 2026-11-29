"""Verification tests for causal feature extraction and native simulator wrapper."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from core.data_features import (  # noqa: E402
    DEFAULT_PRIOR_SEC,
    extract_causal_features,
    get_split_training_masks,
    load_helios_splits,
)
from core.paths import HELIOS_SPLITS_DIR, STARBURST_REPO  # noqa: E402
from core.sim_runner import build_jobs_from_df, run_hybrid_star_sim, run_native_sim  # noqa: E402


def test_zero_future_leakage() -> None:
    df_raw, meta = load_helios_splits()
    df_feat = extract_causal_features(df_raw)

    cut_val = pd.Timestamp(meta["cut_val"])
    cut_test = pd.Timestamp(meta["cut_test"])
    val_tr_mask, test_tr_mask = get_split_training_masks(df_feat, cut_val, cut_test)

    assert not (df_feat.loc[val_tr_mask, "end_dt"] >= cut_val).any(), "Leakage past cut_val!"
    assert not (df_feat.loc[test_tr_mask, "end_dt"] >= cut_test).any(), "Leakage past cut_test!"
    assert (df_feat.loc[val_tr_mask, "split"] == "train").all()
    assert df_feat.loc[test_tr_mask, "split"].isin(["train", "validation"]).all()

    # Check 200 random jobs across train/val/test against brute-force CSV filtering
    rng = np.random.default_rng(12345)
    sample_indices = rng.choice(len(df_feat), size=200, replace=False)

    sub_secs = df_feat["submit_sec"].to_numpy()
    end_secs = df_feat["end_sec"].to_numpy()
    dur_secs = df_feat["duration_sec"].to_numpy()
    users = df_feat["user"].astype(str).to_numpy()

    for idx in sample_indices:
        t_sub = sub_secs[idx]
        u = users[idx]
        # Strictly end_time < submit_time
        prior_mask = (users == u) & (end_secs < t_sub)
        expected_cnt = int(np.sum(prior_mask))
        got_cnt = int(df_feat.loc[idx, "user_count"])
        assert got_cnt == expected_cnt, f"user_count mismatch at idx={idx}: {got_cnt} vs {expected_cnt}"

        if expected_cnt > 0:
            prior_durs = dur_secs[prior_mask]
            exp_mean = float(np.mean(prior_durs))
            exp_med = float(np.median(prior_durs))
            got_mean = float(df_feat.loc[idx, "user_mean_sec"])
            got_med = float(df_feat.loc[idx, "user_median_sec"])
            assert abs(got_mean - exp_mean) < 1e-9, f"user_mean_sec mismatch: {got_mean} vs {exp_mean}"
            assert abs(got_med - exp_med) < 1e-9, f"user_median_sec mismatch: {got_med} vs {exp_med}"

    # Very first job must see 0 global count and default prior
    assert int(df_feat.loc[0, "global_count"]) == 0
    assert abs(float(df_feat.loc[0, "global_mean_sec"]) - DEFAULT_PRIOR_SEC) < 1e-9
    print("[PASS] test_zero_future_leakage (200 random jobs + split boundaries)")


def test_simulator_identity_and_accounting() -> None:
    df_test = pd.read_csv(HELIOS_SPLITS_DIR / "test" / "cluster_log.csv").iloc[:2000].copy()
    true_rt_hr = df_test["duration"].to_numpy(dtype=np.float64) / 3600.0

    jobs_native = build_jobs_from_df(df_test, pred_runtime_hr=None)
    jobs_pred_true = build_jobs_from_df(df_test, pred_runtime_hr=true_rt_hr)

    res_native = run_native_sim(
        jobs_native,
        cluster_size=32,
        waiting_policy_name="linear_cost",
        waiting_factor=0.04,
        warmup_jobs=200,
    )
    res_pred = run_native_sim(
        jobs_pred_true,
        cluster_size=32,
        waiting_policy_name="pred_linear_cost",
        waiting_factor=0.04,
        warmup_jobs=200,
    )

    for key in ("total_cloud_cost", "avg_jct", "90_jct", "99_jct", "cluster_utilization"):
        v1 = float(res_native["stats"][key])
        v2 = float(res_pred["stats"][key])
        assert v1 == v2, f"Identity mismatch for {key}: {v1} vs {v2}"
    print("[PASS] test_simulator_identity (bit-for-bit match)")

    # Test 3: True-cost & JCT accounting when pred_runtime != true_runtime
    sub_dt = pd.to_datetime(df_test["submit_time"])
    t0 = sub_dt.min()
    arr_true = ((sub_dt - t0).dt.total_seconds() / 3600.0).to_numpy(dtype=np.float64)
    weights = df_test["gpu_num"].to_numpy(dtype=np.float64) + df_test["cpu_num"].to_numpy(dtype=np.float64) / 53.0
    true_costs = weights * true_rt_hr

    for mult in (0.1, 5.0):
        jobs_scaled = build_jobs_from_df(df_test, pred_runtime_hr=mult * true_rt_hr)
        res = run_native_sim(
            jobs_scaled,
            cluster_size=32,
            waiting_policy_name="pred_linear_cost",
            waiting_factor=0.04,
            warmup_jobs=200,
        )
        n = len(res["idx"])
        scored = (res["idx"] >= 200) & (res["idx"] <= n - 200)
        idxs = res["idx"][scored]
        states = res["state"][scored]
        starts = res["start"][scored]
        arrivals = res["arrival"][scored]
        runtimes = res["runtime"][scored]

        assert np.max(np.abs(runtimes - true_rt_hr[idxs])) < 1e-12
        assert np.max(np.abs(arrivals - arr_true[idxs])) < 1e-12

        recomp_cost = float(np.sum(true_costs[idxs[states == "TIMEOUT-CLOUD"]]))
        recomp_jct = float(np.mean(starts - arrivals + runtimes))

        assert abs(recomp_cost - float(res["stats"]["total_cloud_cost"])) < 1e-9, (
            f"Cost accounting mismatch for mult={mult}: {recomp_cost} vs {res['stats']['total_cloud_cost']}"
        )
        assert abs(recomp_jct - float(res["stats"]["avg_jct"])) < 1e-9, (
            f"JCT accounting mismatch for mult={mult}: {recomp_jct} vs {res['stats']['avg_jct']}"
        )
    print("[PASS] test_true_cost_and_jct_accounting (0.1x and 5.0x pred_runtime)")


def test_hybrid_star_identity_and_accounting() -> None:
    df_test = pd.read_csv(HELIOS_SPLITS_DIR / "test" / "cluster_log.csv").iloc[:2000].copy()
    true_rt_hr = df_test["duration"].to_numpy(dtype=np.float64) / 3600.0
    jobs_native = build_jobs_from_df(df_test, pred_runtime_hr=true_rt_hr)
    jobs_hybrid = build_jobs_from_df(df_test, pred_runtime_hr=true_rt_hr)

    res_native = run_native_sim(
        jobs_native,
        cluster_size=32,
        waiting_policy_name="linear_capacity",
        waiting_factor=0.2,
        preempt_cloud_ratio=3.0,
        long_job_thres=0.25,
        warmup_jobs=200,
    )
    res_hybrid_zero = run_hybrid_star_sim(
        jobs_hybrid,
        cluster_size=32,
        beta=0.2,
        init_alpha=0.0,
        preempt_cloud_ratio=3.0,
        long_job_thres=0.25,
        warmup_jobs=200,
    )

    for key in ("total_cloud_cost", "avg_jct", "90_jct", "99_jct", "cluster_utilization", "preempted_jobs"):
        v1 = res_native["summary_stats"][key]
        v2 = res_hybrid_zero["summary_stats"][key]
        assert v1 == v2, f"Hybrid Star-Wait identity mismatch for {key}: {v1} vs {v2}"
    print("[PASS] test_hybrid_star_identity (bit-for-bit match + preempted_jobs match)")

    # Test 6: Accounting when init_alpha > 0
    res_hybrid_pos = run_hybrid_star_sim(
        build_jobs_from_df(df_test, pred_runtime_hr=0.8 * true_rt_hr),
        cluster_size=32,
        beta=0.2,
        init_alpha=0.04,
        preempt_cloud_ratio=3.0,
        long_job_thres=0.25,
        warmup_jobs=200,
    )
    finished = res_hybrid_pos["finished_jobs"]
    n = len(finished)
    scored_jobs = [j for j in finished if 200 <= j.idx <= n - 200]
    recomp_cost = 0.0
    recomp_preempt = 0
    jcts = []
    for j in scored_jobs:
        jcts.append(j.runtime + j.start - j.arrival)
        if j.preempt_cloud:
            recomp_preempt += 1
        if j.state == "TIMEOUT-CLOUD":
            recomp_cost += j.cost
        elif j.state == "LOCAL" and j.preempt_cloud:
            recomp_cost += j.cost / (j.runtime / 0.25)

    st = res_hybrid_pos["summary_stats"]
    assert abs(recomp_cost - st["total_cloud_cost"]) < 1e-9
    assert abs(float(np.mean(jcts)) - st["avg_jct"]) < 1e-9
    assert recomp_preempt == st["preempted_jobs"]
    assert st["preempted_jobs"] > 0
    print("[PASS] test_hybrid_star_accounting (cost, JCT, preempted_jobs)")


def test_preemption_overhead_accounting() -> None:
    df_test = pd.read_csv(HELIOS_SPLITS_DIR / "test" / "cluster_log.csv").iloc[:2000].copy()
    true_rt_hr = df_test["duration"].to_numpy(dtype=np.float64) / 3600.0
    jobs_0 = build_jobs_from_df(df_test, pred_runtime_hr=true_rt_hr)
    jobs_ovh = build_jobs_from_df(df_test, pred_runtime_hr=true_rt_hr)

    res_0 = run_hybrid_star_sim(
        jobs_0,
        cluster_size=32,
        beta=0.2,
        init_alpha=0.0,
        preempt_cloud_ratio=3.0,
        long_job_thres=0.25,
        preempt_overhead_hr=0.0,
        warmup_jobs=200,
    )
    ovh_hr = 10.0 / 60.0
    res_ovh = run_hybrid_star_sim(
        jobs_ovh,
        cluster_size=32,
        beta=0.2,
        init_alpha=0.0,
        preempt_cloud_ratio=3.0,
        long_job_thres=0.25,
        preempt_overhead_hr=ovh_hr,
        warmup_jobs=200,
    )

    finished = res_ovh["finished_jobs"]
    n = len(finished)
    scored = [j for j in finished if 200 <= j.idx <= n - 200]
    recomp_cost = 0.0
    jcts = []
    for j in scored:
        jcts.append(j.runtime + j.start - j.arrival)
        if j.state == "TIMEOUT-CLOUD":
            recomp_cost += j.cost * (1.0 + ovh_hr / j.runtime) if j.preempt_cloud else j.cost
        elif j.state == "LOCAL" and j.preempt_cloud:
            recomp_cost += j.cost * ((0.25 + ovh_hr) / j.runtime)

    st_0 = res_0["summary_stats"]
    st_ovh = res_ovh["summary_stats"]
    assert st_ovh["preempted_jobs"] > 0
    assert abs(recomp_cost - st_ovh["total_cloud_cost"]) < 1e-9
    assert abs(float(np.mean(jcts)) - st_ovh["avg_jct"]) < 1e-9
    assert st_ovh["total_cloud_cost"] > st_0["total_cloud_cost"]
    assert st_ovh["avg_jct"] > st_0["avg_jct"]
    print("[PASS] test_preemption_overhead_accounting (10-min overhead)")


def test_starburst_repo_untouched() -> None:
    proc = subprocess.run(
        [
            "git",
            "-C",
            str(STARBURST_REPO),
            "diff",
            "--stat",
            "--",
            "skyburst",
            "starburst",
            "simulator_scripts",
            "real_scripts",
            "chakra",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert proc.stdout.strip() == "", f"Original Starburst core files modified: {proc.stdout}"
    print("[PASS] test_starburst_repo_untouched (original Starburst core diff empty)")


if __name__ == "__main__":
    test_zero_future_leakage()
    test_simulator_identity_and_accounting()
    test_hybrid_star_identity_and_accounting()
    test_preemption_overhead_accounting()
    test_starburst_repo_untouched()
    print("ALL VERIFICATION TESTS PASSED!")
