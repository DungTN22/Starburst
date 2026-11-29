"""Module C: Rigor & Codex-Caveat Audit Pack + Philly Stress + Raw FAILED/KILLED Traces."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd
from catboost import CatBoostRegressor

_SRC_DIR = Path(__file__).resolve().parents[1]
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from core.data_features import (  # noqa: E402
    ALL_MODEL_FEATURES,
    CAT_FEATURES,
    SHRINKAGE_MS,
    extract_causal_features,
    get_split_training_masks,
)
from core.eval_utils import evaluate_envelope_under_cap, evaluate_val_frozen_policy  # noqa: E402
from core.paths import (  # noqa: E402
    HELIOS_ORIG_LOG,
    HELIOS_SPLITS_DIR,
    PHILLY_LOG_PATH as PHILLY_LOG,
    PROJECT_ROOT as ROOT,
    RESULTS_DIR,
)
from core.sim_runner import (  # noqa: E402
    align_predictions_by_id,
    build_jobs_from_df,
    run_hybrid_star_sim,
    run_native_sim,
)
from core.train_predictors import compute_prediction_metrics  # noqa: E402
from experiments.run_experiments import BASE_ALPHA_GRID, RESOURCE_GRID, STAR_GRID, WARMUP_JOBS  # noqa: E402

MAX_WORKERS = min(8, os.cpu_count() or 8)
SEEDS_5 = [42, 123, 456, 789, 2026]
NONPREEMPT_FRACS = [0.0, 0.25, 0.50, 0.75, 1.0]
C5_ALPHA_GRID = [0.0025, 0.01, 0.03, 0.06, 0.12, 0.25, 0.6, 1.5, 4.0]
C5_RES_GRID = [0.01, 0.04, 0.12, 0.35, 0.8, 2.0, 4.0]
C5_STAR_GRID = [0.02, 0.08, 0.2, 0.5, 1.2, 4.0, 12.0, 32.0]

_TRACE_CACHE: Dict[str, pd.DataFrame] = {}


def _get_df(tag: str, path: Path) -> pd.DataFrame:
    if tag not in _TRACE_CACHE:
        _TRACE_CACHE[tag] = pd.read_csv(path)
    return _TRACE_CACHE[tag]


def _worker_sim(task: Dict[str, Any]) -> Dict[str, Any]:
    df_raw = _get_df(str(task["df_tag"]), Path(task["df_path"]))
    pred_arr = task.get("pred_arr")
    jobs = build_jobs_from_df(df_raw, pred_runtime_hr=pred_arr)
    cluster_size = int(task["cluster_size"])
    factor = float(task["factor"])
    mode = str(task["mode"])

    if mode == "hybrid":
        res = run_hybrid_star_sim(
            jobs=jobs,
            cluster_size=cluster_size,
            beta=factor,
            init_alpha=float(task.get("init_alpha_mult", 0.0)) * factor,
            preempt_cloud_ratio=float(task.get("preempt_cloud_ratio", 3.0)),
            long_job_thres=float(task.get("long_job_thres", 0.25)),
            preempt_overhead_hr=float(task.get("ovh_base_min", 0.0)) / 60.0,
            preempt_overhead_per_gpu_hr=float(task.get("ovh_gpu_min", 0.0)) / 60.0,
            cost_gate_threshold=float(task.get("cost_gate", 0.0)),
            non_preemptible_mask=task.get("non_preemptible_mask"),
            include_first_cloud_seg_on_retimeout=bool(task.get("include_first_seg", True)),
            symmetric_warmup_cohort=True,
            warmup_jobs=WARMUP_JOBS,
            gpus_per_node=8,
            cpus_per_node=48,
        )
    else:
        res = run_native_sim(
            jobs=jobs,
            cluster_size=cluster_size,
            waiting_policy_name=str(task["wp_name"]),
            waiting_factor=factor,
            preempt_cloud_ratio=float(task.get("preempt_cloud_ratio", -1.0)),
            long_job_thres=float(task.get("long_job_thres", -1.0)),
            warmup_jobs=WARMUP_JOBS,
            gpus_per_node=8,
            cpus_per_node=48,
            quiet=True,
        )

    st = res["summary_stats"]
    out = dict(task.get("meta", {}))
    out.update(
        {
            "policy": str(task["policy"]),
            "cluster_size": cluster_size,
            "factor": factor,
            "total_cloud_cost": float(st["total_cloud_cost"]),
            "avg_jct_hr": float(st["avg_jct"]),
            "p90_jct_hr": float(st["90_jct"]),
            "p99_jct_hr": float(st["99_jct"]),
            "cluster_utilization": float(st["cluster_utilization"]),
            "cloud_jobs": int(st["cloud_jobs"]),
            "preempted_jobs": int(st["preempted_jobs"]),
            "retimeout_cloud_jobs": int(st.get("retimeout_cloud_jobs", 0)),
        }
    )
    return out


def _attach_rel(df: pd.DataFrame, nw_cost: float, nw_jct: float) -> pd.DataFrame:
    out = df.copy()
    out["cost_savings_pct"] = 100.0 * (nw_cost - out["total_cloud_cost"]) / nw_cost
    out["jct_increase_pct"] = 100.0 * (out["avg_jct_hr"] - nw_jct) / nw_jct
    return out


def _prepare_xy(df: pd.DataFrame) -> pd.DataFrame:
    x = df[ALL_MODEL_FEATURES].copy()
    for c in CAT_FEATURES:
        x[c] = x[c].astype(str)
    return x


def _load_philly_clean() -> Tuple[pd.DataFrame, Dict[str, Any]]:
    with open(PHILLY_LOG, "r", encoding="utf-8") as f:
        raw = json.load(f)
    rows: List[Dict[str, Any]] = []
    status_counts: Dict[str, int] = {}
    excluded_nonpass = 0
    excluded_invalid = 0
    for idx, rec in enumerate(raw):
        st = str(rec.get("status", "Unknown"))
        status_counts[st] = status_counts.get(st, 0) + 1
        if st != "Pass":
            excluded_nonpass += 1
            continue
        sub_str = rec.get("submitted_time")
        atts = rec.get("attempts") or []
        if not sub_str or not atts:
            excluded_invalid += 1
            continue
        att = atts[-1]
        st_str, ed_str, detail = att.get("start_time"), att.get("end_time"), att.get("detail") or []
        if not st_str or not ed_str or not detail:
            excluded_invalid += 1
            continue
        gpu_num = sum(len(d.get("gpus", [])) for d in detail)
        if gpu_num <= 0:
            excluded_invalid += 1
            continue
        rows.append(
            {
                "job_id": str(rec.get("jobid", f"philly_{idx}")),
                "user": str(rec.get("user", "unknown")),
                "vc": str(rec.get("vc", "unknown")),
                "submit_time": sub_str,
                "start_time": st_str,
                "end_time": ed_str,
                "gpu_num": int(gpu_num),
                "cpu_num": 0,
                "node_num": int(len(detail)),
            }
        )
    df = pd.DataFrame(rows)
    df["submit_dt"] = pd.to_datetime(df["submit_time"], errors="coerce")
    df["start_dt"] = pd.to_datetime(df["start_time"], errors="coerce")
    df["end_dt"] = pd.to_datetime(df["end_time"], errors="coerce")
    n_pre_dur = len(df)
    df = df.dropna(subset=["submit_dt", "start_dt", "end_dt"]).copy()
    df["duration_sec"] = (df["end_dt"] - df["start_dt"]).dt.total_seconds().astype(np.float64)
    df = df[df["duration_sec"] > 0.0].copy()
    excluded_dur = n_pre_dur - len(df)
    df = df.sort_values(["submit_dt", "job_id"], kind="mergesort").reset_index(drop=True)
    n = len(df)
    n_tr, n_val = int(0.60 * n), int(0.20 * n)
    splits = np.array(["test"] * n, dtype=object)
    splits[:n_tr] = "train"
    splits[n_tr : n_tr + n_val] = "validation"
    df["split"] = splits
    t0 = df["submit_dt"].min()
    df["submit_sec"] = (df["submit_dt"] - t0).dt.total_seconds().astype(np.float64)
    df["end_sec"] = (df["end_dt"] - t0).dt.total_seconds().astype(np.float64)
    df["duration"] = df["duration_sec"]
    df["runtime_hr"] = df["duration_sec"] / 3600.0
    df["resource_weight"] = df["gpu_num"].astype(np.float64)
    df["true_cost"] = df["resource_weight"] * df["runtime_hr"]
    audit = {
        "raw_total": len(raw),
        "raw_status_counts": status_counts,
        "excluded_nonpass": excluded_nonpass,
        "excluded_invalid_alloc_or_time": excluded_invalid + excluded_dur,
        "retained": len(df),
    }
    return df, audit


def _load_raw_with_failures(source: str) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    if source == "helios_raw":
        raw_df = pd.read_csv(HELIOS_ORIG_LOG)
        raw_n = len(raw_df)
        raw_states = raw_df["state"].value_counts().to_dict()
        df = raw_df[(raw_df["gpu_num"] >= 1) & (raw_df["duration"] > 0)].copy()
        df["submit_dt"] = pd.to_datetime(df["submit_time"])
        df["start_dt"] = pd.to_datetime(df["start_time"])
        df["end_dt"] = pd.to_datetime(df["end_time"])
        df["duration_sec"] = df["duration"].astype(np.float64)
        df["resource_weight"] = df["gpu_num"].astype(np.float64) + df["cpu_num"].astype(np.float64) / 53.0
        audit = {
            "source": "helios_raw",
            "raw_total": raw_n,
            "excluded_cpu_or_zero_dur": raw_n - len(df),
            "retained": len(df),
            "retained_states": df["state"].value_counts().to_dict(),
            "raw_states": raw_states,
        }
    else:
        with open(PHILLY_LOG, "r", encoding="utf-8") as f:
            raw = json.load(f)
        rows = []
        excluded_invalid = 0
        for idx, rec in enumerate(raw):
            sub_str = rec.get("submitted_time")
            atts = rec.get("attempts") or []
            if not sub_str or not atts:
                excluded_invalid += 1
                continue
            # Final-attempt replay: inspect last recorded attempt
            att = atts[-1]
            st_str, ed_str, detail = att.get("start_time"), att.get("end_time"), att.get("detail") or []
            if not st_str or not ed_str or not detail:
                excluded_invalid += 1
                continue
            gpu_num = sum(len(d.get("gpus", [])) for d in detail)
            if gpu_num <= 0:
                excluded_invalid += 1
                continue
            rows.append(
                {
                    "job_id": str(rec.get("jobid", f"philly_raw_{idx}")),
                    "user": str(rec.get("user", "unknown")),
                    "vc": str(rec.get("vc", "unknown")),
                    "state": str(rec.get("status", "Unknown")),
                    "submit_time": sub_str,
                    "start_time": st_str,
                    "end_time": ed_str,
                    "gpu_num": int(gpu_num),
                    "cpu_num": 0,
                    "node_num": int(len(detail)),
                }
            )
        df = pd.DataFrame(rows)
        df["submit_dt"] = pd.to_datetime(df["submit_time"], errors="coerce")
        df["start_dt"] = pd.to_datetime(df["start_time"], errors="coerce")
        df["end_dt"] = pd.to_datetime(df["end_time"], errors="coerce")
        pre_n = len(df)
        df = df.dropna(subset=["submit_dt", "start_dt", "end_dt"]).copy()
        df["duration_sec"] = (df["end_dt"] - df["start_dt"]).dt.total_seconds().astype(np.float64)
        df = df[df["duration_sec"] > 0.0].copy()
        excluded_dur = pre_n - len(df)
        df["duration"] = df["duration_sec"]
        df["resource_weight"] = df["gpu_num"].astype(np.float64)
        audit = {
            "source": "philly_raw_final_attempt",
            "raw_total": len(raw),
            "excluded_no_alloc_or_nonpositive_dur": excluded_invalid + excluded_dur,
            "retained": len(df),
            "retained_states": df["state"].value_counts().to_dict(),
        }

    df = df.sort_values(["submit_dt", "job_id"], kind="mergesort").reset_index(drop=True)
    n = len(df)
    n_tr, n_val = int(0.60 * n), int(0.20 * n)
    splits = np.array(["test"] * n, dtype=object)
    splits[:n_tr] = "train"
    splits[n_tr : n_tr + n_val] = "validation"
    df["split"] = splits
    t0 = df["submit_dt"].min()
    df["submit_sec"] = (df["submit_dt"] - t0).dt.total_seconds().astype(np.float64)
    df["end_sec"] = (df["end_dt"] - t0).dt.total_seconds().astype(np.float64)
    df["runtime_hr"] = df["duration_sec"] / 3600.0
    df["true_cost"] = df["resource_weight"] * df["runtime_hr"]
    return df, audit


def step_c0_cache_philly() -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    print("[C0] Building & caching Philly Pass predictions...")
    proto = json.loads((RESULTS_DIR / "philly_protocol.json").read_text(encoding="utf-8"))
    ph_df, _ = _load_philly_clean()
    df_feat = extract_causal_features(ph_df)
    cut_val = df_feat.loc[df_feat["split"] == "validation", "submit_dt"].min()
    cut_test = df_feat.loc[df_feat["split"] == "test", "submit_dt"].min()
    val_tr_mask, test_tr_mask = get_split_training_masks(df_feat, cut_val, cut_test)
    df_val_tr = df_feat.loc[val_tr_mask].copy()
    df_val = df_feat.loc[df_feat["split"] == "validation"].copy()
    df_test_tr = df_feat.loc[test_tr_mask].copy()
    df_test = df_feat.loc[df_feat["split"] == "test"].copy()

    m_best = int(proto["best_hist_mean_m"])
    tw_cfg = proto["best_tweedie_cfg"]
    log_cfg = proto["best_log_cfg"]

    x_vtr, x_val = _prepare_xy(df_val_tr), _prepare_xy(df_val)
    x_ttr, x_test = _prepare_xy(df_test_tr), _prepare_xy(df_test)

    tw_val_m = CatBoostRegressor(
        loss_function=f"Tweedie:variance_power={tw_cfg['variance_power']}",
        iterations=int(tw_cfg["iter"]),
        learning_rate=0.05,
        depth=int(tw_cfg["depth"]),
        random_seed=42,
        allow_writing_files=False,
        verbose=False,
    )
    tw_val_m.fit(x_vtr, np.clip(df_val_tr["runtime_hr"].to_numpy(), 1.0 / 3600.0, None), cat_features=CAT_FEATURES, verbose=False)
    tw_val_pred = np.clip(tw_val_m.predict(x_val), 1.0 / 3600.0, 240.0)

    tw_test_m = CatBoostRegressor(
        loss_function=f"Tweedie:variance_power={tw_cfg['variance_power']}",
        iterations=int(tw_cfg["iter"]),
        learning_rate=0.05,
        depth=int(tw_cfg["depth"]),
        random_seed=42,
        allow_writing_files=False,
        verbose=False,
    )
    tw_test_m.fit(x_ttr, np.clip(df_test_tr["runtime_hr"].to_numpy(), 1.0 / 3600.0, None), cat_features=CAT_FEATURES, verbose=False)
    tw_test_pred = np.clip(tw_test_m.predict(x_test), 1.0 / 3600.0, 240.0)

    lg_val_m = CatBoostRegressor(
        loss_function="RMSE",
        iterations=int(log_cfg["iter"]),
        learning_rate=0.05,
        depth=int(log_cfg["depth"]),
        l2_leaf_reg=float(log_cfg["l2"]),
        random_seed=42,
        allow_writing_files=False,
        verbose=False,
    )
    lg_val_m.fit(x_vtr, np.log1p(df_val_tr["duration_sec"].to_numpy()), cat_features=CAT_FEATURES, verbose=False)
    lg_val_pred = np.expm1(lg_val_m.predict(x_val)).clip(min=1.0) / 3600.0

    lg_test_m = CatBoostRegressor(
        loss_function="RMSE",
        iterations=int(log_cfg["iter"]),
        learning_rate=0.05,
        depth=int(log_cfg["depth"]),
        l2_leaf_reg=float(log_cfg["l2"]),
        random_seed=42,
        allow_writing_files=False,
        verbose=False,
    )
    lg_test_m.fit(x_ttr, np.log1p(df_test_tr["duration_sec"].to_numpy()), cat_features=CAT_FEATURES, verbose=False)
    lg_test_pred = np.expm1(lg_test_m.predict(x_test)).clip(min=1.0) / 3600.0

    val_out = pd.DataFrame(
        {
            "job_id": df_val["job_id"].values,
            "submit_time": df_val["submit_time"].values,
            "end_sec": df_val["end_sec"].values,
            "gpu_num": df_val["gpu_num"].values,
            "cpu_num": df_val["cpu_num"].values,
            "node_num": df_val["node_num"].values,
            "duration": df_val["duration"].values,
            "true_runtime_hr": df_val["runtime_hr"].values,
            "pred_hist_median_hr": df_val["hist_median_hr"].values,
            "pred_hist_mean_hr": df_val[f"hist_mean_hr_m{m_best}"].values,
            "pred_catboost_log_hr": lg_val_pred,
            "pred_catboost_tweedie_hr": tw_val_pred,
        }
    )
    test_out = pd.DataFrame(
        {
            "job_id": df_test["job_id"].values,
            "submit_time": df_test["submit_time"].values,
            "end_sec": df_test["end_sec"].values,
            "gpu_num": df_test["gpu_num"].values,
            "cpu_num": df_test["cpu_num"].values,
            "node_num": df_test["node_num"].values,
            "duration": df_test["duration"].values,
            "true_runtime_hr": df_test["runtime_hr"].values,
            "pred_hist_median_hr": df_test["hist_median_hr"].values,
            "pred_hist_mean_hr": df_test[f"hist_mean_hr_m{m_best}"].values,
            "pred_catboost_log_hr": lg_test_pred,
            "pred_catboost_tweedie_hr": tw_test_pred,
        }
    )
    val_out.to_csv(RESULTS_DIR / "philly_val_predictions.csv", index=False)
    test_out.to_csv(RESULTS_DIR / "philly_test_predictions.csv", index=False)
    df_val.to_csv(RESULTS_DIR / "philly_val_raw.csv", index=False)
    df_test.to_csv(RESULTS_DIR / "philly_test_raw.csv", index=False)
    return df_val, df_test, val_out, test_out


def step_c1_c2_c3(
    pool: ProcessPoolExecutor,
    h_test_raw: pd.DataFrame,
    h_val_raw: pd.DataFrame,
    h_val_pred: pd.DataFrame,
    h_test_pred: pd.DataFrame,
    p_val_raw: pd.DataFrame,
    p_test_raw: pd.DataFrame,
    p_val_pred: pd.DataFrame,
) -> None:
    h_test_path = str(HELIOS_SPLITS_DIR / "test" / "cluster_log.csv")
    h_val_path = str(HELIOS_SPLITS_DIR / "validation" / "cluster_log.csv")
    sel_proto = json.loads((RESULTS_DIR / "predictor_selection.json").read_text(encoding="utf-8"))
    tw_scale = float(sel_proto["alpha_scales_from_val"]["catboost_tweedie"])

    # Aligned predictions
    h_tw_test = align_predictions_by_id(h_test_raw, h_test_pred, "pred_catboost_tweedie_hr")
    h_hm_test = align_predictions_by_id(h_test_raw, h_test_pred, "pred_hist_mean_hr")
    h_tw_val = align_predictions_by_id(h_val_raw, h_val_pred, "pred_catboost_tweedie_hr")
    p_tw_val = align_predictions_by_id(p_val_raw, p_val_pred, "pred_catboost_tweedie_hr")

    # --- C1: Unified engine & cohort Weighted-Resource Ablation on Helios 64n ---
    print("[C1] Running unified-cohort weighted_resource ablation on Helios 64n...")
    c1_tasks = [
        {"df_tag": "h_test", "df_path": h_test_path, "mode": "hybrid", "policy": "no_wait", "cluster_size": 64, "factor": 0.0, "init_alpha_mult": 0.0, "preempt_cloud_ratio": -1.0, "long_job_thres": -1.0}
    ]
    # Run GPU-only Resource-Wait and Weighted-Resource (GPU + CPU/53) on native_sim AND unified Compute-Wait Tweedie/Oracle on same test cohort
    for pname, wp in [("resource_wait_gpu_only", "linear_capacity"), ("weighted_resource_wait", "weighted_resource")]:
        for r in RESOURCE_GRID:
            c1_tasks.append({"df_tag": "h_test", "df_path": h_test_path, "mode": "native", "wp_name": wp, "policy": pname, "cluster_size": 64, "factor": float(r)})
    for pname, parr, scale in [("catboost_tweedie", h_tw_test, tw_scale), ("oracle_compute", None, 1.0)]:
        wp = "pred_linear_cost" if parr is not None else "linear_cost"
        for a in BASE_ALPHA_GRID:
            c1_tasks.append({"df_tag": "h_test", "df_path": h_test_path, "mode": "native", "wp_name": wp, "policy": pname, "cluster_size": 64, "factor": float(a * scale), "pred_arr": parr})
    # Also grab native no_wait so C1 uses strictly identical native_sim cohort across all 4 policies
    c1_tasks.append({"df_tag": "h_test", "df_path": h_test_path, "mode": "native", "wp_name": "zero", "policy": "native_no_wait", "cluster_size": 64, "factor": 1.0})

    c1_raw = pd.DataFrame(list(pool.map(_worker_sim, c1_tasks)))
    nat_nw = c1_raw[c1_raw["policy"] == "native_no_wait"].iloc[0]
    nat_nw_cost, nat_nw_jct = float(nat_nw["total_cloud_cost"]), float(nat_nw["avg_jct_hr"])
    hyb_nw = c1_raw[c1_raw["policy"] == "no_wait"].iloc[0]
    hyb_nw_cost, hyb_nw_jct = float(hyb_nw["total_cloud_cost"]), float(hyb_nw["avg_jct_hr"])

    c1_native = _attach_rel(c1_raw[~c1_raw["policy"].isin(["no_wait", "native_no_wait"])], nat_nw_cost, nat_nw_jct)
    c1_native.to_csv(RESULTS_DIR / "c1_weighted_resource_ablation_raw.csv", index=False)

    c1_sum = []
    for pol in ("resource_wait_gpu_only", "weighted_resource_wait", "catboost_tweedie", "oracle_compute"):
        sub = c1_native[c1_native["policy"] == pol]
        row = {"policy": pol}
        for t in (1.0, 2.0, 3.0, 5.0, 10.0):
            ev = evaluate_envelope_under_cap(sub, t)
            row[f"pareto_{int(t)}pct"] = ev["pareto_interp_pct"]
            row[f"env_best_{int(t)}pct"] = ev["env_best_sav_pct"]
            row[f"env_best_jct_{int(t)}pct"] = ev["env_best_jct_pct"]
        c1_sum.append(row)
    pd.DataFrame(c1_sum).to_csv(RESULTS_DIR / "c1_weighted_resource_ablation.csv", index=False)

    # --- C2: Strict Val-Cutoff Causality Audit ---
    print("[C2] Auditing strict val cutoff (end < cut_test)...")
    h_cut_test = pd.to_datetime(h_test_raw["submit_time"]).min()
    h_strict_mask = (pd.to_datetime(h_val_raw["end_time"]) < h_cut_test).to_numpy()
    h_w = h_val_raw["gpu_num"].to_numpy(dtype=np.float64) + h_val_raw["cpu_num"].to_numpy(dtype=np.float64) / 53.0
    h_est_tw = h_w * h_tw_val
    h_tau90_all = float(np.percentile(h_est_tw, 90))
    h_tau90_strict = float(np.percentile(h_est_tw[h_strict_mask], 90))

    p_cut_test_dt = pd.to_datetime(p_test_raw["submit_time"]).min()
    p_strict_mask = (pd.to_datetime(p_val_raw["end_time"]) < p_cut_test_dt).to_numpy()
    p_est_tw = p_val_raw["gpu_num"].to_numpy(dtype=np.float64) * p_tw_val
    p_tau90_all = float(np.percentile(p_est_tw, 90))
    p_tau90_strict = float(np.percentile(p_est_tw[p_strict_mask], 90))

    # Compare Helios selective_hybrid_tweedie test under all_val vs strict_val tau90
    strict_tasks = [
        {
            "df_tag": "h_test",
            "df_path": h_test_path,
            "mode": "hybrid",
            "policy": f"sel_tw_{tag}",
            "cluster_size": 64,
            "factor": float(b),
            "init_alpha_mult": 0.25,
            "cost_gate": tau,
            "pred_arr": h_tw_test,
        }
        for tag, tau in [("all_val", h_tau90_all), ("strict_val", h_tau90_strict)]
        for b in STAR_GRID
    ]
    st_df = _attach_rel(pd.DataFrame(list(pool.map(_worker_sim, strict_tasks))), hyb_nw_cost, hyb_nw_jct)
    c2_audit = {
        "helios_val_total": int(len(h_val_raw)),
        "helios_val_excluded_after_cut_test": int(np.sum(~h_strict_mask)),
        "helios_tau90_all_val": h_tau90_all,
        "helios_tau90_strict_val": h_tau90_strict,
        "helios_test_sel_tw_all_2pct": evaluate_envelope_under_cap(st_df[st_df["policy"] == "sel_tw_all_val"], 2.0)["pareto_interp_pct"],
        "helios_test_sel_tw_strict_2pct": evaluate_envelope_under_cap(st_df[st_df["policy"] == "sel_tw_strict_val"], 2.0)["pareto_interp_pct"],
        "helios_test_sel_tw_all_5pct": evaluate_envelope_under_cap(st_df[st_df["policy"] == "sel_tw_all_val"], 5.0)["pareto_interp_pct"],
        "helios_test_sel_tw_strict_5pct": evaluate_envelope_under_cap(st_df[st_df["policy"] == "sel_tw_strict_val"], 5.0)["pareto_interp_pct"],
        "philly_val_total": int(len(p_val_raw)),
        "philly_val_excluded_after_cut_test": int(np.sum(~p_strict_mask)),
        "philly_tau90_all_val": p_tau90_all,
        "philly_tau90_strict_val": p_tau90_strict,
    }
    (RESULTS_DIR / "c2_strict_val_cutoff_audit.json").write_text(json.dumps(c2_audit, indent=2), encoding="utf-8")

    # --- C3: Second-Timeout Accounting Sensitivity on Helios 64n ---
    print("[C3] Running second-timeout accounting sensitivity (False vs True)...")
    g2_proto = json.loads((RESULTS_DIR / "gap2_deep_protocol.json").read_text(encoding="utf-8"))
    tau_hist = float(g2_proto["best_selective_cfg"]["hist"]["cost_gate_tau"])
    tau_tw = float(g2_proto["best_selective_cfg"]["tweedie"]["cost_gate_tau"])
    ovh_modes = [("ideal_0m", 0.0, 0.0), ("moderate_2m_1m", 2.0, 1.0), ("heavy_5m_2m", 5.0, 2.0)]
    pol_cfgs = [
        ("star_wait", None, 0.0, 0.0),
        ("selective_hybrid_tweedie", h_tw_test, 0.25, tau_tw),
        ("selective_hybrid_hist", h_hm_test, 0.50, tau_hist),
    ]
    c3_tasks = [
        {
            "df_tag": "h_test",
            "df_path": h_test_path,
            "mode": "hybrid",
            "policy": pname,
            "cluster_size": 64,
            "factor": float(b),
            "init_alpha_mult": ir,
            "cost_gate": gate,
            "ovh_base_min": ob,
            "ovh_gpu_min": og,
            "include_first_seg": inc_first,
            "pred_arr": parr,
            "meta": {"ovh_regime": ovh_name, "include_first_seg": inc_first},
        }
        for ovh_name, ob, og in ovh_modes
        for inc_first in (False, True)
        for pname, parr, ir, gate in pol_cfgs
        for b in STAR_GRID
    ]
    c3_df = _attach_rel(pd.DataFrame(list(pool.map(_worker_sim, c3_tasks))), hyb_nw_cost, hyb_nw_jct)
    c3_df.to_csv(RESULTS_DIR / "c3_retimeout_accounting_raw.csv", index=False)

    c3_rows = []
    for ovh_name, _, _ in ovh_modes:
        for inc_first in (False, True):
            for pname, _, _, _ in pol_cfgs:
                sub = c3_df[(c3_df["ovh_regime"] == ovh_name) & (c3_df["include_first_seg"] == inc_first) & (c3_df["policy"] == pname)]
                ev2 = evaluate_envelope_under_cap(sub, 2.0)
                ev5 = evaluate_envelope_under_cap(sub, 5.0)
                c3_rows.append(
                    {
                        "ovh_regime": ovh_name,
                        "include_first_seg": inc_first,
                        "policy": pname,
                        "pareto_2pct": ev2["pareto_interp_pct"],
                        "env_best_2pct": ev2["env_best_sav_pct"],
                        "pareto_5pct": ev5["pareto_interp_pct"],
                        "env_best_5pct": ev5["env_best_sav_pct"],
                        "mean_preemptions": float(sub["preempted_jobs"].mean()),
                        "mean_retimeouts": float(sub["retimeout_cloud_jobs"].mean()),
                    }
                )
    pd.DataFrame(c3_rows).to_csv(RESULTS_DIR / "c3_retimeout_accounting_summary.csv", index=False)


def step_c4_cross_trace_5seed(
    pool: ProcessPoolExecutor,
    h_test_raw: pd.DataFrame,
    h_test_pred: pd.DataFrame,
    p_test_raw: pd.DataFrame,
    p_test_pred: pd.DataFrame,
) -> None:
    print("[C4] Running unified 5-seed Non-Preemptible + GPU-Scaled Philly + 5-seed Gaussian (include_first_seg=True)...")
    h_test_path = str(HELIOS_SPLITS_DIR / "test" / "cluster_log.csv")
    p_test_path = str(RESULTS_DIR / "philly_test_raw.csv")

    # Unified symmetric_warmup no_wait on run_hybrid_star_sim
    nw_tasks = [
        {"df_tag": "h_test", "df_path": h_test_path, "mode": "hybrid", "policy": "no_wait", "cluster_size": 64, "factor": 0.0, "init_alpha_mult": 0.0, "preempt_cloud_ratio": -1.0, "long_job_thres": -1.0, "meta": {"trace": "helios"}},
        {"df_tag": "p_test", "df_path": p_test_path, "mode": "hybrid", "policy": "no_wait", "cluster_size": 36, "factor": 0.0, "init_alpha_mult": 0.0, "preempt_cloud_ratio": -1.0, "long_job_thres": -1.0, "meta": {"trace": "philly"}},
    ]
    nw_map = {r["trace"]: (r["total_cloud_cost"], r["avg_jct_hr"]) for r in pool.map(_worker_sim, nw_tasks)}

    g2_proto = json.loads((RESULTS_DIR / "gap2_deep_protocol.json").read_text(encoding="utf-8"))
    ph_proto = json.loads((RESULTS_DIR / "philly_protocol.json").read_text(encoding="utf-8"))
    sel_proto = json.loads((RESULTS_DIR / "predictor_selection.json").read_text(encoding="utf-8"))

    trace_cfg = {
        "helios": {
            "df_tag": "h_test",
            "df_path": h_test_path,
            "csize": 64,
            "n_jobs": len(h_test_raw),
            "tw_pred": align_predictions_by_id(h_test_raw, h_test_pred, "pred_catboost_tweedie_hr"),
            "hm_pred": align_predictions_by_id(h_test_raw, h_test_pred, "pred_hist_mean_hr"),
            "true_hr": h_test_raw["duration"].to_numpy(dtype=np.float64) / 3600.0,
            "tw_ir": float(g2_proto["best_selective_cfg"]["tweedie"]["init_ratio"]),
            "tw_gate": float(g2_proto["best_selective_cfg"]["tweedie"]["cost_gate_tau"]),
            "hm_ir": float(g2_proto["best_selective_cfg"]["hist"]["init_ratio"]),
            "hm_gate": float(g2_proto["best_selective_cfg"]["hist"]["cost_gate_tau"]),
            "tw_scale": float(sel_proto["alpha_scales_from_val"]["catboost_tweedie"]),
        },
        "philly": {
            "df_tag": "p_test",
            "df_path": p_test_path,
            "csize": 36,
            "n_jobs": len(p_test_raw),
            "tw_pred": align_predictions_by_id(p_test_raw, p_test_pred, "pred_catboost_tweedie_hr"),
            "hm_pred": align_predictions_by_id(p_test_raw, p_test_pred, "pred_hist_mean_hr"),
            "true_hr": p_test_raw["runtime_hr"].to_numpy(dtype=np.float64),
            "tw_ir": float(ph_proto["best_selective_cfg"]["catboost_tweedie"]["init_ratio"]),
            "tw_gate": float(ph_proto["best_selective_cfg"]["catboost_tweedie"]["tau"]),
            "hm_ir": float(ph_proto["best_selective_cfg"]["hist_mean"]["init_ratio"]),
            "hm_gate": float(ph_proto["best_selective_cfg"]["hist_mean"]["tau"]),
            "tw_scale": 1.0,
        },
    }

    # Part C4a: 5-seed Non-Preemptible across Helios 64n & Philly 36n (all via run_hybrid_star_sim, include_first_seg=True)
    np_tasks = []
    for tname, cfg in trace_cfg.items():
        for frac in NONPREEMPT_FRACS:
            seeds = [42] if frac in (0.0, 1.0) else SEEDS_5
            for seed in seeds:
                rng = np.random.default_rng(seed + int(round(frac * 1000)))
                mask = (rng.random(cfg["n_jobs"]) < frac) if frac not in (0.0, 1.0) else (np.ones(cfg["n_jobs"], dtype=bool) if frac == 1.0 else np.zeros(cfg["n_jobs"], dtype=bool))
                for pname, parr, ir, gate in [
                    ("star_wait", None, 0.0, 0.0),
                    ("selective_hybrid_tweedie", cfg["tw_pred"], cfg["tw_ir"], cfg["tw_gate"]),
                    ("selective_hybrid_hist", cfg["hm_pred"], cfg["hm_ir"], cfg["hm_gate"]),
                ]:
                    for b in STAR_GRID:
                        np_tasks.append(
                            {
                                "df_tag": cfg["df_tag"],
                                "df_path": cfg["df_path"],
                                "mode": "hybrid",
                                "policy": pname,
                                "cluster_size": cfg["csize"],
                                "factor": float(b),
                                "init_alpha_mult": ir,
                                "cost_gate": gate,
                                "non_preemptible_mask": mask,
                                "include_first_seg": True,
                                "pred_arr": parr,
                                "meta": {"trace": tname, "nonpreempt_frac": frac, "seed": seed},
                            }
                        )
    np_full = pd.DataFrame(list(pool.map(_worker_sim, np_tasks)))
    for tname, (c0, j0) in nw_map.items():
        m = np_full["trace"] == tname
        np_full.loc[m, "cost_savings_pct"] = 100.0 * (c0 - np_full.loc[m, "total_cloud_cost"]) / c0
        np_full.loc[m, "jct_increase_pct"] = 100.0 * (np_full.loc[m, "avg_jct_hr"] - j0) / j0
    np_full.to_csv(RESULTS_DIR / "c4_nonpreempt_full_sweeps.csv", index=False)

    np_sum_rows = []
    for tname in ("helios", "philly"):
        for frac in NONPREEMPT_FRACS:
            seeds = [42] if frac in (0.0, 1.0) else SEEDS_5
            for pname in ("star_wait", "selective_hybrid_tweedie", "selective_hybrid_hist"):
                p2, p5, e2, e5 = [], [], [], []
                for sd in seeds:
                    sub = np_full[(np_full["trace"] == tname) & (np_full["nonpreempt_frac"] == frac) & (np_full["seed"] == sd) & (np_full["policy"] == pname)]
                    ev2 = evaluate_envelope_under_cap(sub, 2.0)
                    ev5 = evaluate_envelope_under_cap(sub, 5.0)
                    p2.append(ev2["pareto_interp_pct"])
                    p5.append(ev5["pareto_interp_pct"])
                    e2.append(ev2["env_best_sav_pct"])
                    e5.append(ev5["env_best_sav_pct"])
                p2_valid = [x for x in p2 if not np.isnan(x)]
                p5_valid = [x for x in p5 if not np.isnan(x)]
                np_sum_rows.append(
                    {
                        "trace": tname,
                        "nonpreempt_frac": frac,
                        "policy": pname,
                        "n_seeds": len(seeds),
                        "n_valid_pareto_2": len(p2_valid),
                        "pareto_2_mean": float(np.mean(p2_valid)) if p2_valid else float("nan"),
                        "pareto_2_sd": float(np.std(p2_valid, ddof=1)) if len(p2_valid) > 1 else float("nan"),
                        "env_best_2_mean": float(np.mean(e2)),
                        "env_best_2_sd": float(np.std(e2, ddof=1)) if len(e2) > 1 else 0.0,
                        "n_valid_pareto_5": len(p5_valid),
                        "pareto_5_mean": float(np.mean(p5_valid)) if p5_valid else float("nan"),
                        "pareto_5_sd": float(np.std(p5_valid, ddof=1)) if len(p5_valid) > 1 else float("nan"),
                        "env_best_5_mean": float(np.mean(e5)),
                        "env_best_5_sd": float(np.std(e5, ddof=1)) if len(e5) > 1 else 0.0,
                    }
                )
    pd.DataFrame(np_sum_rows).to_csv(RESULTS_DIR / "c4_nonpreempt_5seed_summary.csv", index=False)

    # Part C4b: Unified GPU-Scaled Overhead on Philly 36n & Helios 64n scaled-alpha Tweedie (on same hybrid loop!)
    ovh_tasks = []
    ovh_regimes = [("ideal_0m", 0.0, 0.0), ("moderate_2m_1m", 2.0, 1.0), ("heavy_5m_2m", 5.0, 2.0)]
    for tname, cfg in trace_cfg.items():
        for a in BASE_ALPHA_GRID:
            ovh_tasks.append(
                {
                    "df_tag": cfg["df_tag"],
                    "df_path": cfg["df_path"],
                    "mode": "hybrid",
                    "policy": "catboost_tweedie",
                    "cluster_size": cfg["csize"],
                    "factor": float(a * cfg["tw_scale"]),
                    "init_alpha_mult": 1.0,
                    "preempt_cloud_ratio": -1.0,
                    "long_job_thres": -1.0,
                    "cost_gate": 0.0,
                    "pred_arr": cfg["tw_pred"],
                    "meta": {"trace": tname, "ovh_regime": "all_preemption_free"},
                }
            )
        for ovh_name, ob, og in ovh_regimes:
            if tname == "helios" and ovh_name == "ideal_0m":
                pass  # run all 3 for full unified comparison with include_first_seg=True
            for pname, parr, ir, gate in [
                ("star_wait", None, 0.0, 0.0),
                ("selective_hybrid_tweedie", cfg["tw_pred"], cfg["tw_ir"], cfg["tw_gate"]),
                ("selective_hybrid_hist", cfg["hm_pred"], cfg["hm_ir"], cfg["hm_gate"]),
            ]:
                for b in STAR_GRID:
                    ovh_tasks.append(
                        {
                            "df_tag": cfg["df_tag"],
                            "df_path": cfg["df_path"],
                            "mode": "hybrid",
                            "policy": pname,
                            "cluster_size": cfg["csize"],
                            "factor": float(b),
                            "init_alpha_mult": ir,
                            "cost_gate": gate,
                            "ovh_base_min": ob,
                            "ovh_gpu_min": og,
                            "include_first_seg": True,
                            "pred_arr": parr,
                            "meta": {"trace": tname, "ovh_regime": ovh_name},
                        }
                    )
    ovh_full = pd.DataFrame(list(pool.map(_worker_sim, ovh_tasks)))
    for tname, (c0, j0) in nw_map.items():
        m = ovh_full["trace"] == tname
        ovh_full.loc[m, "cost_savings_pct"] = 100.0 * (c0 - ovh_full.loc[m, "total_cloud_cost"]) / c0
        ovh_full.loc[m, "jct_increase_pct"] = 100.0 * (ovh_full.loc[m, "avg_jct_hr"] - j0) / j0
    ovh_full.to_csv(RESULTS_DIR / "c4_gpu_overhead_cross_trace_full.csv", index=False)

    ovh_sum = []
    for (tname, ovh_name, pname), sub in ovh_full.groupby(["trace", "ovh_regime", "policy"], as_index=False):
        ev2 = evaluate_envelope_under_cap(sub, 2.0)
        ev5 = evaluate_envelope_under_cap(sub, 5.0)
        ovh_sum.append(
            {
                "trace": tname,
                "ovh_regime": ovh_name,
                "policy": pname,
                "pareto_2pct": ev2["pareto_interp_pct"],
                "env_best_2pct": ev2["env_best_sav_pct"],
                "pareto_5pct": ev5["pareto_interp_pct"],
                "env_best_5pct": ev5["env_best_sav_pct"],
            }
        )
    pd.DataFrame(ovh_sum).to_csv(RESULTS_DIR / "c4_gpu_overhead_cross_trace_summary.csv", index=False)

    # Part C4c: 5-Seed Gaussian oracle perturbation sensitivity on Helios 64n & Philly 36n
    g_tasks = []
    for tname, cfg in trace_cfg.items():
        for err in (0.5, 1.0):
            for seed in SEEDS_5:
                rng = np.random.default_rng(seed + int(err * 100) + (0 if tname == "helios" else 1000))
                noisy = np.maximum(1.0 / 3600.0, cfg["true_hr"] + rng.normal(0.0, err * cfg["true_hr"]))
                for a in BASE_ALPHA_GRID:
                    g_tasks.append(
                        {
                            "df_tag": cfg["df_tag"],
                            "df_path": cfg["df_path"],
                            "mode": "hybrid",
                            "policy": f"gaussian_e{int(err*100)}",
                            "cluster_size": cfg["csize"],
                            "factor": float(a),
                            "init_alpha_mult": 1.0,
                            "preempt_cloud_ratio": -1.0,
                            "long_job_thres": -1.0,
                            "cost_gate": 0.0,
                            "pred_arr": noisy,
                            "meta": {"trace": tname, "seed": seed},
                        }
                    )
    g_full = pd.DataFrame(list(pool.map(_worker_sim, g_tasks)))
    for tname, (c0, j0) in nw_map.items():
        m = g_full["trace"] == tname
        g_full.loc[m, "cost_savings_pct"] = 100.0 * (c0 - g_full.loc[m, "total_cloud_cost"]) / c0
        g_full.loc[m, "jct_increase_pct"] = 100.0 * (g_full.loc[m, "avg_jct_hr"] - j0) / j0
    g_full.to_csv(RESULTS_DIR / "c4_gaussian_5seed_full.csv", index=False)

    g_sum = []
    for tname in ("helios", "philly"):
        for pname in ("gaussian_e50", "gaussian_e100"):
            p2, p5, e2, e5 = [], [], [], []
            for sd in SEEDS_5:
                sub = g_full[(g_full["trace"] == tname) & (g_full["policy"] == pname) & (g_full["seed"] == sd)]
                ev2 = evaluate_envelope_under_cap(sub, 2.0)
                ev5 = evaluate_envelope_under_cap(sub, 5.0)
                p2.append(ev2["pareto_interp_pct"])
                p5.append(ev5["pareto_interp_pct"])
                e2.append(ev2["env_best_sav_pct"])
                e5.append(ev5["env_best_sav_pct"])
            g_sum.append(
                {
                    "trace": tname,
                    "policy": pname,
                    "pareto_2_mean": float(np.mean(p2)),
                    "pareto_2_sd": float(np.std(p2, ddof=1)),
                    "env_best_2_mean": float(np.mean(e2)),
                    "pareto_5_mean": float(np.mean(p5)),
                    "pareto_5_sd": float(np.std(p5, ddof=1)),
                    "env_best_5_mean": float(np.mean(e5)),
                    "env_best_5_sd": float(np.std(e5, ddof=1)),
                }
            )
    pd.DataFrame(g_sum).to_csv(RESULTS_DIR / "c4_gaussian_5seed_summary.csv", index=False)


def step_c5_raw_failed_traces(pool: ProcessPoolExecutor) -> None:
    print("[C5] Evaluating Raw Failure-Inclusive Workload Robustness (strict pre-test sizing & cutoff)...")
    metric_rows = []
    all_pareto = []
    sum_rows = []
    audits = []

    for tname in ("helios_raw", "philly_raw"):
        df_raw, audit = _load_raw_with_failures(tname)
        audits.append(audit)
        df_feat = extract_causal_features(df_raw)
        cut_val = df_feat.loc[df_feat["split"] == "validation", "submit_dt"].min()
        cut_test = df_feat.loc[df_feat["split"] == "test", "submit_dt"].min()
        vtr_m, ttr_m = get_split_training_masks(df_feat, cut_val, cut_test)

        df_vtr, df_val = df_feat.loc[vtr_m].copy(), df_feat.loc[df_feat["split"] == "validation"].copy()
        df_ttr, df_test = df_feat.loc[ttr_m].copy(), df_feat.loc[df_feat["split"] == "test"].copy()

        # STRICT PRE-TEST CLUSTER SIZING using VALIDATION offered GPU-hours (completed <= cut_test)!
        val_done_m = (df_val["end_dt"] < cut_test).to_numpy()
        df_val_strict = df_val.loc[val_done_m].copy()
        val_span_hr = float((df_val_strict["submit_sec"].max() - df_val_strict["submit_sec"].min()) / 3600.0)
        val_gpu_hr = float((df_val_strict["gpu_num"] * df_val_strict["runtime_hr"]).sum())
        csize = int(max(16, round(val_gpu_hr / (0.91 * 8.0 * val_span_hr))))
        val_load_s = val_gpu_hr / (csize * 8.0 * val_span_hr)

        test_span_hr = float((df_test["submit_sec"].max() - df_test["submit_sec"].min()) / 3600.0)
        test_load_s = float((df_test["gpu_num"] * df_test["runtime_hr"]).sum()) / (csize * 8.0 * test_span_hr)
        print(f"[C5-{tname}] pre-test cluster_size={csize} (val load s={val_load_s:.3f}, realized test load s={test_load_s:.3f})")

        # Validation tuning ONLY on val jobs completed BEFORE cut_test
        best_m = 10
        best_sp = -1.0
        for m in SHRINKAGE_MS:
            met = compute_prediction_metrics(df_val_strict, df_val_strict[f"hist_mean_hr_m{m}"].to_numpy(), "validation_strict", f"hm_{m}")
            if met["spearman_cost"] > best_sp:
                best_sp = met["spearman_cost"]
                best_m = m
        hm_val_all = df_val[f"hist_mean_hr_m{best_m}"].to_numpy(dtype=np.float64)
        hm_val_strict = df_val_strict[f"hist_mean_hr_m{best_m}"].to_numpy(dtype=np.float64)
        hm_test = df_test[f"hist_mean_hr_m{best_m}"].to_numpy(dtype=np.float64)

        vp = 1.5 if tname == "helios_raw" else 1.7
        cb = CatBoostRegressor(
            loss_function=f"Tweedie:variance_power={vp}",
            iterations=800,
            learning_rate=0.05,
            depth=6,
            random_seed=42,
            allow_writing_files=False,
            verbose=False,
        )
        cb.fit(
            _prepare_xy(df_vtr),
            np.clip(df_vtr["runtime_hr"].to_numpy(), 1.0 / 3600.0, None),
            cat_features=CAT_FEATURES,
            eval_set=(_prepare_xy(df_val_strict), np.clip(df_val_strict["runtime_hr"].to_numpy(), 1.0 / 3600.0, None)),
            early_stopping_rounds=60,
            verbose=False,
        )
        best_it = max(50, int(cb.get_best_iteration()) + 1)
        tw_val_all = np.clip(cb.predict(_prepare_xy(df_val)), 1.0 / 3600.0, 240.0)
        tw_val_strict = np.clip(cb.predict(_prepare_xy(df_val_strict)), 1.0 / 3600.0, 240.0)

        cb_fin = CatBoostRegressor(
            loss_function=f"Tweedie:variance_power={vp}",
            iterations=best_it,
            learning_rate=0.05,
            depth=6,
            random_seed=42,
            allow_writing_files=False,
            verbose=False,
        )
        cb_fin.fit(_prepare_xy(df_ttr), np.clip(df_ttr["runtime_hr"].to_numpy(), 1.0 / 3600.0, None), cat_features=CAT_FEATURES, verbose=False)
        tw_test = np.clip(cb_fin.predict(_prepare_xy(df_test)), 1.0 / 3600.0, 240.0)

        for pname, parr in [("hist_mean", hm_test), ("catboost_tweedie", tw_test)]:
            m_row = compute_prediction_metrics(df_test, parr, "test", pname)
            m_row["trace"] = tname
            m_row["cluster_size"] = csize
            m_row["val_load_s"] = val_load_s
            m_row["test_load_s"] = test_load_s
            m_row["non_completed_frac_test"] = float((df_test["state"] != ("COMPLETED" if tname == "helios_raw" else "Pass")).mean())
            metric_rows.append(m_row)

        raw_val_csv = RESULTS_DIR / f"c5_{tname}_val.csv"
        raw_test_csv = RESULTS_DIR / f"c5_{tname}_test.csv"
        df_val.to_csv(raw_val_csv, index=False)
        df_test.to_csv(raw_test_csv, index=False)

        w_val_strict = df_val_strict["resource_weight"].to_numpy(dtype=np.float64)
        tau_tw = float(np.percentile(w_val_strict * tw_val_strict, 90))
        tau_hm = float(np.percentile(w_val_strict * hm_val_strict, 90))
        tw_scale = max(1.0, float(df_val_strict["true_cost"].sum() / max((w_val_strict * tw_val_strict).sum(), 1e-9)))

        # Build both validation (for val-frozen factor freezing) and test sweeps on unified hybrid loop
        c5_tasks = []
        for sp_tag, sp_path, tw_arr, hm_arr in [
            ("val", str(raw_val_csv), tw_val_all, hm_val_all),
            ("test", str(raw_test_csv), tw_test, hm_test),
        ]:
            df_tag = f"{tname}_{sp_tag}"
            c5_tasks.append({"df_tag": df_tag, "df_path": sp_path, "mode": "hybrid", "policy": "no_wait", "cluster_size": csize, "factor": 0.0, "init_alpha_mult": 0.0, "preempt_cloud_ratio": -1.0, "long_job_thres": -1.0, "meta": {"trace": tname, "split": sp_tag}})
            for a in C5_ALPHA_GRID:
                c5_tasks.append({"df_tag": df_tag, "df_path": sp_path, "mode": "hybrid", "policy": "oracle_compute", "cluster_size": csize, "factor": float(a), "init_alpha_mult": 1.0, "preempt_cloud_ratio": -1.0, "long_job_thres": -1.0, "cost_gate": 0.0, "pred_arr": None, "meta": {"trace": tname, "split": sp_tag}})
                c5_tasks.append({"df_tag": df_tag, "df_path": sp_path, "mode": "hybrid", "policy": "catboost_tweedie", "cluster_size": csize, "factor": float(a * tw_scale), "init_alpha_mult": 1.0, "preempt_cloud_ratio": -1.0, "long_job_thres": -1.0, "cost_gate": 0.0, "pred_arr": tw_arr, "meta": {"trace": tname, "split": sp_tag}})
            for r in C5_RES_GRID:
                c5_tasks.append({"df_tag": df_tag, "df_path": sp_path, "mode": "hybrid", "policy": "resource_wait", "cluster_size": csize, "factor": float(r), "init_alpha_mult": 1.0, "preempt_cloud_ratio": -1.0, "long_job_thres": -1.0, "cost_gate": 0.0, "pred_arr": np.ones(len(tw_arr), dtype=np.float64), "meta": {"trace": tname, "split": sp_tag}})
            for b in C5_STAR_GRID:
                c5_tasks.append({"df_tag": df_tag, "df_path": sp_path, "mode": "hybrid", "policy": "star_wait", "cluster_size": csize, "factor": float(b), "init_alpha_mult": 0.0, "cost_gate": 0.0, "include_first_seg": True, "pred_arr": None, "meta": {"trace": tname, "split": sp_tag}})
                c5_tasks.append({"df_tag": df_tag, "df_path": sp_path, "mode": "hybrid", "policy": "selective_hybrid_tweedie", "cluster_size": csize, "factor": float(b), "init_alpha_mult": 0.25, "cost_gate": tau_tw, "include_first_seg": True, "pred_arr": tw_arr, "meta": {"trace": tname, "split": sp_tag}})
                c5_tasks.append({"df_tag": df_tag, "df_path": sp_path, "mode": "hybrid", "policy": "selective_hybrid_hist", "cluster_size": csize, "factor": float(b), "init_alpha_mult": 0.50, "cost_gate": tau_hm, "include_first_seg": True, "pred_arr": hm_arr, "meta": {"trace": tname, "split": sp_tag}})

        df_p = pd.DataFrame(list(pool.map(_worker_sim, c5_tasks)))
        for sp_tag in ("val", "test"):
            m_sp = df_p["split"] == sp_tag
            nw = df_p[m_sp & (df_p["policy"] == "no_wait")].iloc[0]
            df_p.loc[m_sp, "cost_savings_pct"] = 100.0 * (nw["total_cloud_cost"] - df_p.loc[m_sp, "total_cloud_cost"]) / nw["total_cloud_cost"]
            df_p.loc[m_sp, "jct_increase_pct"] = 100.0 * (df_p.loc[m_sp, "avg_jct_hr"] - nw["avg_jct_hr"]) / nw["avg_jct_hr"]
        all_pareto.append(df_p)

        df_v_sub = df_p[df_p["split"] == "val"]
        df_t_sub = df_p[df_p["split"] == "test"]
        for pname in ("oracle_compute", "star_wait", "catboost_tweedie", "selective_hybrid_tweedie", "selective_hybrid_hist", "resource_wait"):
            sv = df_v_sub[df_v_sub["policy"] == pname]
            st = df_t_sub[df_t_sub["policy"] == pname]
            ev2 = evaluate_envelope_under_cap(st, 2.0)
            ev5 = evaluate_envelope_under_cap(st, 5.0)
            vf2 = evaluate_val_frozen_policy(sv, st, 2.0)
            vf5 = evaluate_val_frozen_policy(sv, st, 5.0)
            sum_rows.append(
                {
                    "trace": tname,
                    "cluster_size": csize,
                    "val_load_s": val_load_s,
                    "test_load_s": test_load_s,
                    "policy": pname,
                    "pareto_2pct": ev2["pareto_interp_pct"],
                    "valfrozen_sav_2pct": vf2["test_valfrozen_sav_pct"],
                    "valfrozen_jct_2pct": vf2["test_valfrozen_jct_pct"],
                    "pareto_5pct": ev5["pareto_interp_pct"],
                    "valfrozen_sav_5pct": vf5["test_valfrozen_sav_pct"],
                    "valfrozen_jct_5pct": vf5["test_valfrozen_jct_pct"],
                }
            )

    pd.DataFrame(metric_rows).to_csv(RESULTS_DIR / "c5_raw_failed_trace_metrics.csv", index=False)
    pd.concat(all_pareto, ignore_index=True).to_csv(RESULTS_DIR / "c5_raw_failed_pareto_raw.csv", index=False)
    pd.DataFrame(sum_rows).to_csv(RESULTS_DIR / "c5_raw_failed_summary.csv", index=False)
    (RESULTS_DIR / "c5_raw_trace_audits.json").write_text(json.dumps(audits, indent=2), encoding="utf-8")


def rebuild_c4_nonpreempt_summary_from_csv() -> None:
    """Recompute c4_nonpreempt_5seed_summary.csv cleanly from full sweeps including policy column."""
    np_full = pd.read_csv(RESULTS_DIR / "c4_nonpreempt_full_sweeps.csv")
    np_sum_rows = []
    for tname in ("helios", "philly"):
        for frac in NONPREEMPT_FRACS:
            seeds = [42] if frac in (0.0, 1.0) else SEEDS_5
            for pname in ("star_wait", "selective_hybrid_tweedie", "selective_hybrid_hist"):
                p2, p5, e2, e5 = [], [], [], []
                for sd in seeds:
                    sub = np_full[(np_full["trace"] == tname) & (np_full["nonpreempt_frac"] == frac) & (np_full["seed"] == sd) & (np_full["policy"] == pname)]
                    ev2 = evaluate_envelope_under_cap(sub, 2.0)
                    ev5 = evaluate_envelope_under_cap(sub, 5.0)
                    p2.append(ev2["pareto_interp_pct"])
                    p5.append(ev5["pareto_interp_pct"])
                    e2.append(ev2["env_best_sav_pct"])
                    e5.append(ev5["env_best_sav_pct"])
                p2_valid = [x for x in p2 if not np.isnan(x)]
                p5_valid = [x for x in p5 if not np.isnan(x)]
                np_sum_rows.append(
                    {
                        "trace": tname,
                        "nonpreempt_frac": frac,
                        "policy": pname,
                        "n_seeds": len(seeds),
                        "n_valid_pareto_2": len(p2_valid),
                        "pareto_2_mean": float(np.mean(p2_valid)) if p2_valid else float("nan"),
                        "pareto_2_sd": float(np.std(p2_valid, ddof=1)) if len(p2_valid) > 1 else float("nan"),
                        "env_best_2_mean": float(np.mean(e2)),
                        "env_best_2_sd": float(np.std(e2, ddof=1)) if len(e2) > 1 else 0.0,
                        "n_valid_pareto_5": len(p5_valid),
                        "pareto_5_mean": float(np.mean(p5_valid)) if p5_valid else float("nan"),
                        "pareto_5_sd": float(np.std(p5_valid, ddof=1)) if len(p5_valid) > 1 else float("nan"),
                        "env_best_5_mean": float(np.mean(e5)),
                        "env_best_5_sd": float(np.std(e5, ddof=1)) if len(e5) > 1 else 0.0,
                    }
                )
    pd.DataFrame(np_sum_rows).to_csv(RESULTS_DIR / "c4_nonpreempt_5seed_summary.csv", index=False)
    print("[C4] Rebuilt c4_nonpreempt_5seed_summary.csv with policy column.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--resume-c5", action="store_true", help="Skip C0-C4 sims, rebuild C4 summary from CSV, and run C5.")
    args = parser.parse_args()

    t_start = time.perf_counter()
    if args.resume_c5:
        rebuild_c4_nonpreempt_summary_from_csv()
        with ProcessPoolExecutor(max_workers=MAX_WORKERS) as pool:
            step_c5_raw_failed_traces(pool)
    else:
        h_val_raw = pd.read_csv(HELIOS_SPLITS_DIR / "validation" / "cluster_log.csv")
        h_test_raw = pd.read_csv(HELIOS_SPLITS_DIR / "test" / "cluster_log.csv")
        h_val_pred = pd.read_csv(RESULTS_DIR / "val_predictions.csv")
        h_test_pred = pd.read_csv(RESULTS_DIR / "test_predictions.csv")

        p_val_raw, p_test_raw, p_val_pred, p_test_pred = step_c0_cache_philly()

        with ProcessPoolExecutor(max_workers=MAX_WORKERS) as pool:
            step_c1_c2_c3(pool, h_test_raw, h_val_raw, h_val_pred, h_test_pred, p_val_raw, p_test_raw, p_val_pred)
            step_c4_cross_trace_5seed(pool, h_test_raw, h_test_pred, p_test_raw, p_test_pred)
            step_c5_raw_failed_traces(pool)

    elapsed = time.perf_counter() - t_start
    proto = {
        "elapsed_sec": elapsed,
        "resumed_c5_only": bool(args.resume_c5),
        "max_workers": MAX_WORKERS,
        "seeds_5": SEEDS_5,
        "c5_alpha_grid": C5_ALPHA_GRID,
        "c5_res_grid": C5_RES_GRID,
        "c5_star_grid": C5_STAR_GRID,
    }
    (RESULTS_DIR / "c_rigor_protocol.json").write_text(json.dumps(proto, indent=2), encoding="utf-8")
    print(f"[Module C DONE] Elapsed {elapsed:.1f}s")


if __name__ == "__main__":
    main()
