"""Run validation calibration, 64-node test Pareto curves, and cluster-size load sweeps."""

from __future__ import annotations

import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd

_SRC_DIR = Path(__file__).resolve().parents[1]
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from core.paths import HELIOS_SPLITS_DIR as SPLITS_DIR, PROJECT_ROOT as BASE_DIR, RESULTS_DIR  # noqa: E402
from core.sim_runner import build_jobs_from_df, run_hybrid_star_sim, run_native_sim  # noqa: E402

WARMUP_JOBS = 1000
BASE_ALPHA_GRID = [0.001, 0.0025, 0.005, 0.01, 0.02, 0.03, 0.04, 0.06, 0.08, 0.12, 0.2, 0.35, 0.6, 1.0, 2.0, 4.0]
CONSTANT_GRID = [0.02, 0.05, 0.1, 0.2, 0.35, 0.5, 0.75, 1.0, 1.5, 2.5, 4.0, 8.0, 16.0]
RESOURCE_GRID = [0.005, 0.01, 0.02, 0.04, 0.08, 0.12, 0.2, 0.35, 0.5, 0.8, 1.2, 2.0, 4.0, 8.0]
STAR_GRID = [0.01, 0.02, 0.04, 0.08, 0.12, 0.2, 0.3, 0.5, 0.8, 1.2, 2.0, 4.0, 8.0, 16.0, 32.0]
INIT_RATIOS = [0.1, 0.2, 0.4]
CLUSTER_SIZES = [32, 40, 48, 56, 64, 72, 80, 96, 112]
TARGET_JCT_PCTS = [1.0, 2.0, 3.0, 5.0, 8.0, 10.0]

_WORKER_DATA: Dict[str, Any] = {}


def _get_split_data(split: str) -> Tuple[pd.DataFrame, pd.DataFrame]:
    key = f"df_{split}"
    if key not in _WORKER_DATA:
        raw_df = pd.read_csv(SPLITS_DIR / split / "cluster_log.csv")
        pred_file = "val_predictions.csv" if split == "validation" else "test_predictions.csv"
        pred_df = pd.read_csv(RESULTS_DIR / pred_file)
        assert len(raw_df) == len(pred_df)
        assert np.array_equal(raw_df["job_id"].to_numpy(), pred_df["job_id"].to_numpy())
        _WORKER_DATA[key] = (raw_df, pred_df)
    return _WORKER_DATA[key]


def _run_one_task(task: Dict[str, Any]) -> Dict[str, Any]:
    split = task["split"]
    policy = task["policy"]
    cluster_size = int(task["cluster_size"])
    factor = float(task["waiting_factor"])
    pred_col = task.get("pred_col")
    wp_name = task["waiting_policy_name"]
    preempt_ratio = float(task.get("preempt_cloud_ratio", -1.0))
    long_thres = float(task.get("long_job_thres", -1.0))
    init_ratio = float(task.get("init_ratio", 0.0))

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


def _build_base_pareto_tasks(split: str, alpha_scales: Dict[str, float]) -> List[Dict[str, Any]]:
    tasks: List[Dict[str, Any]] = [
        {
            "split": split,
            "policy": "no_wait",
            "cluster_size": 64,
            "waiting_policy_name": "zero",
            "waiting_factor": 1.0,
        }
    ]
    for c in CONSTANT_GRID:
        tasks.append(
            {
                "split": split,
                "policy": "constant_wait",
                "cluster_size": 64,
                "waiting_policy_name": "constant",
                "waiting_factor": float(c),
            }
        )
    for r in RESOURCE_GRID:
        tasks.append(
            {
                "split": split,
                "policy": "resource_wait",
                "cluster_size": 64,
                "waiting_policy_name": "linear_capacity",
                "waiting_factor": float(r),
            }
        )
    for b in STAR_GRID:
        tasks.append(
            {
                "split": split,
                "policy": "star_wait",
                "cluster_size": 64,
                "waiting_policy_name": "linear_capacity",
                "waiting_factor": float(b),
                "preempt_cloud_ratio": 3.0,
                "long_job_thres": 0.25,
            }
        )
    for a in BASE_ALPHA_GRID:
        tasks.append(
            {
                "split": split,
                "policy": "oracle_compute",
                "cluster_size": 64,
                "waiting_policy_name": "linear_cost",
                "waiting_factor": float(a),
            }
        )

    pred_policies = [
        ("gaussian_e50", "pred_gaussian_e50_hr", 1.0),
        ("gaussian_e100", "pred_gaussian_e100_hr", 1.0),
        ("hist_median", "pred_hist_median_hr", alpha_scales["hist_median"]),
        ("hist_mean", "pred_hist_mean_hr", max(1.0, alpha_scales["hist_mean"])),
        ("catboost_log", "pred_catboost_log_hr", alpha_scales["catboost_log"]),
        ("catboost_tweedie", "pred_catboost_tweedie_hr", max(1.0, alpha_scales["catboost_tweedie"])),
        ("catboost_q80", "pred_catboost_q80_hr", alpha_scales["catboost_q80"]),
    ]
    for pname, col, scale in pred_policies:
        for a in BASE_ALPHA_GRID:
            tasks.append(
                {
                    "split": split,
                    "policy": pname,
                    "cluster_size": 64,
                    "waiting_policy_name": "pred_linear_cost",
                    "waiting_factor": float(a * scale),
                    "pred_col": col,
                }
            )
    return tasks


