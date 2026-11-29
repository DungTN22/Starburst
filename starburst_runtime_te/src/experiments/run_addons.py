"""Run add-on experiments: Tweedie load sweep, Hybrid Star-Wait + Tweedie, and preemption overhead sensitivity."""

from __future__ import annotations

import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd

_SRC_DIR = Path(__file__).resolve().parents[1]
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from core.paths import PROJECT_ROOT as BASE_DIR, RESULTS_DIR  # noqa: E402
from core.sim_runner import build_jobs_from_df, run_hybrid_star_sim, run_native_sim  # noqa: E402
from experiments.run_experiments import (  # noqa: E402
    CLUSTER_SIZES,
    INIT_RATIOS,
    SPLITS_DIR,
    STAR_GRID,
    TARGET_JCT_PCTS,
    WARMUP_JOBS,
    _calibrate_factor_for_jct,
    _get_split_data,
    _monotone_pareto_interp,
)


def _run_addon_task(task: Dict[str, Any]) -> Dict[str, Any]:
    split = task["split"]
    policy = task["policy"]
    cluster_size = int(task["cluster_size"])
    factor = float(task["waiting_factor"])
    pred_col = task.get("pred_col")
    wp_name = task["waiting_policy_name"]
    preempt_ratio = float(task.get("preempt_cloud_ratio", -1.0))
    long_thres = float(task.get("long_job_thres", -1.0))
    init_ratio = float(task.get("init_ratio", 0.0))
    overhead_min = float(task.get("overhead_min", 0.0))

    raw_df, pred_df = _get_split_data(split)
    pred_arr = pred_df[pred_col].to_numpy(dtype=np.float64) if pred_col else None
    jobs = build_jobs_from_df(raw_df, pred_runtime_hr=pred_arr)

    if wp_name == "hybrid_star":
        res = run_hybrid_star_sim(
            jobs=jobs,
            cluster_size=cluster_size,
            beta=factor,
            init_alpha=init_ratio * factor,
            preempt_cloud_ratio=preempt_ratio,
            long_job_thres=long_thres,
            preempt_overhead_hr=overhead_min / 60.0,
            warmup_jobs=WARMUP_JOBS,
            gpus_per_node=8,
            cpus_per_node=48,
        )
    else:
        res = run_native_sim(
            jobs=jobs,
            cluster_size=cluster_size,
            waiting_policy_name=wp_name,
            waiting_factor=factor,
            preempt_cloud_ratio=preempt_ratio,
            long_job_thres=long_thres,
            warmup_jobs=WARMUP_JOBS,
            gpus_per_node=8,
            cpus_per_node=48,
            quiet=True,
        )

    st = res["summary_stats"]
    return {
        "split": split,
        "policy": policy,
        "cluster_size": cluster_size,
        "waiting_policy_name": wp_name,
        "waiting_factor": factor,
        "init_ratio": init_ratio,
        "preempt_cloud_ratio": preempt_ratio,
        "long_job_thres": long_thres,
        "overhead_min": overhead_min,
        "pred_col": pred_col or "",
        "total_cloud_cost": float(st["total_cloud_cost"]),
        "avg_cloud_cost": float(st["avg_cloud_cost"]),
        "avg_jct_hr": float(st["avg_jct"]),
        "avg_waiting_hr": float(st["avg_waiting"]),
        "p90_jct_hr": float(st["90_jct"]),
        "p99_jct_hr": float(st["99_jct"]),
        "p90_wait_hr": float(st["90_wait"]),
        "p99_wait_hr": float(st["99_wait"]),
        "cluster_utilization": float(st["cluster_utilization"]),
        "system_utilization": float(st["system_utilization"]),
        "scored_jobs": int(st["scored_jobs"]),
        "cloud_jobs": int(st["cloud_jobs"]),
        "cloud_job_fraction": float(st["cloud_job_fraction"]),
        "wasted_wait_hr": float(st["wasted_wait_hr"]),
        "total_wait_hr": float(st["total_wait_hr"]),
        "preempted_jobs": int(st["preempted_jobs"]),
    }


