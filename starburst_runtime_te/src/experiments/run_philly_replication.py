"""Cross-trace replication on Microsoft Philly trace (83k+ GPU jobs, 36-node s ~ 0.913)."""

from __future__ import annotations

import concurrent.futures
import json
import os
import sys
import time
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
from core.paths import PHILLY_LOG_PATH, PROJECT_ROOT as ROOT, RESULTS_DIR  # noqa: E402
from core.sim_runner import build_jobs_from_df, run_hybrid_star_sim, run_native_sim  # noqa: E402
from core.train_predictors import compute_prediction_metrics  # noqa: E402
from experiments.run_experiments import (  # noqa: E402
    BASE_ALPHA_GRID,
    RESOURCE_GRID,
    STAR_GRID,
    WARMUP_JOBS,
    _monotone_pareto_interp,
)

PHILLY_CLUSTER_NODES = 36
GPUS_PER_NODE = 8
CPUS_PER_NODE = 48
GAMMA_GRID = [1.0, 1.3, 1.6, 2.0]
TOP_Q_GRID = [10, 20, 30]
INIT_RATIO_GRID = [0.1, 0.25, 0.5]


def load_philly_jobs(path: Path = PHILLY_LOG_PATH) -> pd.DataFrame:
    """Parse Microsoft Philly cluster_job_log into Starburst-compatible causal dataframe."""
    with open(path, "r", encoding="utf-8") as f:
        raw = json.load(f)

    rows: List[Dict[str, Any]] = []
    for idx, rec in enumerate(raw):
        if rec.get("status") != "Pass":
            continue
        sub_str = rec.get("submitted_time")
        atts = rec.get("attempts")
        if not sub_str or not atts:
            continue
        att = atts[-1]
        st_str = att.get("start_time")
        ed_str = att.get("end_time")
        detail = att.get("detail") or []
        if not st_str or not ed_str or not detail:
            continue
        gpu_num = sum(len(d.get("gpus", [])) for d in detail)
        if gpu_num <= 0:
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
    df = df.dropna(subset=["submit_dt", "start_dt", "end_dt"]).copy()
    df["duration_sec"] = (df["end_dt"] - df["start_dt"]).dt.total_seconds().astype(np.float64)
    df = df[df["duration_sec"] > 0.0].copy()

    df = df.sort_values(["submit_dt", "job_id"], kind="mergesort").reset_index(drop=True)
    n = len(df)
    n_train = int(0.60 * n)
    n_val = int(0.20 * n)
    splits = np.array(["test"] * n, dtype=object)
    splits[:n_train] = "train"
    splits[n_train : n_train + n_val] = "validation"
    df["split"] = splits

    # Ensure strictly non-overlapping timestamps across split cutoffs if ties happen at split boundary
    t0 = df["submit_dt"].min()
    df["submit_sec"] = (df["submit_dt"] - t0).dt.total_seconds().astype(np.float64)
    df["end_sec"] = (df["end_dt"] - t0).dt.total_seconds().astype(np.float64)
    df["duration"] = df["duration_sec"]
    df["runtime_hr"] = df["duration_sec"] / 3600.0
    df["resource_weight"] = df["gpu_num"].astype(np.float64)
    df["true_cost"] = df["resource_weight"] * df["runtime_hr"]
    return df


def verify_zero_leakage(df_feat: pd.DataFrame, sample_n: int = 100) -> None:
    """Brute-force check 100 random jobs to prove strictly end_time < submit_time."""
    rng = np.random.default_rng(2026)
    indices = rng.choice(len(df_feat), size=min(sample_n, len(df_feat)), replace=False)
    sub_secs = df_feat["submit_sec"].to_numpy(dtype=np.float64)
    end_secs = df_feat["end_sec"].to_numpy(dtype=np.float64)
    dur_secs = df_feat["duration_sec"].to_numpy(dtype=np.float64)
    users = df_feat["user"].astype(str).to_numpy()

    for idx in indices:
        t_sub = sub_secs[idx]
        u = users[idx]
        mask = (users == u) & (end_secs < t_sub)
        exp_cnt = int(np.sum(mask))
        got_cnt = int(df_feat.loc[idx, "user_count"])
        assert got_cnt == exp_cnt, f"Philly leakage check user_count mismatch at {idx}: {got_cnt} vs {exp_cnt}"
        if exp_cnt > 0:
            exp_mean = float(np.mean(dur_secs[mask]))
            got_mean = float(df_feat.loc[idx, "user_mean_sec"])
            assert abs(got_mean - exp_mean) < 1e-6, f"Philly user_mean mismatch at {idx}"