def _build_hybrid_star_tasks(
    split: str, policy: str, pred_col: str, init_ratio: float
) -> List[Dict[str, Any]]:
    return [
        {
            "split": split,
            "policy": policy,
            "cluster_size": 64,
            "waiting_policy_name": "hybrid_star",
            "waiting_factor": float(b),
            "init_ratio": float(init_ratio),
            "preempt_cloud_ratio": 3.0,
            "long_job_thres": 0.25,
            "pred_col": pred_col,
        }
        for b in STAR_GRID
    ]


def _add_relative_cols(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    nw = out[out["policy"] == "no_wait"].set_index("cluster_size")
    base_cost = out["cluster_size"].map(nw["total_cloud_cost"])
    base_jct = out["cluster_size"].map(nw["avg_jct_hr"])
    out["cost_savings_pct"] = 100.0 * (base_cost - out["total_cloud_cost"]) / base_cost
    out["jct_increase_pct"] = 100.0 * (out["avg_jct_hr"] - base_jct) / base_jct
    return out


def _monotone_pareto_interp(sub: pd.DataFrame, targets: List[float]) -> Dict[float, float]:
    sub_s = sub.sort_values("jct_increase_pct").copy()
    x = sub_s["jct_increase_pct"].to_numpy(dtype=np.float64)
    y = sub_s["cost_savings_pct"].to_numpy(dtype=np.float64)
    x = np.concatenate(([0.0], x))
    y = np.concatenate(([0.0], y))
    order = np.argsort(x)
    x = x[order]
    y = y[order]
    y_env = np.maximum.accumulate(y)
    uniq_x = np.unique(x)
    agg_x = [float(xv) for xv in uniq_x]
    agg_y = [float(np.max(y_env[x == xv])) for xv in uniq_x]
    agg_x_arr = np.asarray(agg_x, dtype=np.float64)
    agg_y_arr = np.asarray(agg_y, dtype=np.float64)

    res: Dict[float, float] = {}
    for t in targets:
        res[t] = float("nan") if t > agg_x_arr[-1] else float(np.interp(t, agg_x_arr, agg_y_arr))
    return res


def _calibrate_factor_for_jct(sub: pd.DataFrame, target_jct_pct: float = 5.0) -> Tuple[float, float]:
    sub_s = sub.sort_values("waiting_factor").reset_index(drop=True)
    factors = sub_s["waiting_factor"].to_numpy(dtype=np.float64)
    jcts = sub_s["jct_increase_pct"].to_numpy(dtype=np.float64)

    for i in range(len(sub_s) - 1):
        if (jcts[i] <= target_jct_pct <= jcts[i + 1]) and factors[i] > 0 and factors[i + 1] > 0:
            denom = jcts[i + 1] - jcts[i]
            if denom > 1e-9:
                w = (target_jct_pct - jcts[i]) / denom
                log_f = (1.0 - w) * np.log(factors[i]) + w * np.log(factors[i + 1])
                return float(np.exp(log_f)), float(target_jct_pct)

    best_idx = int(np.argmin(np.abs(jcts - target_jct_pct)))
    return float(factors[best_idx]), float(jcts[best_idx])


def main() -> None:
    t_start = time.perf_counter()
    selection = json.loads((RESULTS_DIR / "predictor_selection.json").read_text(encoding="utf-8"))
    alpha_scales = selection["alpha_scales_from_val"]

    n_workers = min(6, max(2, (os.cpu_count() or 4) - 2))
    print(f"Running sweeps with {n_workers} worker processes...")

    # Part A1: Validation base Pareto sweep
    val_tasks = _build_base_pareto_tasks("validation", alpha_scales)
    with ProcessPoolExecutor(max_workers=n_workers) as pool:
        val_rows = list(pool.map(_run_one_task, val_tasks))
    val_base_df = _add_relative_cols(pd.DataFrame(val_rows))

    cb_variants = ["catboost_log", "catboost_tweedie", "catboost_q80"]
    cb_val_scores = {}
    for pol in cb_variants:
        interp = _monotone_pareto_interp(val_base_df[val_base_df["policy"] == pol], [3.0, 5.0])
        cb_val_scores[pol] = {
            "savings_at_3pct": interp[3.0],
            "savings_at_5pct": interp[5.0],
            "mean_3_5": 0.5 * (interp[3.0] + interp[5.0]),
        }
    best_cb = max(cb_variants, key=lambda p: cb_val_scores[p]["mean_3_5"])
    print("Validation CatBoost selection:", best_cb, cb_val_scores)

    # Part A2: Validation init_ratio tuning for Hybrid Star-Wait (zero-AI hist_mean & best_cb)
    hybrid_tasks = []
    for ir in INIT_RATIOS:
        hybrid_tasks.extend(_build_hybrid_star_tasks("validation", f"hybrid_star_hist_r{ir}", "pred_hist_mean_hr", ir))
        hybrid_tasks.extend(_build_hybrid_star_tasks("validation", f"hybrid_star_cb_r{ir}", f"pred_{best_cb}_hr", ir))
    with ProcessPoolExecutor(max_workers=n_workers) as pool:
        hybrid_val_rows = list(pool.map(_run_one_task, hybrid_tasks))

    # Combine with no_wait validation baseline to compute relative metrics
    nw_val_row = [r for r in val_rows if r["policy"] == "no_wait"]
    hybrid_val_df = _add_relative_cols(pd.DataFrame(nw_val_row + hybrid_val_rows))
    hybrid_val_df = hybrid_val_df[hybrid_val_df["policy"] != "no_wait"].copy()

    hybrid_ratio_scores = {}
    best_ratio_hist = INIT_RATIOS[0]
    best_score_hist = -1e9
    best_ratio_cb = INIT_RATIOS[0]
    best_score_cb = -1e9
    for ir in INIT_RATIOS:
        ih = _monotone_pareto_interp(hybrid_val_df[hybrid_val_df["policy"] == f"hybrid_star_hist_r{ir}"], [3.0, 5.0])
        ic = _monotone_pareto_interp(hybrid_val_df[hybrid_val_df["policy"] == f"hybrid_star_cb_r{ir}"], [3.0, 5.0])
        sh = 0.5 * (ih[3.0] + ih[5.0])
        sc = 0.5 * (ic[3.0] + ic[5.0])
        hybrid_ratio_scores[f"hist_r{ir}"] = {"s3": ih[3.0], "s5": ih[5.0], "mean_3_5": sh}
        hybrid_ratio_scores[f"cb_r{ir}"] = {"s3": ic[3.0], "s5": ic[5.0], "mean_3_5": sc}
        if sh > best_score_hist:
            best_score_hist = sh
            best_ratio_hist = ir
        if sc > best_score_cb:
            best_score_cb = sc
            best_ratio_cb = ir

    print(f"Validation Hybrid Star-Wait init_ratio: hist={best_ratio_hist}, cb={best_ratio_cb}")
    hybrid_val_selected = hybrid_val_df[
        hybrid_val_df["policy"].isin([f"hybrid_star_hist_r{best_ratio_hist}", f"hybrid_star_cb_r{best_ratio_cb}"])
    ].copy()
    hybrid_val_selected["policy"] = hybrid_val_selected["policy"].replace(
        {
            f"hybrid_star_hist_r{best_ratio_hist}": "hybrid_star_hist",
            f"hybrid_star_cb_r{best_ratio_cb}": "hybrid_star_cb",
        }
    )
    val_df = pd.concat([val_base_df, hybrid_val_selected], ignore_index=True)
    val_df.to_csv(RESULTS_DIR / "val_pareto.csv", index=False)

    # Calibrate operating factor for each policy on validation (~ +5.0% JCT increase)
    calibrated: Dict[str, Dict[str, Any]] = {}
    all_cal_pols = [
        "constant_wait",
        "resource_wait",
        "star_wait",
        "hybrid_star_hist",
        "hybrid_star_cb",
        "oracle_compute",
        "gaussian_e50",
        "gaussian_e100",
        "hist_median",
        "hist_mean",
        "catboost_log",
        "catboost_tweedie",
        "catboost_q80",
    ]
    for pol in all_cal_pols:
        sub = val_df[val_df["policy"] == pol]
        fac, val_jct = _calibrate_factor_for_jct(sub, target_jct_pct=5.0)
        sample_row = sub.iloc[0]
        calibrated[pol] = {
            "waiting_policy_name": str(sample_row["waiting_policy_name"]),
            "waiting_factor": fac,
            "init_ratio": float(sample_row["init_ratio"]),
            "preempt_cloud_ratio": float(sample_row["preempt_cloud_ratio"]),
            "long_job_thres": float(sample_row["long_job_thres"]),
            "pred_col": str(sample_row["pred_col"]),
            "val_target_jct_pct": val_jct,
        }

    # Part B: Test Pareto Sweep (64 nodes)
    test_tasks = _build_base_pareto_tasks("test", alpha_scales)
    test_tasks.extend(_build_hybrid_star_tasks("test", "hybrid_star_hist", "pred_hist_mean_hr", best_ratio_hist))
    test_tasks.extend(_build_hybrid_star_tasks("test", "hybrid_star_cb", f"pred_{best_cb}_hr", best_ratio_cb))
    with ProcessPoolExecutor(max_workers=n_workers) as pool:
        test_rows = list(pool.map(_run_one_task, test_tasks))
    test_df = _add_relative_cols(pd.DataFrame(test_rows))

    # Automatically extend upper tail if any policy stops short of +10.5% JCT
    extra_tasks: List[Dict[str, Any]] = []
    for pol in test_df["policy"].unique():
        if pol == "no_wait":
            continue
        sub = test_df[test_df["policy"] == pol]
        max_j = float(sub["jct_increase_pct"].max())
        if max_j < 10.5:
            max_fac = float(sub["waiting_factor"].max())
            sample_row = sub.iloc[0]
            for mult in (2.0, 4.0, 8.0):
                extra_tasks.append(
                    {
                        "split": "test",
                        "policy": pol,
                        "cluster_size": 64,
                        "waiting_policy_name": str(sample_row["waiting_policy_name"]),
                        "waiting_factor": max_fac * mult,
                        "init_ratio": float(sample_row["init_ratio"]),
                        "preempt_cloud_ratio": float(sample_row["preempt_cloud_ratio"]),
                        "long_job_thres": float(sample_row["long_job_thres"]),
                        "pred_col": str(sample_row["pred_col"]) or None,
                    }
                )
    if extra_tasks:
        print(f"Extending {len(extra_tasks)} upper-tail points to cover >=10% JCT...")
        with ProcessPoolExecutor(max_workers=n_workers) as pool:
            extra_rows = list(pool.map(_run_one_task, extra_tasks))
        test_df = _add_relative_cols(pd.DataFrame(test_rows + extra_rows))

    test_df.to_csv(RESULTS_DIR / "test_pareto.csv", index=False)

    for pol in test_df["policy"].unique():
        if pol == "no_wait":
            continue
        max_j = float(test_df.loc[test_df["policy"] == pol, "jct_increase_pct"].max())
        print(f"Test Pareto JCT span [{pol:18s}]: max_jct_inc = {max_j:6.2f}%")

    # Matched-JCT table
    matched_rows = []
    ordered_pols = [
        "oracle_compute",
        "gaussian_e50",
        "gaussian_e100",
        "hybrid_star_cb",
        "hybrid_star_hist",
        "star_wait",
        "catboost_log",
        "catboost_tweedie",
        "catboost_q80",
        "hist_mean",
        "hist_median",
        "resource_wait",
        "constant_wait",
    ]
    pol_interp_map = {
        pol: _monotone_pareto_interp(test_df[test_df["policy"] == pol], TARGET_JCT_PCTS)
        for pol in ordered_pols
    }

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
    pd.DataFrame(matched_rows).to_csv(RESULTS_DIR / "pareto_matched_jct_test.csv", index=False)

    # 3-seed check for Gaussian e50 and e100 at calibrated points on test (64 nodes)
    seed_tasks = []
    for pol in ("gaussian_e50", "gaussian_e100"):
        cal = calibrated[pol]
        for s in (42, 43, 44):
            col = f"pred_{pol}_hr" if s == 42 else f"pred_{pol}_s{s}_hr"
            seed_tasks.append(
                {
                    "split": "test",
                    "policy": f"{pol}_seed{s}",
                    "cluster_size": 64,
                    "waiting_policy_name": "pred_linear_cost",
                    "waiting_factor": cal["waiting_factor"],
                    "pred_col": col,
                }
            )
    seed_tasks.append(
        {
            "split": "test",
            "policy": "no_wait",
            "cluster_size": 64,
            "waiting_policy_name": "zero",
            "waiting_factor": 1.0,
        }
    )
    with ProcessPoolExecutor(max_workers=n_workers) as pool:
        seed_rows = list(pool.map(_run_one_task, seed_tasks))
    seed_df = _add_relative_cols(pd.DataFrame(seed_rows))
    seed_df[seed_df["policy"] != "no_wait"].to_csv(RESULTS_DIR / "gaussian_seed_sensitivity.csv", index=False)

    # Part C: Test Load Sweep across cluster sizes using validation-calibrated factors
    load_pols = [
        "constant_wait",
        "resource_wait",
        "star_wait",
        "hybrid_star_hist",
        "hybrid_star_cb",
        "oracle_compute",
        "gaussian_e50",
        "gaussian_e100",
        "hist_median",
        "hist_mean",
        best_cb,
    ]
    if "catboost_log" not in load_pols:
        load_pols.append("catboost_log")

    load_tasks: List[Dict[str, Any]] = []
    for cs in CLUSTER_SIZES:
        load_tasks.append(
            {
                "split": "test",
                "policy": "no_wait",
                "cluster_size": cs,
                "waiting_policy_name": "zero",
                "waiting_factor": 1.0,
            }
        )
        for pol in load_pols:
            cal = calibrated[pol]
            load_tasks.append(
                {
                    "split": "test",
                    "policy": pol,
                    "cluster_size": cs,
                    "waiting_policy_name": cal["waiting_policy_name"],
                    "waiting_factor": cal["waiting_factor"],
                    "init_ratio": cal["init_ratio"],
                    "preempt_cloud_ratio": cal["preempt_cloud_ratio"],
                    "long_job_thres": cal["long_job_thres"],
                    "pred_col": cal["pred_col"] if cal["pred_col"] else None,
                }
            )
    with ProcessPoolExecutor(max_workers=n_workers) as pool:
        load_rows = list(pool.map(_run_one_task, load_tasks))
    load_df = _add_relative_cols(pd.DataFrame(load_rows))

    raw_test = pd.read_csv(SPLITS_DIR / "test" / "cluster_log.csv")
    sub_dt = pd.to_datetime(raw_test["submit_time"])
    total_gpu_hr = float((raw_test["gpu_num"] * raw_test["duration"] / 3600.0).sum())
    total_span_hr = float((sub_dt.max() - sub_dt.min()).total_seconds() / 3600.0)
    load_df["system_load_s"] = total_gpu_hr / (load_df["cluster_size"] * 8.0 * total_span_hr)
    load_df.to_csv(RESULTS_DIR / "test_load_sweep.csv", index=False)

    elapsed = round(time.perf_counter() - t_start, 2)
    protocol = {
        "best_catboost_on_validation": best_cb,
        "catboost_val_scores": cb_val_scores,
        "hybrid_star_best_init_ratio_hist": best_ratio_hist,
        "hybrid_star_best_init_ratio_cb": best_ratio_cb,
        "hybrid_star_val_ratio_scores": hybrid_ratio_scores,
        "calibrated_operating_points_val_5pct_jct": calibrated,
        "cluster_sizes": CLUSTER_SIZES,
        "warmup_jobs": WARMUP_JOBS,
        "gpus_per_node": 8,
        "cpus_per_node": 48,
        "sched_alg": "fifo",
        "binpack_alg": "first-fit",
        "loop": True,
        "test_total_gpu_hours": total_gpu_hr,
        "test_span_hours": total_span_hr,
        "experiments_elapsed_seconds": elapsed,
        "predictor_selection": selection,
    }
    (RESULTS_DIR / "protocol.json").write_text(json.dumps(protocol, indent=2), encoding="utf-8")
    print(f"Completed all sweeps in {elapsed}s!")


if __name__ == "__main__":
    main()