def main() -> None:
    t_start = time.perf_counter()
    protocol = json.loads((RESULTS_DIR / "protocol.json").read_text(encoding="utf-8"))
    val_pareto_df = pd.read_csv(RESULTS_DIR / "val_pareto.csv")
    test_pareto_df = pd.read_csv(RESULTS_DIR / "test_pareto.csv")
    load_df = pd.read_csv(RESULTS_DIR / "test_load_sweep.csv")

    nw_val = val_pareto_df[val_pareto_df["policy"] == "no_wait"].iloc[0]
    nw_val_cost = float(nw_val["total_cloud_cost"])
    nw_val_jct = float(nw_val["avg_jct_hr"])

    nw_test64 = test_pareto_df[test_pareto_df["policy"] == "no_wait"].iloc[0]
    nw_test64_cost = float(nw_test64["total_cloud_cost"])
    nw_test64_jct = float(nw_test64["avg_jct_hr"])

    nw_load_map = load_df[load_df["policy"] == "no_wait"].set_index("cluster_size")

    n_workers = min(6, max(2, (os.cpu_count() or 4) - 2))
    print(f"Running add-on sweeps with {n_workers} worker processes...")

    # 1. Calibrate hybrid_star_tweedie on validation
    val_tw_tasks = [
        {
            "split": "validation",
            "policy": f"hybrid_star_tweedie_r{ir}",
            "cluster_size": 64,
            "waiting_policy_name": "hybrid_star",
            "waiting_factor": float(b),
            "init_ratio": float(ir),
            "preempt_cloud_ratio": 3.0,
            "long_job_thres": 0.25,
            "pred_col": "pred_catboost_tweedie_hr",
        }
        for ir in INIT_RATIOS
        for b in STAR_GRID
    ]
    with ProcessPoolExecutor(max_workers=n_workers) as pool:
        val_tw_rows = list(pool.map(_run_addon_task, val_tw_tasks))
    val_tw_df = pd.DataFrame(val_tw_rows)
    val_tw_df["cost_savings_pct"] = 100.0 * (nw_val_cost - val_tw_df["total_cloud_cost"]) / nw_val_cost
    val_tw_df["jct_increase_pct"] = 100.0 * (val_tw_df["avg_jct_hr"] - nw_val_jct) / nw_val_jct

    tw_ratio_scores = {}
    best_tw_ir = INIT_RATIOS[0]
    best_tw_score = -1e9
    for ir in INIT_RATIOS:
        sub = val_tw_df[val_tw_df["policy"] == f"hybrid_star_tweedie_r{ir}"]
        interp = _monotone_pareto_interp(sub, [3.0, 5.0])
        sc = 0.5 * (interp[3.0] + interp[5.0])
        tw_ratio_scores[f"tweedie_r{ir}"] = {"s3": interp[3.0], "s5": interp[5.0], "mean_3_5": sc}
        if sc > best_tw_score:
            best_tw_score = sc
            best_tw_ir = ir

    val_tw_best = val_tw_df[val_tw_df["policy"] == f"hybrid_star_tweedie_r{best_tw_ir}"].copy()
    val_tw_best["policy"] = "hybrid_star_tweedie"
    cal_tw_factor, _ = _calibrate_factor_for_jct(val_tw_best, target_jct_pct=5.0)
    print(f"Hybrid Star-Wait + Tweedie: best val init_ratio={best_tw_ir}, val +5% JCT factor={cal_tw_factor:.4f}")

    # Update val_pareto.csv cleanly
    val_pareto_df = val_pareto_df[val_pareto_df["policy"] != "hybrid_star_tweedie"].copy()
    val_pareto_df = pd.concat([val_pareto_df, val_tw_best[val_pareto_df.columns]], ignore_index=True)
    val_pareto_df.to_csv(RESULTS_DIR / "val_pareto.csv", index=False)

    # 2. Run hybrid_star_tweedie on 64-node test Pareto + catboost_tweedie & hybrid_star_tweedie load sweep
    test_tw_tasks = [
        {
            "split": "test",
            "policy": "hybrid_star_tweedie",
            "cluster_size": 64,
            "waiting_policy_name": "hybrid_star",
            "waiting_factor": float(b),
            "init_ratio": float(best_tw_ir),
            "preempt_cloud_ratio": 3.0,
            "long_job_thres": 0.25,
            "pred_col": "pred_catboost_tweedie_hr",
        }
        for b in STAR_GRID
    ]
    cal_cb_tw_factor = float(protocol["calibrated_operating_points_val_5pct_jct"]["catboost_tweedie"]["waiting_factor"])
    load_addon_tasks: List[Dict[str, Any]] = []
    for cs in CLUSTER_SIZES:
        load_addon_tasks.append(
            {
                "split": "test",
                "policy": "catboost_tweedie",
                "cluster_size": cs,
                "waiting_policy_name": "pred_linear_cost",
                "waiting_factor": cal_cb_tw_factor,
                "pred_col": "pred_catboost_tweedie_hr",
            }
        )
        load_addon_tasks.append(
            {
                "split": "test",
                "policy": "hybrid_star_tweedie",
                "cluster_size": cs,
                "waiting_policy_name": "hybrid_star",
                "waiting_factor": cal_tw_factor,
                "init_ratio": float(best_tw_ir),
                "preempt_cloud_ratio": 3.0,
                "long_job_thres": 0.25,
                "pred_col": "pred_catboost_tweedie_hr",
            }
        )

    with ProcessPoolExecutor(max_workers=n_workers) as pool:
        test_tw_rows = list(pool.map(_run_addon_task, test_tw_tasks))
        load_addon_rows = list(pool.map(_run_addon_task, load_addon_tasks))

    test_tw_df = pd.DataFrame(test_tw_rows)
    test_tw_df["cost_savings_pct"] = 100.0 * (nw_test64_cost - test_tw_df["total_cloud_cost"]) / nw_test64_cost
    test_tw_df["jct_increase_pct"] = 100.0 * (test_tw_df["avg_jct_hr"] - nw_test64_jct) / nw_test64_jct

    # Extend upper tail if needed
    max_tw_jct = float(test_tw_df["jct_increase_pct"].max())
    if max_tw_jct < 10.5:
        max_fac = float(test_tw_df["waiting_factor"].max())
        ext_tasks = [
            {
                "split": "test",
                "policy": "hybrid_star_tweedie",
                "cluster_size": 64,
                "waiting_policy_name": "hybrid_star",
                "waiting_factor": max_fac * m,
                "init_ratio": float(best_tw_ir),
                "preempt_cloud_ratio": 3.0,
                "long_job_thres": 0.25,
                "pred_col": "pred_catboost_tweedie_hr",
            }
            for m in (2.0, 4.0)
        ]
        with ProcessPoolExecutor(max_workers=n_workers) as pool:
            ext_rows = list(pool.map(_run_addon_task, ext_tasks))
        ext_df = pd.DataFrame(ext_rows)
        ext_df["cost_savings_pct"] = 100.0 * (nw_test64_cost - ext_df["total_cloud_cost"]) / nw_test64_cost
        ext_df["jct_increase_pct"] = 100.0 * (ext_df["avg_jct_hr"] - nw_test64_jct) / nw_test64_jct
        test_tw_df = pd.concat([test_tw_df, ext_df], ignore_index=True)

    print(f"Test Pareto [hybrid_star_tweedie]: max_jct_inc = {test_tw_df['jct_increase_pct'].max():.2f}%")

    # Merge cleanly into test_pareto.csv & recompute pareto_matched_jct_test.csv
    test_pareto_df = test_pareto_df[test_pareto_df["policy"] != "hybrid_star_tweedie"].copy()
    test_pareto_df = pd.concat([test_pareto_df, test_tw_df[test_pareto_df.columns]], ignore_index=True)
    test_pareto_df.to_csv(RESULTS_DIR / "test_pareto.csv", index=False)

    ordered_pols = [
        "oracle_compute",
        "gaussian_e50",
        "gaussian_e100",
        "hybrid_star_tweedie",
        "hybrid_star_cb",
        "hybrid_star_hist",
        "star_wait",
        "catboost_tweedie",
        "catboost_q80",
        "catboost_log",
        "hist_mean",
        "hist_median",
        "resource_wait",
        "constant_wait",
    ]
    pol_interp_map = {
        pol: _monotone_pareto_interp(test_pareto_df[test_pareto_df["policy"] == pol], TARGET_JCT_PCTS)
        for pol in ordered_pols
    }
    matched_rows = []
    for t_pct in TARGET_JCT_PCTS:
        orc_sav = pol_interp_map["oracle_compute"][t_pct]
        sw_sav = pol_interp_map["star_wait"][t_pct]
        rw_sav = pol_interp_map["resource_wait"][t_pct]
        for pol in ordered_pols:
            sav = pol_interp_map[pol][t_pct]
            ret = (100.0 * sav / orc_sav) if (orc_sav and not np.isnan(orc_sav) and not np.isnan(sav)) else float("nan")
            matched_rows.append(
                {
                    "target_jct_increase_pct": t_pct,
                    "policy": pol,
                    "cost_savings_pct": sav,
                    "retention_vs_oracle_pct": ret,
                    "delta_vs_star_wait_pp": sav - sw_sav,
                    "delta_vs_resource_wait_pp": sav - rw_sav,
                }
            )
    matched_df = pd.DataFrame(matched_rows)
    matched_df.to_csv(RESULTS_DIR / "pareto_matched_jct_test.csv", index=False)

    # Merge cleanly into test_load_sweep.csv
    load_addon_df = pd.DataFrame(load_addon_rows)
    base_cost = load_addon_df["cluster_size"].map(nw_load_map["total_cloud_cost"])
    base_jct = load_addon_df["cluster_size"].map(nw_load_map["avg_jct_hr"])
    load_addon_df["cost_savings_pct"] = 100.0 * (base_cost - load_addon_df["total_cloud_cost"]) / base_cost
    load_addon_df["jct_increase_pct"] = 100.0 * (load_addon_df["avg_jct_hr"] - base_jct) / base_jct
    load_addon_df["system_load_s"] = load_addon_df["cluster_size"].map(nw_load_map["system_load_s"])

    load_df = load_df[~load_df["policy"].isin(["catboost_tweedie", "hybrid_star_tweedie"])].copy()
    load_df = pd.concat([load_df, load_addon_df[load_df.columns]], ignore_index=True)
    load_df.to_csv(RESULTS_DIR / "test_load_sweep.csv", index=False)

    # 3. Preemption / Checkpoint Overhead Sensitivity (0, 5, 10, 15 minutes) at 64 nodes on test
    best_hist_ir = float(protocol["hybrid_star_best_init_ratio_hist"])
    best_cb_ir = float(protocol["hybrid_star_best_init_ratio_cb"])
    best_cb = str(protocol["best_catboost_on_validation"])

    preempt_policies = [
        ("star_wait", "", 0.0),
        ("hybrid_star_hist", "pred_hist_mean_hr", best_hist_ir),
        ("hybrid_star_cb", f"pred_{best_cb}_hr", best_cb_ir),
        ("hybrid_star_tweedie", "pred_catboost_tweedie_hr", float(best_tw_ir)),
    ]
    overhead_mins = [0.0, 5.0, 10.0, 15.0]
    ovh_tasks: List[Dict[str, Any]] = []
    # Reuse overhead_min=0.0 from test_pareto_df instead of re-running!
    for ovh in [5.0, 10.0, 15.0]:
        for pol, pcol, ir in preempt_policies:
            for b in STAR_GRID:
                ovh_tasks.append(
                    {
                        "split": "test",
                        "policy": pol,
                        "cluster_size": 64,
                        "waiting_policy_name": "hybrid_star",
                        "waiting_factor": float(b),
                        "init_ratio": float(ir),
                        "preempt_cloud_ratio": 3.0,
                        "long_job_thres": 0.25,
                        "overhead_min": float(ovh),
                        "pred_col": pcol if pcol else None,
                    }
                )
    with ProcessPoolExecutor(max_workers=n_workers) as pool:
        ovh_rows = list(pool.map(_run_addon_task, ovh_tasks))

    ovh_df = pd.DataFrame(ovh_rows)
    ovh_df["cost_savings_pct"] = 100.0 * (nw_test64_cost - ovh_df["total_cloud_cost"]) / nw_test64_cost
    ovh_df["jct_increase_pct"] = 100.0 * (ovh_df["avg_jct_hr"] - nw_test64_jct) / nw_test64_jct

    zero_ovh_df = test_pareto_df[test_pareto_df["policy"].isin([p[0] for p in preempt_policies])].copy()
    zero_ovh_df["overhead_min"] = 0.0
    common_cols = [c for c in ovh_df.columns if c in zero_ovh_df.columns]
    full_ovh_df = pd.concat([zero_ovh_df[common_cols], ovh_df[common_cols]], ignore_index=True)
    full_ovh_df.to_csv(RESULTS_DIR / "preemption_overhead_pareto.csv", index=False)

    # Summarize matched-JCT at 2%, 3%, 5% for each overhead
    ovh_summary_rows = []
    static_pols = ["oracle_compute", "catboost_tweedie", "hist_mean", "resource_wait"]
    for ovh in overhead_mins:
        for t_pct in (2.0, 3.0, 5.0):
            # Invariant preemption-free baselines
            for sp in static_pols:
                val = float(matched_df.loc[(matched_df["policy"] == sp) & (matched_df["target_jct_increase_pct"] == t_pct), "cost_savings_pct"].iloc[0])
                ovh_summary_rows.append(
                    {
                        "overhead_min": ovh,
                        "target_jct_increase_pct": t_pct,
                        "policy": sp,
                        "preemption_free": True,
                        "cost_savings_pct": val,
                    }
                )
            # Preemption-based policies
            for pol, _, _ in preempt_policies:
                sub = full_ovh_df[(full_ovh_df["overhead_min"] == ovh) & (full_ovh_df["policy"] == pol)]
                interp = _monotone_pareto_interp(sub, [t_pct])
                ovh_summary_rows.append(
                    {
                        "overhead_min": ovh,
                        "target_jct_increase_pct": t_pct,
                        "policy": pol,
                        "preemption_free": False,
                        "cost_savings_pct": interp[t_pct],
                    }
                )
    ovh_sum_df = pd.DataFrame(ovh_summary_rows)
    ovh_sum_df.to_csv(RESULTS_DIR / "preemption_overhead_summary.csv", index=False)

    elapsed = round(time.perf_counter() - t_start, 2)
    addon_meta = {
        "hybrid_star_tweedie_best_init_ratio": best_tw_ir,
        "hybrid_star_tweedie_val_ratio_scores": tw_ratio_scores,
        "hybrid_star_tweedie_cal_factor_val_5pct": cal_tw_factor,
        "catboost_tweedie_cal_factor_val_5pct": cal_cb_tw_factor,
        "overhead_mins": overhead_mins,
        "addons_elapsed_seconds": elapsed,
    }
    (RESULTS_DIR / "addons_protocol.json").write_text(json.dumps(addon_meta, indent=2), encoding="utf-8")
    print(f"Completed add-on experiments in {elapsed}s!")
    print("\n=== PREEMPTION OVERHEAD SUMMARY (+2% and +5% JCT) ===")
    print(ovh_sum_df[ovh_sum_df["target_jct_increase_pct"].isin([2.0, 5.0])].pivot(
        index=["target_jct_increase_pct", "policy"], columns="overhead_min", values="cost_savings_pct"
    ).to_string())


if __name__ == "__main__":
    main()