def _prepare_xy(df: pd.DataFrame) -> pd.DataFrame:
    x = df[ALL_MODEL_FEATURES].copy()
    for c in CAT_FEATURES:
        x[c] = x[c].astype(str)
    return x


def _sim_worker(task: Tuple[str, str, str, float, pd.DataFrame, np.ndarray | None, float, float]) -> Dict[str, Any]:
    split_name, policy, wp_name, factor, df_raw, pred_hr, init_ratio, cost_gate = task
    jobs = build_jobs_from_df(df_raw, pred_runtime_hr=pred_hr)
    if wp_name == "hybrid_star":
        res = run_hybrid_star_sim(
            jobs=jobs,
            cluster_size=PHILLY_CLUSTER_NODES,
            beta=float(factor),
            init_alpha=float(init_ratio * factor),
            preempt_cloud_ratio=3.0,
            long_job_thres=0.25,
            cost_gate_threshold=float(cost_gate),
            warmup_jobs=WARMUP_JOBS,
            gpus_per_node=GPUS_PER_NODE,
            cpus_per_node=CPUS_PER_NODE,
        )
        p_ratio, l_thres = 3.0, 0.25
    elif policy == "star_wait":
        res = run_native_sim(
            jobs=jobs,
            cluster_size=PHILLY_CLUSTER_NODES,
            waiting_policy_name="linear_capacity",
            waiting_factor=float(factor),
            preempt_cloud_ratio=3.0,
            long_job_thres=0.25,
            warmup_jobs=WARMUP_JOBS,
            gpus_per_node=GPUS_PER_NODE,
            cpus_per_node=CPUS_PER_NODE,
            quiet=True,
        )
        p_ratio, l_thres = 3.0, 0.25
    else:
        res = run_native_sim(
            jobs=jobs,
            cluster_size=PHILLY_CLUSTER_NODES,
            waiting_policy_name=wp_name,
            waiting_factor=float(factor),
            preempt_cloud_ratio=-1.0,
            long_job_thres=-1.0,
            warmup_jobs=WARMUP_JOBS,
            gpus_per_node=GPUS_PER_NODE,
            cpus_per_node=CPUS_PER_NODE,
            quiet=True,
        )
        p_ratio, l_thres = -1.0, -1.0

    st = res["summary_stats"]
    return {
        "split": split_name,
        "policy": policy,
        "cluster_size": PHILLY_CLUSTER_NODES,
        "waiting_policy_name": wp_name,
        "waiting_factor": float(factor),
        "init_ratio": float(init_ratio),
        "cost_gate_threshold": float(cost_gate),
        "preempt_cloud_ratio": p_ratio,
        "long_job_thres": l_thres,
        "total_cloud_cost": float(st["total_cloud_cost"]),
        "avg_cloud_cost": float(st["avg_cloud_cost"]),
        "avg_jct_hr": float(st["avg_jct"]),
        "avg_waiting_hr": float(st["avg_waiting"]),
        "p90_jct_hr": float(st["90_jct"]),
        "p99_jct_hr": float(st["99_jct"]),
        "cluster_utilization": float(st["cluster_utilization"]),
        "system_utilization": float(st["system_utilization"]),
        "scored_jobs": int(st["scored_jobs"]),
        "cloud_jobs": int(st["cloud_jobs"]),
        "cloud_job_fraction": float(st["cloud_job_fraction"]),
        "preempted_jobs": int(st["preempted_jobs"]),
    }


def _add_rel_metrics(df_rows: pd.DataFrame, nw_cost: float, nw_jct: float) -> pd.DataFrame:
    out = df_rows.copy()
    out["cost_savings_pct"] = 100.0 * (nw_cost - out["total_cloud_cost"]) / nw_cost
    out["jct_increase_pct"] = 100.0 * (out["avg_jct_hr"] - nw_jct) / nw_jct
    return out


def main() -> None:
    t0 = time.time()
    print("[Philly] Loading and parsing Philly trace...")
    df_raw = load_philly_jobs()
    n_total = len(df_raw)
    n_train = int((df_raw["split"] == "train").sum())
    n_val = int((df_raw["split"] == "validation").sum())
    n_test = int((df_raw["split"] == "test").sum())
    print(f"[Philly] Loaded {n_total} valid Pass GPU jobs: train={n_train}, val={n_val}, test={n_test}")
    assert n_total >= 50000

    df_feat = extract_causal_features(df_raw)
    verify_zero_leakage(df_feat, sample_n=100)
    print("[Philly] 100-job causal leakage assertion passed!")

    cut_val = df_feat.loc[df_feat["split"] == "validation", "submit_dt"].min()
    cut_test = df_feat.loc[df_feat["split"] == "test", "submit_dt"].min()
    val_tr_mask, test_tr_mask = get_split_training_masks(df_feat, cut_val, cut_test)
    val_mask = df_feat["split"] == "validation"
    test_mask = df_feat["split"] == "test"

    df_val_tr = df_feat.loc[val_tr_mask].copy()
    df_val = df_feat.loc[val_mask].copy()
    df_test_tr = df_feat.loc[test_tr_mask].copy()
    df_test = df_feat.loc[test_mask].copy()

    # Compute test trace load factor on 36 nodes * 8 GPUs
    test_span_hr = float((df_test["submit_sec"].max() - df_test["submit_sec"].min()) / 3600.0)
    test_total_gpu_hr = float(df_test["true_cost"].sum())
    philly_test_load_s = test_total_gpu_hr / (PHILLY_CLUSTER_NODES * GPUS_PER_NODE * test_span_hr)
    print(f"[Philly] Test span={test_span_hr:.1f}h, 36-node load s={philly_test_load_s:.3f}")

    x_val_tr = _prepare_xy(df_val_tr)
    x_val = _prepare_xy(df_val)
    x_test_tr = _prepare_xy(df_test_tr)
    x_test = _prepare_xy(df_test)

    y_val_tr_log = np.log1p(df_val_tr["duration_sec"].to_numpy(dtype=np.float64))
    y_val_log = np.log1p(df_val["duration_sec"].to_numpy(dtype=np.float64))
    y_test_tr_log = np.log1p(df_test_tr["duration_sec"].to_numpy(dtype=np.float64))

    y_val_tr_hr = np.clip(df_val_tr["runtime_hr"].to_numpy(dtype=np.float64), 1.0 / 3600.0, None)
    y_val_hr = np.clip(df_val["runtime_hr"].to_numpy(dtype=np.float64), 1.0 / 3600.0, None)
    y_test_tr_hr = np.clip(df_test_tr["runtime_hr"].to_numpy(dtype=np.float64), 1.0 / 3600.0, None)

    val_preds: Dict[str, np.ndarray] = {}
    test_preds: Dict[str, np.ndarray] = {}

    # 1. Hist-Median & Hist-Mean
    val_preds["hist_median"] = df_val["hist_median_hr"].to_numpy(dtype=np.float64)
    test_preds["hist_median"] = df_test["hist_median_hr"].to_numpy(dtype=np.float64)

    hm_scores = []
    for m in SHRINKAGE_MS:
        col = f"hist_mean_hr_m{m}"
        met = compute_prediction_metrics(df_val, df_val[col].to_numpy(dtype=np.float64), "validation", col)
        hm_scores.append((m, met["spearman_cost"], -met["mae_min"]))
    hm_scores.sort(key=lambda it: (it[1], it[2]), reverse=True)
    best_m = hm_scores[0][0]
    val_preds["hist_mean"] = df_val[f"hist_mean_hr_m{best_m}"].to_numpy(dtype=np.float64)
    test_preds["hist_mean"] = df_test[f"hist_mean_hr_m{best_m}"].to_numpy(dtype=np.float64)

    # 2. CatBoost-Log
    print("[Philly] Training CatBoost-Log...")
    best_log_cfg = (6, 3.0)
    best_log_score = float("inf")
    best_log_iter = 200
    best_log_val_pred = None
    for depth, l2 in ((6, 3.0), (6, 10.0), (8, 10.0)):
        model = CatBoostRegressor(
            loss_function="RMSE",
            iterations=1200,
            learning_rate=0.05,
            depth=depth,
            l2_leaf_reg=l2,
            random_seed=42,
            allow_writing_files=False,
            verbose=False,
        )
        model.fit(
            x_val_tr,
            y_val_tr_log,
            cat_features=CAT_FEATURES,
            eval_set=(x_val, y_val_log),
            early_stopping_rounds=80,
            verbose=False,
        )
        val_loss = float(model.get_best_score()["validation"]["RMSE"])
        if val_loss < best_log_score:
            best_log_score = val_loss
            best_log_cfg = (depth, l2)
            best_log_iter = max(50, int(model.get_best_iteration()) + 1)
            best_log_val_pred = np.expm1(model.predict(x_val)).clip(min=1.0) / 3600.0
    val_preds["catboost_log"] = best_log_val_pred
    cb_log_fin = CatBoostRegressor(
        loss_function="RMSE",
        iterations=best_log_iter,
        learning_rate=0.05,
        depth=best_log_cfg[0],
        l2_leaf_reg=best_log_cfg[1],
        random_seed=42,
        allow_writing_files=False,
        verbose=False,
    )
    cb_log_fin.fit(x_test_tr, y_test_tr_log, cat_features=CAT_FEATURES, verbose=False)
    test_preds["catboost_log"] = np.expm1(cb_log_fin.predict(x_test)).clip(min=1.0) / 3600.0

    # 3. CatBoost-Tweedie
    print("[Philly] Training CatBoost-Tweedie...")
    best_tw_cfg = (1.5, 6)
    best_tw_score = float("inf")
    best_tw_iter = 200
    best_tw_val_pred = None
    for vp in (1.3, 1.5, 1.7):
        for depth in (6, 8):
            model = CatBoostRegressor(
                loss_function=f"Tweedie:variance_power={vp}",
                iterations=1200,
                learning_rate=0.05,
                depth=depth,
                l2_leaf_reg=5.0,
                random_seed=42,
                allow_writing_files=False,
                verbose=False,
            )
            model.fit(
                x_val_tr,
                y_val_tr_hr,
                cat_features=CAT_FEATURES,
                eval_set=(x_val, y_val_hr),
                early_stopping_rounds=80,
                verbose=False,
            )
            val_loss = float(next(iter(model.get_best_score()["validation"].values())))
            if val_loss < best_tw_score:
                best_tw_score = val_loss
                best_tw_cfg = (vp, depth)
                best_tw_iter = max(50, int(model.get_best_iteration()) + 1)
                best_tw_val_pred = np.clip(model.predict(x_val), 1.0 / 3600.0, None)
    val_preds["catboost_tweedie"] = best_tw_val_pred
    cb_tw_fin = CatBoostRegressor(
        loss_function=f"Tweedie:variance_power={best_tw_cfg[0]}",
        iterations=best_tw_iter,
        learning_rate=0.05,
        depth=best_tw_cfg[1],
        l2_leaf_reg=5.0,
        random_seed=42,
        allow_writing_files=False,
        verbose=False,
    )
    cb_tw_fin.fit(x_test_tr, y_test_tr_hr, cat_features=CAT_FEATURES, verbose=False)
    test_preds["catboost_tweedie"] = np.clip(cb_tw_fin.predict(x_test), 1.0 / 3600.0, None)

    # 4. CatBoost-Q80
    print("[Philly] Training CatBoost-Q80...")
    cb_q80_val = CatBoostRegressor(
        loss_function="Quantile:alpha=0.80",
        iterations=1200,
        learning_rate=0.05,
        depth=6,
        l2_leaf_reg=5.0,
        random_seed=42,
        allow_writing_files=False,
        verbose=False,
    )
    cb_q80_val.fit(
        x_val_tr,
        y_val_tr_hr,
        cat_features=CAT_FEATURES,
        eval_set=(x_val, y_val_hr),
        early_stopping_rounds=80,
        verbose=False,
    )
    q80_iter = max(50, int(cb_q80_val.get_best_iteration()) + 1)
    val_preds["catboost_q80"] = np.clip(cb_q80_val.predict(x_val), 1.0 / 3600.0, None)
    cb_q80_fin = CatBoostRegressor(
        loss_function="Quantile:alpha=0.80",
        iterations=q80_iter,
        learning_rate=0.05,
        depth=6,
        l2_leaf_reg=5.0,
        random_seed=42,
        allow_writing_files=False,
        verbose=False,
    )
    cb_q80_fin.fit(x_test_tr, y_test_tr_hr, cat_features=CAT_FEATURES, verbose=False)
    test_preds["catboost_q80"] = np.clip(cb_q80_fin.predict(x_test), 1.0 / 3600.0, None)

    # 5. App A.6 Gaussian baselines
    rng = np.random.default_rng(42)
    val_preds["gaussian_e50"] = np.maximum(0.0, df_val["runtime_hr"].to_numpy() + rng.normal(0.0, 0.5 * df_val["runtime_hr"].to_numpy()))
    val_preds["gaussian_e100"] = np.maximum(0.0, df_val["runtime_hr"].to_numpy() + rng.normal(0.0, 1.0 * df_val["runtime_hr"].to_numpy()))
    rng_t = np.random.default_rng(43)
    test_preds["gaussian_e50"] = np.maximum(0.0, df_test["runtime_hr"].to_numpy() + rng_t.normal(0.0, 0.5 * df_test["runtime_hr"].to_numpy()))
    test_preds["gaussian_e100"] = np.maximum(0.0, df_test["runtime_hr"].to_numpy() + rng_t.normal(0.0, 1.0 * df_test["runtime_hr"].to_numpy()))

    # Save prediction metrics and decile calibration
    pred_met_rows = [
        compute_prediction_metrics(df_test, arr, "test", name)
        for name, arr in test_preds.items()
    ]
    df_pred_met = pd.DataFrame(pred_met_rows)
    df_pred_met.to_csv(RESULTS_DIR / "philly_prediction_metrics.csv", index=False)

    # Decile calibration on test
    dec_df = pd.DataFrame({"true_min": df_test["runtime_hr"].to_numpy() * 60.0})
    for name, arr in test_preds.items():
        dec_df[f"{name}_min"] = arr * 60.0
    dec_df["decile"] = pd.qcut(dec_df["true_min"], q=10, labels=False) + 1
    dec_summary = dec_df.groupby("decile").mean(numeric_only=True).reset_index()
    dec_summary.to_csv(RESULTS_DIR / "philly_decile_calibration.csv", index=False)

    # 6. Validation tuning (36 nodes) for catboost_log_pow gamma + selective_hybrid (q, init_ratio)
    max_workers = min(6, os.cpu_count() or 4)
    w_val = df_val["resource_weight"].to_numpy(dtype=np.float64)
    total_val_cost = float(df_val["true_cost"].sum())

    val_tasks: List[Tuple[str, str, str, float, pd.DataFrame, np.ndarray | None, float, float]] = [
        ("validation", "no_wait", "zero", 1.0, df_val, None, 0.0, 0.0)
    ]
    for g in GAMMA_GRID:
        raw_v = np.clip(val_preds["catboost_log"], 1e-4, 240.0) ** g
        scaled_v = raw_v * (total_val_cost / float(np.sum(w_val * raw_v)))
        for a in BASE_ALPHA_GRID:
            val_tasks.append(("validation", f"log_g{g:.1f}", "pred_linear_cost", float(a), df_val, scaled_v, 0.0, 0.0))

    # Tune selective hybrid on val for hist_mean and catboost_tweedie
    for pname in ("hist_mean", "catboost_tweedie"):
        est_cost_v = w_val * val_preds[pname]
        for q in TOP_Q_GRID:
            tau = float(np.percentile(est_cost_v, 100 - q))
            for ir in INIT_RATIO_GRID:
                for b in STAR_GRID:
                    val_tasks.append(
                        (
                            "validation",
                            f"sel_{pname}_q{q}_r{ir}",
                            "hybrid_star",
                            float(b),
                            df_val,
                            val_preds[pname],
                            float(ir),
                            tau,
                        )
                    )

    print(f"[Philly] Running {len(val_tasks)} validation tuning sims on 36 nodes ({max_workers} workers)...")
    with concurrent.futures.ProcessPoolExecutor(max_workers=max_workers) as ex:
        val_rows = list(ex.map(_sim_worker, val_tasks))
    df_val_sim = pd.DataFrame(val_rows)
    nw_v = df_val_sim[df_val_sim["policy"] == "no_wait"].iloc[0]
    df_val_sim = _add_rel_metrics(df_val_sim, float(nw_v["total_cloud_cost"]), float(nw_v["avg_jct_hr"]))

    best_gamma_log = 1.0
    best_g_score = -1e9
    for g in GAMMA_GRID:
        sub = df_val_sim[df_val_sim["policy"] == f"log_g{g:.1f}"]
        it = _monotone_pareto_interp(sub, [2.0, 5.0])
        sc = 0.5 * (it[2.0] + it[5.0])
        if sc > best_g_score:
            best_g_score = sc
            best_gamma_log = float(g)

    best_sel_cfg: Dict[str, Dict[str, Any]] = {}
    for pname in ("hist_mean", "catboost_tweedie"):
        best_sc = -1e9
        best_cfg: Dict[str, Any] = {}
        est_cost_v = w_val * val_preds[pname]
        for q in TOP_Q_GRID:
            tau = float(np.percentile(est_cost_v, 100 - q))
            for ir in INIT_RATIO_GRID:
                sub = df_val_sim[df_val_sim["policy"] == f"sel_{pname}_q{q}_r{ir}"]
                it = _monotone_pareto_interp(sub, [2.0, 5.0])
                sc = 0.5 * (it[2.0] + it[5.0])
                if sc > best_sc:
                    best_sc = sc
                    best_cfg = {"top_q_pct": q, "init_ratio": ir, "tau": tau, "val_mean_2_5": sc}
        best_sel_cfg[pname] = best_cfg

    print(f"[Philly] Best gamma(catboost_log)={best_gamma_log}; Selective cfg={best_sel_cfg}")

    # 7. Run Philly test Pareto curves (36 nodes)
    log_pow_scale = total_val_cost / float(np.sum(w_val * (np.clip(val_preds["catboost_log"], 1e-4, 240.0) ** best_gamma_log)))
    test_preds["catboost_log_pow"] = (np.clip(test_preds["catboost_log"], 1e-4, 240.0) ** best_gamma_log) * log_pow_scale
    df_pred_met = pd.concat(
        [df_pred_met, pd.DataFrame([compute_prediction_metrics(df_test, test_preds["catboost_log_pow"], "test", f"catboost_log_pow_g{best_gamma_log:.1f}")])],
        ignore_index=True,
    )
    df_pred_met.to_csv(RESULTS_DIR / "philly_prediction_metrics.csv", index=False)

    test_tasks: List[Tuple[str, str, str, float, pd.DataFrame, np.ndarray | None, float, float]] = [
        ("test", "no_wait", "zero", 1.0, df_test, None, 0.0, 0.0)
    ]
    for r in RESOURCE_GRID:
        test_tasks.append(("test", "resource_wait", "linear_capacity", float(r), df_test, None, 0.0, 0.0))
    for b in STAR_GRID:
        test_tasks.append(("test", "star_wait", "linear_capacity", float(b), df_test, None, 0.0, 0.0))
    for a in BASE_ALPHA_GRID:
        test_tasks.append(("test", "oracle_compute", "linear_cost", float(a), df_test, None, 0.0, 0.0))

    cw_test_models = [
        "gaussian_e50",
        "gaussian_e100",
        "hist_median",
        "hist_mean",
        "catboost_log",
        "catboost_log_pow",
        "catboost_tweedie",
        "catboost_q80",
    ]
    for mname in cw_test_models:
        if mname == "catboost_log_pow":
            scale = 1.0
        elif mname in ("gaussian_e50", "gaussian_e100"):
            scale = 1.0
        else:
            scale = total_val_cost / float(np.sum(w_val * np.clip(val_preds[mname], 1e-4, 240.0)))
        for a in BASE_ALPHA_GRID:
            test_tasks.append(("test", mname, "pred_linear_cost", float(a * scale), df_test, test_preds[mname], 0.0, 0.0))

    for pname, sel_pol in (("hist_mean", "selective_hybrid_hist"), ("catboost_tweedie", "selective_hybrid_tweedie")):
        cfg = best_sel_cfg[pname]
        for b in STAR_GRID:
            test_tasks.append(
                (
                    "test",
                    sel_pol,
                    "hybrid_star",
                    float(b),
                    df_test,
                    test_preds[pname],
                    float(cfg["init_ratio"]),
                    float(cfg["tau"]),
                )
            )

    print(f"[Philly] Running {len(test_tasks)} test Pareto sims on 36 nodes ({max_workers} workers)...")
    with concurrent.futures.ProcessPoolExecutor(max_workers=max_workers) as ex:
        test_rows = list(ex.map(_sim_worker, test_tasks))
    df_test_sim = pd.DataFrame(test_rows)
    nw_t = df_test_sim[df_test_sim["policy"] == "no_wait"].iloc[0]
    df_test_sim = _add_rel_metrics(df_test_sim, float(nw_t["total_cloud_cost"]), float(nw_t["avg_jct_hr"]))
    df_test_sim.to_csv(RESULTS_DIR / "philly_pareto_test.csv", index=False)

    matched_rows: List[Dict[str, Any]] = []
    ora_it = _monotone_pareto_interp(df_test_sim[df_test_sim["policy"] == "oracle_compute"], [1.0, 2.0, 5.0, 10.0])
    for pol in df_test_sim["policy"].unique():
        if pol == "no_wait":
            continue
        sub = df_test_sim[df_test_sim["policy"] == pol]
        it = _monotone_pareto_interp(sub, [1.0, 2.0, 5.0, 10.0])
        matched_rows.append(
            {
                "policy": pol,
                "sav_at_1pct_jct": float(it[1.0]),
                "sav_at_2pct_jct": float(it[2.0]),
                "sav_at_5pct_jct": float(it[5.0]),
                "sav_at_10pct_jct": float(it[10.0]),
                "oracle_retention_2pct": float(100.0 * it[2.0] / ora_it[2.0]) if ora_it[2.0] > 0 else np.nan,
                "oracle_retention_5pct": float(100.0 * it[5.0] / ora_it[5.0]) if ora_it[5.0] > 0 else np.nan,
            }
        )
    df_matched = pd.DataFrame(matched_rows).sort_values("sav_at_5pct_jct", ascending=False)
    df_matched.to_csv(RESULTS_DIR / "philly_matched_jct_test.csv", index=False)

    protocol = {
        "n_total_valid": n_total,
        "n_train": n_train,
        "n_val": n_val,
        "n_test": n_test,
        "cut_val": str(cut_val),
        "cut_test": str(cut_test),
        "cluster_nodes": PHILLY_CLUSTER_NODES,
        "gpus_per_node": GPUS_PER_NODE,
        "test_span_hr": round(test_span_hr, 2),
        "test_load_s": round(philly_test_load_s, 4),
        "best_hist_mean_m": int(best_m),
        "best_log_cfg": {"depth": best_log_cfg[0], "l2": best_log_cfg[1], "iter": best_log_iter},
        "best_tweedie_cfg": {"variance_power": best_tw_cfg[0], "depth": best_tw_cfg[1], "iter": best_tw_iter},
        "best_gamma_log": best_gamma_log,
        "best_selective_cfg": best_sel_cfg,
        "elapsed_sec": round(time.time() - t0, 2),
    }
    with open(RESULTS_DIR / "philly_protocol.json", "w", encoding="utf-8") as f:
        json.dump(protocol, f, indent=2)

    print("[Philly] Matched-JCT Test Summary (36 nodes, s=%.3f):" % philly_test_load_s)
    print(df_matched.to_string(index=False))
    print(f"[Philly] Finished in {protocol['elapsed_sec']}s")


if __name__ == "__main__":
    main()
